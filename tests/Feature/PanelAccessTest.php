<?php

namespace Tests\Feature;

use App\Modules\Accounts\LoginChallenges;
use App\Modules\Accounts\Mobile;
use App\Modules\Providers\QmSms;
use Illuminate\Support\Facades\Http;
use Illuminate\Support\Facades\Crypt;
use Illuminate\Foundation\Testing\DatabaseTransactions;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Hash;
use Illuminate\Support\Str;
use Tests\TestCase;

final class PanelAccessTest extends TestCase
{
    use DatabaseTransactions;

    private string $actor;
    private string $mobile;
    private string $mobile2;
    private string $sentCode;
    private array $sentCodes = [];
    private bool $providerUp = true;
    private string $a;
    private string $b;
    private string $secret;
    private string $token;
    private bool $creditUp = true;
    private string $csrf;
    private string $cookie;
    private LoginChallenges $otp;

    protected function setUp(): void
    {
        parent::setUp();
        $this->a = (string) Str::uuid();
        $this->b = (string) Str::uuid();
        $this->actor = (string) Str::uuid();
        $this->secret = Str::random(32);
        $this->mobile = '09'.random_int(100000000, 999999999);
        $this->mobile2 = '09'.random_int(100000000, 999999999);
        while ($this->mobile2 === $this->mobile) {
            $this->mobile2 = '09'.random_int(100000000, 999999999);
        }
        $this->token = Str::random(36);
        Http::preventStrayRequests();
        Http::fake(function ($request) {
            $this->assertTrue($request->hasHeader('Authorization', $this->token));
            if (str_ends_with($request->url(), '/my/credit')) {
                return $this->creditUp
                    ? Http::response(['return' => ['status' => 200], 'data' => ['credit' => 100]])
                    : Http::response(['status' => 503], 503);
            }
            $this->assertSame('https://api-payamak.com/api/v3/rest/sms/pattern-send', $request->url());
            $allowed = [self::recipient($this->mobile), self::recipient($this->mobile2)];
            $this->assertCount(1, $request['recipients']);
            $this->assertContains($request['recipients'][0], $allowed);
            $this->assertSame(12, $request['pattern_id']);
            $code = json_decode($request['message'], true)['test-code'];
            $this->sentCodes[$request['recipients'][0]] = $code;
            if ($request['recipients'][0] === self::recipient($this->mobile)) {
                $this->sentCode = $code;
            }
            return $this->providerUp ? Http::response(['return' => ['status' => 200], 'data' => ['messageid' => 1]])
                : Http::response(['status' => 404], 404);
        });
        app(QmSms::class)->save($this->actor, [
            'from' => '1234', 'token' => $this->token, 'pattern_id' => 12, 'variable' => 'test-code', 'format' => 'string',
        ]);
        $this->otp = app(LoginChallenges::class);
        DB::table('accounts')->insert([['id' => $this->a], ['id' => $this->b]]);
        DB::table('panel_principals')->insert([
            'id' => $this->actor, 'role' => 'customer', 'account_id' => $this->a,
            'mobile_key' => Mobile::key(Mobile::normalize($this->mobile)),
            'mobile_encrypted' => Crypt::encryptString(Mobile::normalize($this->mobile)),
            'password_hash' => Hash::make($this->secret),
        ]);
        $this->withCredentials()->withServerVariables(['REMOTE_ADDR' => 'fd00:'.bin2hex(random_bytes(2)).'::1']);
        $res = $this->getJson('/api/v1/csrf')->assertOk();
        $this->cookie = config('session.cookie');
        $this->assertTrue(app('session')->shouldBlock());
        $cookie = $res->getCookie($this->cookie, false);
        $this->assertTrue($cookie->isHttpOnly());
        $this->assertSame('strict', $cookie->getSameSite());
        $this->withUnencryptedCookie($this->cookie, $cookie->getValue());
        $this->csrf = $res->json('csrf');
        $this->withHeader('X-CSRF-TOKEN', $this->csrf);
    }

    private static function recipient(string $mobile): string
    {
        return '0'.substr(Mobile::normalize($mobile), 3);
    }

    private function issue(): array
    {
        $this->postJson('/api/v1/login', ['mobile' => $this->mobile, 'password' => $this->secret])
            ->assertStatus(202)->assertExactJson(['expires_in' => 120, 'resend_after' => 60]);
        return ['code' => $this->sentCode];
    }

    private function login(array $data): \Illuminate\Testing\TestResponse
    {
        $response = $this->postJson('/api/v1/login/verify', $data)->assertOk()
            ->assertJsonPath('actor_id', $this->actor)->assertJsonMissingPath('password_hash');
        $this->assertNotSame($this->csrf, $response->json('csrf'));
        $this->withUnencryptedCookie($this->cookie, $response->getCookie($this->cookie, false)->getValue());
        $this->withHeader('X-CSRF-TOKEN', $response->json('csrf'));

        return $response;
    }

    private function freshSessionDriver(): void
    {
        app('session')->forgetDrivers();
        $this->app->forgetInstance('session.store');
    }

    private function grant(string $account, string $ability): void
    {
        DB::table('panel_grants')->insert([
            'principal_id' => $this->actor, 'account_id' => $account, 'ability' => $ability,
        ]);
    }

    private function promoteAdmin(): void
    {
        DB::table('panel_principals')->where('id', $this->actor)->update([
            'role' => 'admin', 'account_id' => null, 'password_hash' => Hash::make($this->secret),
        ]);
    }

    private function grantRow(string $account, string $ability, array $extra = []): void
    {
        DB::table('panel_grants')->insert([
            'principal_id' => $this->actor, 'account_id' => $account, 'ability' => $ability,
        ] + $extra + ['granted_at' => now()]);
    }

    public function test_direct_routes_and_csrf(): void
    {
        $this->getJson('/api/v1/session')->assertUnauthorized();
        $this->getJson('/api/v1/accounts/'.$this->a)->assertUnauthorized();
        $this->postJson('/api/v1/logout', [])->assertUnauthorized();
        $this->postJson('/api/v1/accounts/'.$this->a.'/support', [])->assertUnauthorized();
        $this->deleteJson('/api/v1/support', [])->assertUnauthorized();
        $this->getJson('/api/v1/admin/queue')->assertUnauthorized();
        $this->withoutHeader('X-CSRF-TOKEN')->postJson('/api/v1/login', [])->assertStatus(419);
        $this->getJson('/api/v1/csrf', ['Origin' => 'https://invalid.example'])
            ->assertHeaderMissing('Access-Control-Allow-Origin');
    }

    public function test_scope_field_projection_and_revocation(): void
    {
        $this->grant($this->b, 'support.open');
        $this->grant($this->b, 'account.read');
        $this->login($this->issue());
        $this->getJson('/api/v1/accounts/'.$this->a.'?fields=disabled_at')
            ->assertExactJson(['id' => $this->a, 'created_at' => null]);
        $this->getJson('/api/v1/accounts/'.$this->b)->assertNotFound();
        $this->postJson('/api/v1/accounts/'.$this->b.'/support', ['reason' => 'test'])->assertNotFound();
        $this->getJson('/api/v1/admin/queue')->assertForbidden();
        DB::table('panel_principals')->where('id', $this->actor)->increment('session_version');
        $this->getJson('/api/v1/session')->assertUnauthorized();
    }

    public function test_password_reconfirmation_support_grants_tabs_revocation_exit_and_expiry(): void
    {
        DB::table('panel_principals')->where('id', $this->actor)->update([
            'role' => 'admin', 'password_hash' => Hash::make($this->secret), 'account_id' => null,
        ]);
        $data = $this->issue();
        $this->getJson('/api/v1/session')->assertUnauthorized();
        $this->login($data);
        $this->getJson('/api/v1/settings/otp')->assertOk()->assertJsonMissingPath('token');
        $this->getJson('/api/v1/admin/queue')->assertOk()
            ->assertJsonPath('transport', 'postgresql-outbox')
            ->assertJsonPath('horizon', false)
            ->assertJsonMissingPath('payload')
            ->assertJsonMissingPath('mobile');
        $this->putJson('/api/v1/settings/otp', ['password' => 'bad'])->assertForbidden();
        $this->putJson('/api/v1/settings/otp', [
            'password' => $this->secret, 'from' => '1234', 'pattern_id' => 12,
            'variable' => 'test-code', 'format' => 'object',
        ])->assertOk()->assertJsonMissingPath('token');
        $path = '/api/v1/accounts/'.$this->a;
        $reason = ['reason' => 'local review'];
        $this->getJson($path)->assertNotFound();
        $this->postJson($path.'/support', $reason)->assertNotFound();
        $this->grant($this->a, 'account.read');
        $this->grant($this->a, 'support.open');
        $open = fn () => $this->postJson($path.'/support', $reason)->assertOk()
            ->assertJsonPath('actor_id', $this->actor)->assertJsonPath('role', 'admin')->json('support_id');
        $id = $open();
        $this->getJson('/api/v1/settings/otp')->assertForbidden();
        $this->getJson('/api/v1/admin/queue')->assertForbidden();
        $this->getJson($path)->assertNotFound();
        $this->withHeader('X-Support-Id', $id)->getJson($path)->assertExactJson(['id' => $this->a]);
        $this->getJson('/api/v1/accounts/'.$this->b)->assertNotFound();
        $this->grant($this->a, 'account.created_at');
        $this->getJson($path)->assertJsonStructure(['id', 'created_at']);
        $new = $open();
        $this->getJson($path)->assertNotFound();
        $this->withHeader('X-Support-Id', $new)->deleteJson('/api/v1/support', [])->assertOk();
        $this->getJson($path)->assertNotFound();
        $this->withHeader('X-Support-Id', $open());
        DB::table('support_sessions')->where('actor_id', $this->actor)->update(['expires_at' => now()->subMinute()]);
        $this->getJson($path)->assertNotFound();
        $this->withHeader('X-Support-Id', $open());
        DB::table('panel_grants')->where('principal_id', $this->actor)->update(['revoked_at' => now()]);
        $this->getJson($path)->assertNotFound();
        $this->assertDatabaseHas('panel_audit', [
            'actor_id' => $this->actor, 'target_id' => $this->a, 'action' => 'account.read', 'allowed' => false,
        ]);
    }

    public function test_source_session_limit_and_account_disable(): void
    {
        $this->login($this->issue());
        DB::table('accounts')->where('id', $this->a)->update(['disabled_at' => now()]);
        $this->getJson('/api/v1/session')->assertUnauthorized();
    }

    public function test_session_rate_limit(): void
    {
        for ($i = 0; $i < 10; $i++) {
            $this->postJson('/api/v1/login', [])->assertUnprocessable();
        }
        $this->postJson('/api/v1/login', [])->assertTooManyRequests();
    }

    public function test_requires_valid_password_and_session_before_delivery(): void
    {
        $this->postJson('/api/v1/login', ['mobile' => $this->mobile, 'password' => 'invalid'])->assertUnauthorized();
        $this->postJson('/api/v1/login/verify', ['code' => '123456', 'challenge' => Str::uuid()])->assertUnauthorized();
        Http::assertSentCount(1);
        $this->providerUp = false;
        $this->postJson('/api/v1/login', ['mobile' => $this->mobile, 'password' => $this->secret])->assertStatus(503);
        $this->postJson('/api/v1/login/verify', ['code' => $this->sentCode])->assertUnauthorized();
        Http::assertSentCount(2);
    }

    public function test_disabled_account_or_principal_is_rejected_before_any_sms_request(): void
    {
        $credentials = ['mobile' => $this->mobile, 'password' => $this->secret];
        DB::table('accounts')->where('id', $this->a)->update(['disabled_at' => now()]);
        $this->postJson('/api/v1/login', $credentials)->assertUnauthorized();
        Http::assertSentCount(1);
        DB::table('accounts')->where('id', $this->a)->update(['disabled_at' => null]);
        DB::table('panel_principals')->where('id', $this->actor)->update(['disabled_at' => now()]);
        $this->postJson('/api/v1/login', $credentials)->assertUnauthorized();
        Http::assertSentCount(1);
        $this->assertDatabaseCount('login_challenges', 0);
        $this->assertDatabaseCount('otp_dispatches', 0);
    }

    public function test_resend_interval_and_three_issuance_cap_per_window(): void
    {
        $credentials = ['mobile' => $this->mobile, 'password' => $this->secret];
        $this->issue();
        $this->postJson('/api/v1/login', $credentials)->assertTooManyRequests();
        $this->travel(61)->seconds();
        $this->issue();
        Http::assertSentCount(3);
        $this->travel(61)->seconds();
        $this->issue();
        Http::assertSentCount(4);
        $this->travel(61)->seconds();
        $this->postJson('/api/v1/login', $credentials)->assertTooManyRequests();
        Http::assertSentCount(4);
        $this->assertDatabaseHas('login_challenges', ['principal_id' => $this->actor, 'issues' => 3]);
        $this->travel(13)->minutes();
        $this->postJson('/api/v1/login', $credentials)->assertStatus(202);
        Http::assertSentCount(5);
        $this->assertDatabaseHas('login_challenges', ['principal_id' => $this->actor, 'issues' => 1, 'failures' => 0]);
    }

    public function test_reuse_and_logout(): void
    {
        $data = $this->issue();
        $this->login($data);
        $this->getJson('/api/v1/settings/otp')->assertForbidden();
        $id = DB::table('login_challenges')->where('principal_id', $this->actor)->value('id');
        $this->assertNull($this->otp->consume($id, $data['code']));
        $this->postJson('/api/v1/logout', [])->assertNoContent();
        $this->getJson('/api/v1/session')->assertUnauthorized();
    }

    public function test_expired_code(): void
    {
        $data = $this->issue();
        $this->travel(3)->minutes();
        $this->postJson('/api/v1/login/verify', $data)->assertUnauthorized();
    }

    public function test_three_failures_survive_reissue_and_invalidate_even_correct_code(): void
    {
        $data = $this->issue();
        $credentials = ['mobile' => $this->mobile, 'password' => $this->secret];
        $this->postJson('/api/v1/login', $credentials)->assertTooManyRequests();
        for ($i = 1; $i <= 3; $i++) {
            $bad = ['code' => $data['code'] === '000000' ? '999999' : '000000'];
            $this->postJson('/api/v1/login/verify', $bad)->assertUnauthorized();
            if ($i === 1) {
                $this->travel(65)->seconds();
                $id = DB::table('login_challenges')->where('principal_id', $this->actor)->value('id');
                $old = $data;
                $data = $this->issue();
                $this->assertNull($this->otp->consume($id, $old['code']));
            }
        }
        $this->postJson('/api/v1/login/verify', $data)->assertUnauthorized();
        $this->travel(65)->seconds();
        $this->postJson('/api/v1/login', $credentials)->assertTooManyRequests();
        $this->assertDatabaseHas('login_challenges', ['principal_id' => $this->actor, 'failures' => 3]);
    }

    public function test_mobile_normalization_accepts_persian_arabic_latin_and_rejects_non_iranian(): void
    {
        $canonical = '+989121234567';
        foreach ([
            '09121234567', '+989121234567', '00989121234567', '0912 123 4567', '0912-123-4567',
            "\u{06F0}\u{06F9}\u{06F1}\u{06F2}\u{06F1}\u{06F2}\u{06F3}\u{06F4}\u{06F5}\u{06F6}\u{06F7}",
            "\u{0660}\u{0669}\u{0661}\u{0662}\u{0661}\u{0662}\u{0663}\u{0664}\u{0665}\u{0666}\u{0667}",
        ] as $input) {
            $this->assertSame($canonical, Mobile::normalize($input), $input);
        }
        foreach (['0912123456', '+9719121234567', '091212345678', 'not-a-mobile', ''] as $input) {
            $this->assertNull(Mobile::normalize($input), $input);
        }
        $persian = strtr($this->mobile, [
            '0' => "\u{06F0}", '1' => "\u{06F1}", '2' => "\u{06F2}", '3' => "\u{06F3}", '4' => "\u{06F4}",
            '5' => "\u{06F5}", '6' => "\u{06F6}", '7' => "\u{06F7}", '8' => "\u{06F8}", '9' => "\u{06F9}",
        ]);
        $this->postJson('/api/v1/login', ['mobile' => $persian, 'password' => $this->secret])
            ->assertStatus(202);
        $code = $this->sentCodes[self::recipient($this->mobile)];
        $this->postJson('/api/v1/login/verify', ['code' => $code])->assertOk()
            ->assertJsonPath('actor_id', $this->actor);
    }

    public function test_csrf_origin_query_and_content_type_negatives(): void
    {
        $credentials = ['mobile' => $this->mobile, 'password' => $this->secret];
        $wrong = $this->withHeader('X-CSRF-TOKEN', 'wrong')->postJson('/api/v1/login', $credentials)
            ->assertStatus(419);
        $this->assertStringContainsString('no-store', (string) $wrong->headers->get('Cache-Control'));
        $this->withHeader('X-CSRF-TOKEN', $this->csrf)->withHeader('Origin', 'https://evil.example')
            ->postJson('/api/v1/login', $credentials)->assertStatus(419);
        $this->withHeader('Origin', rtrim((string) config('app.url'), '/'))->postJson('/api/v1/login?next=1', $credentials)
            ->assertStatus(419);
        $this->flushHeaders()->withHeader('X-CSRF-TOKEN', $this->csrf)
            ->post('/api/v1/login', $credentials, ['Accept' => 'application/json'])->assertStatus(419);
    }

    public function test_same_origin_json_request_with_valid_csrf_is_accepted(): void
    {
        $this->withHeader('Origin', rtrim((string) config('app.url'), '/'))
            ->postJson('/api/v1/login', ['mobile' => $this->mobile, 'password' => $this->secret])
            ->assertStatus(202);
        $this->withHeader('Origin', 'http://localhost:1')
            ->postJson('/api/v1/login', ['mobile' => $this->mobile, 'password' => $this->secret])
            ->assertStatus(419);
    }

    public function test_session_fixation_rotates_cookie_and_rejects_old_session(): void
    {
        $initial = $this->getJson('/api/v1/csrf')->assertOk();
        $oldCookie = $initial->getCookie($this->cookie, false)->getValue();
        $oldToken = $initial->json('csrf');
        $data = $this->issue();
        $verified = $this->postJson('/api/v1/login/verify', $data)->assertOk()
            ->assertJsonPath('actor_id', $this->actor);
        $newCookie = $verified->getCookie($this->cookie, false)?->getValue();
        $this->assertNotNull($newCookie);
        $this->assertNotSame($oldCookie, $newCookie);
        $this->assertNotSame($oldToken, $verified->json('csrf'));
        $oldId = $this->sessionIdFromCookie($oldCookie);
        $newId = $this->sessionIdFromCookie($newCookie);
        $this->assertNotSame($oldId, $newId);
        $handler = app('session')->getHandler();
        $this->assertSame('', (string) $handler->read($oldId));
        $this->assertNotSame('', (string) $handler->read($newId));
        $this->flushHeaders();
        $this->freshSessionDriver();
        $this->withUnencryptedCookie($this->cookie, $oldCookie)
            ->withHeader('X-CSRF-TOKEN', $oldToken)->getJson('/api/v1/session')->assertUnauthorized();
        $this->freshSessionDriver();
        $this->withUnencryptedCookie($this->cookie, $newCookie)
            ->withHeader('X-CSRF-TOKEN', $verified->json('csrf'))->getJson('/api/v1/session')
            ->assertOk()->assertJsonPath('actor_id', $this->actor);
        $cache = $verified->headers->get('Cache-Control');
        $this->assertStringContainsString('no-store', (string) $cache);
        $this->assertStringContainsString('private', (string) $cache);
    }

    private function sessionIdFromCookie(string $cookie): string
    {
        $decrypted = (string) app('encrypter')->decrypt($cookie, false);

        return substr($decrypted, 41);
    }

    public function test_cross_account_tab_session_and_cache_isolation(): void
    {
        $account2 = (string) Str::uuid();
        $actor2 = (string) Str::uuid();
        $secret2 = Str::random(32);
        DB::table('accounts')->insert(['id' => $account2]);
        DB::table('panel_principals')->insert([
            'id' => $actor2, 'role' => 'customer', 'account_id' => $account2,
            'mobile_key' => Mobile::key(Mobile::normalize($this->mobile2)),
            'mobile_encrypted' => Crypt::encryptString(Mobile::normalize($this->mobile2)),
            'password_hash' => Hash::make($secret2),
        ]);
        $respA = $this->login($this->issue());
        $cookieA = $respA->getCookie($this->cookie, false)->getValue();
        $tokenA = $respA->json('csrf');

        $this->flushHeaders();
        $fresh = $this->withUnencryptedCookie($this->cookie, Str::random(40))
            ->getJson('/api/v1/csrf')->assertOk();
        $cookieB0 = $fresh->getCookie($this->cookie, false)->getValue();
        $this->withUnencryptedCookie($this->cookie, $cookieB0)
            ->withHeader('X-CSRF-TOKEN', $fresh->json('csrf'))
            ->postJson('/api/v1/login', ['mobile' => $this->mobile2, 'password' => $secret2])
            ->assertStatus(202);
        $codeB = $this->sentCodes[self::recipient($this->mobile2)];
        $verifiedB = $this->withUnencryptedCookie($this->cookie, $cookieB0)
            ->withHeader('X-CSRF-TOKEN', $fresh->json('csrf'))
            ->postJson('/api/v1/login/verify', ['code' => $codeB])->assertOk()
            ->assertJsonPath('actor_id', $actor2);
        $cookieB = $verifiedB->getCookie($this->cookie, false)->getValue();
        $tokenB = $verifiedB->json('csrf');
        $this->assertNotSame($cookieA, $cookieB);

        // Tab A retains account A only; tab B cannot read A and vice versa.
        $this->freshSessionDriver();
        $this->withUnencryptedCookie($this->cookie, $cookieA)
            ->withHeader('X-CSRF-TOKEN', $tokenA)->getJson('/api/v1/session')->assertOk()
            ->assertJsonPath('actor_id', $this->actor)->assertJsonPath('account_id', $this->a);
        $this->freshSessionDriver();
        $accountResponse = $this->withUnencryptedCookie($this->cookie, $cookieA)
            ->withHeader('X-CSRF-TOKEN', $tokenA)->getJson('/api/v1/accounts/'.$this->a)->assertOk()
            ->assertJsonMissingPath('mobile');
        $this->assertStringContainsString('no-store', (string) $accountResponse->headers->get('Cache-Control'));
        $this->assertStringContainsString('private', (string) $accountResponse->headers->get('Cache-Control'));
        $this->freshSessionDriver();
        $this->withUnencryptedCookie($this->cookie, $cookieA)
            ->withHeader('X-CSRF-TOKEN', $tokenA)->getJson('/api/v1/accounts/'.$account2)->assertNotFound();
        $this->freshSessionDriver();
        $this->withUnencryptedCookie($this->cookie, $cookieB)
            ->withHeader('X-CSRF-TOKEN', $tokenB)->getJson('/api/v1/session')->assertOk()
            ->assertJsonPath('actor_id', $actor2)->assertJsonPath('account_id', $account2);
        $this->freshSessionDriver();
        $this->withUnencryptedCookie($this->cookie, $cookieB)
            ->withHeader('X-CSRF-TOKEN', $tokenB)->getJson('/api/v1/accounts/'.$account2)->assertOk();
        $this->freshSessionDriver();
        $this->withUnencryptedCookie($this->cookie, $cookieB)
            ->withHeader('X-CSRF-TOKEN', $tokenB)->getJson('/api/v1/accounts/'.$this->a)->assertNotFound();
        unset($secret2);
    }

    public function test_role_change_invalidates_live_session_without_version_change(): void
    {
        $this->login($this->issue());
        DB::table('panel_principals')->where('id', $this->actor)->update(['role' => 'admin', 'account_id' => null]);
        $this->getJson('/api/v1/session')->assertUnauthorized();
    }

    public function test_support_target_list_is_denied_for_customer_with_audit(): void
    {
        $this->login($this->issue());
        $response = $this->getJson('/api/v1/admin/support-targets')->assertForbidden();
        $this->assertStringContainsString('no-store', (string) $response->headers->get('Cache-Control'));
        $this->assertStringContainsString('private', (string) $response->headers->get('Cache-Control'));
        $this->assertDatabaseHas('panel_audit', [
            'actor_id' => $this->actor, 'action' => 'support.targets', 'allowed' => false,
        ]);
    }

    public function test_support_target_list_projects_only_fully_granted_active_accounts_and_stale_tab_is_blocked(): void
    {
        $this->promoteAdmin();
        $disabled = (string) Str::uuid();
        $partial = (string) Str::uuid();
        $future = (string) Str::uuid();
        $revoked = (string) Str::uuid();
        $self = $this->actor;
        DB::table('accounts')->insert(['id' => $disabled, 'disabled_at' => now()]);
        foreach ([$partial, $future, $revoked, $self] as $id) {
            DB::table('accounts')->insert(['id' => $id]);
        }
        foreach ([$this->a, $this->b] as $active) {
            $this->grantRow($active, 'support.open');
            $this->grantRow($active, 'account.read');
        }
        foreach (['support.open', 'account.read'] as $ability) {
            $this->grantRow($disabled, $ability);
            $this->grantRow($partial, $ability);
            $this->grantRow($future, $ability, ['granted_at' => now()->addHour()]);
            $this->grantRow($revoked, $ability, ['revoked_at' => now()]);
            $this->grantRow($self, $ability);
        }
        DB::table('panel_grants')->where('principal_id', $this->actor)
            ->where('account_id', $partial)->where('ability', 'account.read')->delete();

        $this->login($this->issue());
        $listed = $this->getJson('/api/v1/admin/support-targets')->assertOk();
        $this->assertStringContainsString('no-store', (string) $listed->headers->get('Cache-Control'));
        $targets = $listed->json('targets');
        $expected = [$this->a, $this->b];
        sort($expected);
        $this->assertSame($expected, array_column($targets, 'account_id'));
        foreach ($targets as $target) {
            $this->assertSame(['account_id', 'label', 'masked_id', 'status'], array_keys($target));
            $this->assertSame('unknown', $target['status']);
            $suffix = strtoupper(substr($target['account_id'], -4));
            $this->assertSame('••••-••••-••••-'.$suffix, $target['masked_id']);
            $this->assertStringContainsString($suffix, $target['label']);
        }
        $this->assertSame(['targets', 'pagination', 'stats', 'filters'], array_keys($listed->json()));
        $this->assertSame(
            ['page' => 1, 'per_page' => 10, 'total' => 2, 'total_pages' => 1],
            $listed->json('pagination')
        );
        $this->assertSame(
            ['total' => 2, 'new' => 0, 'established' => 0, 'unknown' => 2, 'new_percent' => 0],
            $listed->json('stats')
        );
        $this->assertSame(
            ['all' => 2, 'new' => 0, 'established' => 0, 'unknown' => 2],
            $listed->json('filters.statuses')
        );
        $this->assertStringNotContainsString($this->mobile, $listed->getContent());
        $this->assertDatabaseHas('panel_audit', [
            'actor_id' => $this->actor, 'action' => 'support.targets', 'allowed' => true,
        ]);

        $openA = $this->postJson('/api/v1/accounts/'.$this->a.'/support', ['reason' => 'first target'])->assertOk();
        $idA = $openA->json('support_id');
        $this->assertSame($this->a, $openA->json('account_id'));
        $this->withHeader('X-Support-Id', $idA)->getJson('/api/v1/accounts/'.$this->a)
            ->assertOk()->assertJsonPath('id', $this->a);
        $this->getJson('/api/v1/admin/support-targets')->assertForbidden();
        $this->assertSame(1, DB::table('panel_audit')
            ->where('actor_id', $this->actor)->where('action', 'support.targets')->where('allowed', false)->count());

        $openB = $this->postJson('/api/v1/accounts/'.$this->b.'/support', ['reason' => 'second target'])->assertOk();
        $idB = $openB->json('support_id');
        $this->assertNotSame($idA, $idB);
        $this->assertNotNull(DB::table('support_sessions')->where('id', $idA)->value('ended_at'));
        $this->withHeader('X-Support-Id', $idA)->getJson('/api/v1/accounts/'.$this->a)->assertNotFound();
        $this->withHeader('X-Support-Id', $idB)->getJson('/api/v1/accounts/'.$this->b)
            ->assertOk()->assertJsonPath('id', $this->b);
        $this->withHeader('X-Support-Id', $idB)->deleteJson('/api/v1/support')
            ->assertOk()->assertJsonPath('support_id', null)->assertJsonPath('account_id', null);
        $this->getJson('/api/v1/admin/support-targets')->assertOk();
    }

    public function test_support_reason_validation_audit_events_expiry_revocation_and_logout(): void
    {
        $this->promoteAdmin();
        $this->grantRow($this->b, 'support.open');
        $this->grantRow($this->b, 'account.read');
        $login = $this->login($this->issue());
        $csrf = $login->json('csrf');
        $path = '/api/v1/accounts/'.$this->b.'/support';
        $deniedBefore = DB::table('panel_audit')->where('action', 'support.open')->where('allowed', false)->count();
        $this->postJson($path, [])->assertUnprocessable();
        $this->postJson($path, ['reason' => str_repeat('x', 161)])->assertUnprocessable();
        $this->postJson($path, ['reason' => "   \t\n "])->assertUnprocessable();
        $this->assertSame($deniedBefore, DB::table('panel_audit')
            ->where('action', 'support.open')->where('allowed', false)->count());

        $unknown = (string) Str::uuid();
        $this->postJson('/api/v1/accounts/'.$unknown.'/support', ['reason' => 'unknown'])->assertNotFound();
        $this->postJson('/api/v1/accounts/'.$this->actor.'/support', ['reason' => 'self'])->assertNotFound();
        $this->postJson('/api/v1/accounts/'.$this->a.'/support', ['reason' => 'no grant'])->assertNotFound();
        foreach ([$unknown, $this->actor, $this->a] as $target) {
            $this->assertDatabaseHas('panel_audit', [
                'actor_id' => $this->actor, 'target_id' => $target, 'action' => 'support.open', 'allowed' => false,
            ]);
        }

        $reason = ' '.str_repeat('a', 158).' ';
        $opened = $this->postJson($path, ['reason' => $reason])->assertOk();
        $id = $opened->json('support_id');
        $this->assertDatabaseHas('support_sessions', [
            'id' => $id, 'reason' => trim($reason), 'actor_id' => $this->actor, 'account_id' => $this->b,
        ]);
        $this->getJson('/api/v1/session')->assertOk()
            ->assertJsonPath('support_id', $id)
            ->assertJsonPath('account_id', $this->b)
            ->assertJsonPath('can_configure', false);

        DB::table('support_sessions')->where('id', $id)->update(['expires_at' => now()->subMinute()]);
        $this->getJson('/api/v1/session')->assertOk()
            ->assertJsonPath('support_id', null)->assertJsonPath('account_id', null);
        $this->assertDatabaseHas('panel_audit', [
            'actor_id' => $this->actor, 'target_id' => $this->b, 'action' => 'support.expire', 'allowed' => false,
        ]);
        $this->assertNotNull(DB::table('support_sessions')->where('id', $id)->value('ended_at'));

        $id2 = $this->postJson($path, ['reason' => 'second review'])->assertOk()->json('support_id');
        $this->assertNotSame($id, $id2);
        DB::table('panel_grants')->where('principal_id', $this->actor)
            ->where('account_id', $this->b)->where('ability', 'account.read')->update(['revoked_at' => now()]);
        $this->getJson('/api/v1/session')->assertOk()
            ->assertJsonPath('support_id', null)->assertJsonPath('account_id', null);
        $this->assertDatabaseHas('panel_audit', [
            'actor_id' => $this->actor, 'target_id' => $this->b, 'action' => 'support.revoke', 'allowed' => false,
        ]);
        $this->assertNotNull(DB::table('support_sessions')->where('id', $id2)->value('ended_at'));

        $this->withHeader('X-Support-Id', (string) Str::uuid())->deleteJson('/api/v1/support')->assertNotFound();
        $this->assertDatabaseHas('panel_audit', [
            'actor_id' => $this->actor, 'action' => 'support.close', 'allowed' => false,
        ]);

        DB::table('panel_grants')->where('principal_id', $this->actor)
            ->where('account_id', $this->b)->where('ability', 'account.read')->update(['revoked_at' => null]);
        $id3 = $this->postJson($path, ['reason' => 'third review'])->assertOk()->json('support_id');
        $this->withHeader('X-CSRF-TOKEN', 'wrong')->postJson('/api/v1/logout', [])->assertStatus(419);
        $this->withHeader('X-CSRF-TOKEN', $csrf);
        $logout = $this->postJson('/api/v1/logout', [])->assertNoContent();
        $this->assertStringContainsString('no-store', (string) $logout->headers->get('Cache-Control'));
        $this->assertNotNull(DB::table('support_sessions')->where('id', $id3)->value('ended_at'));
        $this->assertDatabaseHas('panel_audit', [
            'actor_id' => $this->actor, 'target_id' => $this->b, 'action' => 'support.close', 'allowed' => true,
        ]);
        $this->getJson('/api/v1/session')->assertUnauthorized();
    }

    public function test_otp_settings_preserve_token_on_blank_update_and_reject_provider_or_password_failure(): void
    {
        $this->promoteAdmin();
        $this->login($this->issue());
        $this->getJson('/api/v1/settings/otp')->assertOk()
            ->assertJsonPath('from', '1234')
            ->assertJsonPath('pattern_id', 12)
            ->assertJsonMissingPath('token')
            ->assertJsonMissingPath('configuration');

        $this->putJson('/api/v1/settings/otp', [
            'password' => $this->secret, 'token' => '', 'from' => '4321',
            'pattern_id' => 99, 'variable' => 'next-code', 'format' => 'object',
        ])->assertOk()->assertJsonPath('from', '4321')->assertJsonPath('format', 'object')
            ->assertJsonMissingPath('token');
        $config = json_decode(Crypt::decryptString(DB::table('otp_settings')->value('configuration')), true, 512, JSON_THROW_ON_ERROR);
        $this->assertSame($this->token, $config['token']);
        $this->assertSame('4321', $config['from']);
        $this->assertDatabaseHas('panel_audit', [
            'actor_id' => $this->actor, 'action' => 'otp.configure', 'allowed' => true,
        ]);

        $falseBefore = DB::table('panel_audit')->where('actor_id', $this->actor)
            ->where('action', 'otp.configure')->where('allowed', false)->count();
        $this->creditUp = false;
        $this->putJson('/api/v1/settings/otp', [
            'password' => $this->secret, 'token' => '', 'from' => '5555',
            'pattern_id' => 7, 'variable' => 'fail-code', 'format' => 'string',
        ])->assertStatus(503);
        $unchanged = json_decode(Crypt::decryptString(DB::table('otp_settings')->value('configuration')), true, 512, JSON_THROW_ON_ERROR);
        $this->assertSame('4321', $unchanged['from']);
        $this->assertSame($this->token, $unchanged['token']);
        $this->assertSame($falseBefore + 1, DB::table('panel_audit')->where('actor_id', $this->actor)
            ->where('action', 'otp.configure')->where('allowed', false)->count());

        $this->creditUp = true;
        $this->putJson('/api/v1/settings/otp', [
            'password' => 'bad-password', 'token' => '', 'from' => '9999',
            'pattern_id' => 8, 'variable' => 'bad-code', 'format' => 'string',
        ])->assertForbidden();
        $this->assertSame($falseBefore + 2, DB::table('panel_audit')->where('actor_id', $this->actor)
            ->where('action', 'otp.configure')->where('allowed', false)->count());
        $still = json_decode(Crypt::decryptString(DB::table('otp_settings')->value('configuration')), true, 512, JSON_THROW_ON_ERROR);
        $this->assertSame('4321', $still['from']);
        $this->assertSame($this->token, $still['token']);
    }

    /** @return array<string, string> */
    private function navigationStatuses(array $navigation): array
    {
        $out = [];
        foreach ($navigation as $group) {
            foreach ($group['items'] as $item) {
                if (isset($item['url'])) {
                    $out[$item['url']] = $item['status'];
                } else {
                    foreach ($item['items'] as $child) {
                        $out[$child['url']] = $child['status'];
                    }
                }
            }
        }

        return $out;
    }

    public function test_customer_navigation_lists_ready_and_under_construction_pages(): void
    {
        $this->login($this->issue());
        $customer = $this->getJson('/api/v1/session')->assertOk();
        $this->assertSame('customer', $customer->json('role'));
        $this->assertSame(['فضای کاری', 'حساب کاربری'], array_column($customer->json('navigation'), 'title'));
        $this->assertSame([
            '/' => 'ready',
            '/identity' => 'ready',
            '/contacts' => 'ready',
            '/recipients' => 'ready',
            '/settings/profile' => 'ready',
            '/settings' => 'ready',
            '/settings/account' => 'under_construction',
            '/settings/notifications' => 'under_construction',
        ], $this->navigationStatuses($customer->json('navigation')));
        $this->assertIsString($customer->json('navigation_generation'));
        $this->assertMatchesRegularExpression('/\A[0-9a-f]{16}\z/', $customer->json('navigation_generation'));
    }

    public function test_admin_navigation_is_scoped_by_configuration_and_support(): void
    {
        $this->promoteAdmin();
        $this->grant($this->a, 'support.open');
        $this->grant($this->a, 'account.read');
        $this->login($this->issue());
        $admin = $this->getJson('/api/v1/session')->assertOk();
        $this->assertSame('admin', $admin->json('role'));
        $this->assertTrue($admin->json('can_configure'));
        $this->assertSame(['فضای کاری', 'حساب کاربری', 'مدیریت'], array_column($admin->json('navigation'), 'title'));
        $this->assertSame([
            '/' => 'ready',
            '/settings/profile' => 'ready',
            '/settings' => 'ready',
            '/settings/account' => 'under_construction',
            '/settings/notifications' => 'under_construction',
            '/users' => 'ready',
            '/settings/otp' => 'ready',
        ], $this->navigationStatuses($admin->json('navigation')));
        $adminGeneration = $admin->json('navigation_generation');
        $this->assertIsString($adminGeneration);

        DB::table('otp_settings')->where('id', 1)->update(['owner_id' => (string) Str::uuid()]);
        $unconfigured = $this->getJson('/api/v1/session')->assertOk();
        $this->assertFalse($unconfigured->json('can_configure'));
        $this->assertSame(['فضای کاری', 'حساب کاربری', 'مدیریت'], array_column($unconfigured->json('navigation'), 'title'));
        $unconfiguredLinks = $this->navigationStatuses($unconfigured->json('navigation'));
        $this->assertArrayHasKey('/users', $unconfiguredLinks);
        $this->assertArrayNotHasKey('/settings/otp', $unconfiguredLinks);
        DB::table('otp_settings')->where('id', 1)->update(['owner_id' => $this->actor]);

        $opened = $this->postJson('/api/v1/accounts/'.$this->a.'/support', ['reason' => 'navigation review'])
            ->assertOk()->json('support_id');
        $support = $this->getJson('/api/v1/session')->assertOk()
            ->assertJsonPath('support_id', $opened)
            ->assertJsonPath('can_configure', false);
        $this->assertSame(['فضای کاری'], array_column($support->json('navigation'), 'title'));
        $this->assertSame(['/' => 'ready'], $this->navigationStatuses($support->json('navigation')));
        $this->assertNotSame($adminGeneration, $support->json('navigation_generation'));

        $this->withHeader('X-Support-Id', $opened)->deleteJson('/api/v1/support', [])->assertOk()
            ->assertJsonPath('support_id', null);
        $restored = $this->getJson('/api/v1/session')->assertOk();
        $this->assertSame($adminGeneration, $restored->json('navigation_generation'));
        $this->assertArrayHasKey('/settings/otp', $this->navigationStatuses($restored->json('navigation')));
    }

    public function test_support_targets_search_filters_stats_sort_pagination_and_validation(): void
    {
        $this->travelTo(\Carbon\CarbonImmutable::parse('2026-12-23T12:00:00Z'));
        $this->promoteAdmin();
        $a = 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1';
        $b = 'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbb2';
        $c = 'cccccccc-cccc-4ccc-8ccc-ccccccccccc3';
        $d = '00000000-0000-4000-8000-000000000004';
        foreach ([
            [$a, '2026-12-21 10:00:00', true],
            [$b, '2026-10-01 10:00:00', true],
            [$c, '2026-12-22 10:00:00', false],
            [$d, '2026-12-22 10:00:00', true],
        ] as [$id, $createdAt, $createdGrant]) {
            DB::table('accounts')->insert(['id' => $id, 'created_at' => $createdAt]);
            $this->grantRow($id, 'support.open');
            $this->grantRow($id, 'account.read');
            if ($createdGrant) {
                $this->grantRow($id, 'account.created_at');
            }
        }
        $this->login($this->issue());
        $path = '/api/v1/admin/support-targets';
        $successBefore = DB::table('panel_audit')->where('actor_id', $this->actor)
            ->where('action', 'support.targets')->where('allowed', true)->count();

        $all = $this->getJson($path)->assertOk();
        $this->assertSame([$d, $a, $b, $c], array_column($all->json('targets'), 'account_id'));
        $this->assertSame(
            ['page' => 1, 'per_page' => 10, 'total' => 4, 'total_pages' => 1],
            $all->json('pagination')
        );
        $this->assertSame(
            ['total' => 4, 'new' => 2, 'established' => 1, 'unknown' => 1, 'new_percent' => 50],
            $all->json('stats')
        );
        $this->assertSame(
            ['all' => 4, 'new' => 2, 'established' => 1, 'unknown' => 1],
            $all->json('filters.statuses')
        );
        $byId = collect($all->json('targets'))->keyBy('account_id');
        $this->assertSame('new', $byId[$a]['status']);
        $this->assertSame('2026-12-21T10:00:00Z', $byId[$a]['created_at']);
        $this->assertSame('established', $byId[$b]['status']);
        $this->assertSame('2026-10-01T10:00:00Z', $byId[$b]['created_at']);
        $this->assertSame('unknown', $byId[$c]['status']);
        $this->assertArrayNotHasKey('created_at', $byId[$c]);
        $this->assertSame('new', $byId[$d]['status']);
        $this->assertSame('0004', substr($byId[$d]['label'], -4));

        $new = $this->getJson($path.'?status=new')->assertOk();
        $this->assertSame([$d, $a], array_column($new->json('targets'), 'account_id'));
        $this->assertSame(2, $new->json('pagination.total'));
        $this->assertSame(4, $new->json('stats.total'));
        $this->assertSame(2, $new->json('stats.new'));
        $this->assertSame(1, $new->json('stats.established'));

        $unknown = $this->getJson($path.'?status=unknown')->assertOk();
        $this->assertSame([$c], array_column($unknown->json('targets'), 'account_id'));
        $this->assertSame(1, $unknown->json('pagination.total'));
        $this->assertSame(4, $unknown->json('stats.total'));

        $dateSearch = $this->getJson($path.'?q='.rawurlencode('۱۴۰۵/۰۹/۳۰'))->assertOk();
        $this->assertSame([$a], array_column($dateSearch->json('targets'), 'account_id'));
        $this->assertSame(
            ['total' => 1, 'new' => 1, 'established' => 0, 'unknown' => 0, 'new_percent' => 100],
            $dateSearch->json('stats')
        );
        $this->assertSame(
            ['all' => 1, 'new' => 1, 'established' => 0, 'unknown' => 0],
            $dateSearch->json('filters.statuses')
        );
        $arabicDate = $this->getJson($path.'?q='.rawurlencode('١٤٠٥/٠٩/٣٠ ١٣:٣٠'))->assertOk();
        $this->assertSame([$a], array_column($arabicDate->json('targets'), 'account_id'));
        $minuteMiss = $this->getJson($path.'?q='.rawurlencode('1405/09/30 13:31'))->assertOk();
        $this->assertSame([], $minuteMiss->json('targets'));
        $this->assertSame(0, $minuteMiss->json('stats.total'));
        $this->assertNull($minuteMiss->json('stats.new_percent'));
        $invalidLeapSearch = $this->getJson($path.'?q='.rawurlencode('1402/12/30'))->assertOk();
        $this->assertSame([], $invalidLeapSearch->json('targets'));
        $yearSearch = $this->getJson($path.'?q=1405')->assertOk();
        $this->assertSame([$d, $a, $b], array_column($yearSearch->json('targets'), 'account_id'));
        $monthSearch = $this->getJson($path.'?q=1405/09')->assertOk();
        $this->assertSame([$a], array_column($monthSearch->json('targets'), 'account_id'));

        $zeroSearch = $this->getJson($path.'?q='.rawurlencode(' ۰۰۰۴ '))->assertOk();
        $this->assertSame([$d], array_column($zeroSearch->json('targets'), 'account_id'));
        $uuidSearch = $this->getJson($path.'?q='.rawurlencode('AAAA-AAAA'))->assertOk();
        $this->assertSame([$a], array_column($uuidSearch->json('targets'), 'account_id'));
        $labelSearch = $this->getJson($path.'?q='.rawurlencode('  حساب   کاربری  '))->assertOk();
        $this->assertSame([$d, $a, $b, $c], array_column($labelSearch->json('targets'), 'account_id'));

        $range = $this->getJson($path.'?created_from=2026-12-21T00:00:00Z&created_to=2026-12-22T00:00:00Z')->assertOk();
        $this->assertSame([$a], array_column($range->json('targets'), 'account_id'));
        $inclusive = $this->getJson($path.'?created_from=2026-12-21T10:00:00Z&created_to=2026-12-21T10:00:01Z')->assertOk();
        $this->assertSame([$a], array_column($inclusive->json('targets'), 'account_id'));
        $exclusiveTo = $this->getJson($path.'?created_from=2026-12-21T00:00:00Z&created_to=2026-12-21T10:00:00Z')->assertOk();
        $this->assertSame([], array_column($exclusiveTo->json('targets'), 'account_id'));
        $offsetDate = $this->getJson($path.'?created_from='.rawurlencode('2026-12-21T13:30:00+03:30'))->assertOk();
        $this->assertSame([$d, $a], array_column($offsetDate->json('targets'), 'account_id'));

        $sortedLabel = $this->getJson($path.'?sort=label&dir=asc')->assertOk();
        $this->assertSame([$d, $a, $b, $c], array_column($sortedLabel->json('targets'), 'account_id'));
        $sortedIdDesc = $this->getJson($path.'?sort=account_id&dir=desc')->assertOk();
        $this->assertSame([$c, $b, $a, $d], array_column($sortedIdDesc->json('targets'), 'account_id'));

        $page1 = $this->getJson($path.'?per_page=2&page=1')->assertOk();
        $this->assertSame([$d, $a], array_column($page1->json('targets'), 'account_id'));
        $this->assertSame(
            ['page' => 1, 'per_page' => 2, 'total' => 4, 'total_pages' => 2],
            $page1->json('pagination')
        );
        $page2 = $this->getJson($path.'?per_page=2&page=2')->assertOk();
        $this->assertSame([$b, $c], array_column($page2->json('targets'), 'account_id'));
        $beyond = $this->getJson($path.'?per_page=2&page=3')->assertOk();
        $this->assertSame([], $beyond->json('targets'));
        $this->assertSame(4, $beyond->json('pagination.total'));
        $this->assertSame(2, $beyond->json('pagination.total_pages'));
        $combined = $this->getJson($path.'?q=1405&status=new&per_page=1&page=2&sort=created_at&dir=asc')->assertOk();
        $this->assertSame([$d], array_column($combined->json('targets'), 'account_id'));
        $this->assertSame(2, $combined->json('pagination.total'));
        $this->assertSame(2, $combined->json('pagination.total_pages'));
        $this->assertSame(3, $combined->json('stats.total'));

        foreach ([
            'foo=1', 'status=active', 'sort=secret', 'dir=up', 'page=0', 'page=-1', 'per_page=51',
            'per_page=0', 'per_page=abc', 'page=1.5', 'created_from=not-a-date',
            'created_from=2026-12-21T10:00:00', 'created_from=2026-12-21T98:00:00Z',
            'created_from=2026-12-21T10:00:00+99:00', 'created_from=2026-12-22T00:00:00Z&created_to=2026-12-21T00:00:00Z',
            'q[]=x',
        ] as $query) {
            $this->getJson($path.'?'.$query)->assertStatus(422);
        }
        $this->getJson($path.'?q='.str_repeat('x', 101))->assertStatus(422);
        $this->assertSame(
            $successBefore + 22,
            DB::table('panel_audit')->where('actor_id', $this->actor)
                ->where('action', 'support.targets')->where('allowed', true)->count()
        );
        $this->assertDatabaseMissing('panel_audit', [
            'actor_id' => $this->actor, 'action' => 'support.targets', 'allowed' => false,
        ]);
    }
}
