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
        $token = Str::random(36);
        Http::preventStrayRequests();
        Http::fake(function ($request) use ($token) {
            $this->assertTrue($request->hasHeader('Authorization', $token));
            if (str_ends_with($request->url(), '/my/credit')) {
                return Http::response(['return' => ['status' => 200], 'data' => ['credit' => 100]]);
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
            'from' => '1234', 'token' => $token, 'pattern_id' => 12, 'variable' => 'test-code', 'format' => 'string',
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
}
