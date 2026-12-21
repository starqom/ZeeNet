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
    private string $sentCode;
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
        $token = Str::random(36);
        Http::preventStrayRequests();
        Http::fake(function ($request) use ($token) {
            $this->assertTrue($request->hasHeader('Authorization', $token));
            if (str_ends_with($request->url(), '/my/credit')) {
                return Http::response(['return' => ['status' => 200], 'data' => ['credit' => 100]]);
            }
            $this->assertSame('https://api-payamak.com/api/v3/rest/sms/pattern-send', $request->url());
            $this->assertSame([$this->mobile], $request['recipients']);
            $this->assertSame(12, $request['pattern_id']);
            $this->sentCode = json_decode($request['message'], true)['test-code'];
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

    private function issue(): array
    {
        $this->postJson('/api/v1/login', ['mobile' => $this->mobile, 'password' => $this->secret])
            ->assertStatus(202)->assertExactJson(['expires_in' => 120, 'resend_after' => 60]);
        return ['code' => $this->sentCode];
    }

    private function login(array $data): void
    {
        $response = $this->postJson('/api/v1/login/verify', $data)->assertOk()
            ->assertJsonPath('actor_id', $this->actor)->assertJsonMissingPath('password_hash');
        $this->assertNotSame($this->csrf, $response->json('csrf'));
        $this->withUnencryptedCookie($this->cookie, $response->getCookie($this->cookie, false)->getValue());
        $this->withHeader('X-CSRF-TOKEN', $response->json('csrf'));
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
        DB::table('panel_principals')->where('id', $this->actor)->increment('session_version');
        $this->getJson('/api/v1/session')->assertUnauthorized();
    }

    public function test_mfa_support_grants_tabs_revocation_exit_and_expiry(): void
    {
        DB::table('panel_principals')->where('id', $this->actor)->update([
            'role' => 'admin', 'password_hash' => Hash::make($this->secret), 'account_id' => null,
        ]);
        $data = $this->issue();
        $this->getJson('/api/v1/session')->assertUnauthorized();
        $this->login($data);
        $this->getJson('/api/v1/settings/otp')->assertOk()->assertJsonMissingPath('token');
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
}
