<?php

namespace Tests\Feature;

use App\Modules\Accounts\Mobile;
use Illuminate\Foundation\Testing\DatabaseTransactions;
use Illuminate\Support\Facades\Crypt;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Str;
use Tests\TestCase;

final class AccountLifecycleTest extends TestCase
{
    use DatabaseTransactions;
    use P3TestHelpers;

    protected function setUp(): void
    {
        parent::setUp();
        $this->setUpP3();
    }

    public function test_registration_verifies_simulated_otp_creates_account_auto_session_and_no_code_leak(): void
    {
        $mobile = $this->syntheticMobile();
        $password = $this->syntheticPassword();
        $response = $this->postJson('/api/v1/register', ['mobile' => $mobile, 'password' => $password])
            ->assertStatus(202)
            ->assertExactJson(['expires_in' => 120, 'resend_after' => 60]);
        $code = $this->latestOtpCode($mobile, 'register');
        $this->assertMatchesRegularExpression('/\A[0-9]{6}\z/', $code);
        $this->assertStringNotContainsString($code, (string) $response->getContent());
        $delivery = DB::table('panel_otp_deliveries')->orderByDesc('id')->first();
        $this->assertNotSame($code, $delivery->code_encrypted);
        $this->assertStringNotContainsString($code, (string) json_encode(DB::table('panel_otp_challenges')->get()));
        $this->assertDatabaseCount('accounts', 0);

        $verified = $this->postJson('/api/v1/register/verify', ['code' => $code])
            ->assertOk()
            ->assertJsonPath('role', 'customer')
            ->assertJsonPath('mobile_verified', true)
            ->assertJsonPath('identity_status', 'incomplete')
            ->assertJsonPath('admin_permissions', [])
            ->assertJsonMissingPath('password_hash')
            ->assertJsonMissingPath('mobile');
        $this->adoptSession($verified);
        $this->assertNotSame($code, (string) $verified->getContent());
        $account = $verified->json('account_id');
        $this->assertIsString($account);
        $this->assertDatabaseHas('accounts', ['id' => $account]);
        $this->assertDatabaseHas('panel_principals', [
            'account_id' => $account, 'role' => 'customer',
        ]);
        $this->assertDatabaseHas('identity_profiles', ['account_id' => $account, 'status' => 'incomplete']);
        $this->assertNotNull(DB::table('panel_otp_challenges')
            ->where('mobile_key', Mobile::key(Mobile::normalize($mobile)))
            ->where('purpose', 'register')->value('consumed_at'));

        $this->postJson('/api/v1/logout', [])->assertNoContent();
        $this->newAnonymousP3Session();
        $this->getJson('/api/v1/session')->assertUnauthorized();
        $this->postJson('/api/v1/register/verify', ['code' => $code])->assertUnauthorized();
        $this->postJson('/api/v1/register', ['mobile' => $mobile, 'password' => $password])->assertStatus(409);
    }

    public function test_registration_expiry_attempt_limit_and_resend_rules(): void
    {
        $this->postJson('/api/v1/register', ['mobile' => $m1 = $this->syntheticMobile(), 'password' => $this->syntheticPassword()])
            ->assertStatus(202);
        $code1 = $this->latestOtpCode($m1, 'register');
        $this->travel(3)->minutes();
        $this->postJson('/api/v1/register/verify', ['code' => $code1])->assertUnauthorized();

        $m2 = $this->syntheticMobile();
        $this->postJson('/api/v1/register', ['mobile' => $m2, 'password' => $this->syntheticPassword()])
            ->assertStatus(202);
        $code2 = $this->latestOtpCode($m2, 'register');
        for ($i = 0; $i < 3; $i++) {
            $bad = $code2 === '000000' ? '999999' : '000000';
            $this->postJson('/api/v1/register/verify', ['code' => $bad])->assertUnauthorized();
        }
        $this->postJson('/api/v1/register/verify', ['code' => $code2])->assertUnauthorized();
        $this->postJson('/api/v1/register/resend', ['mobile' => $m2])->assertStatus(429);
        $this->travel(16)->minutes();
        $this->postJson('/api/v1/register/resend', ['mobile' => $m2])->assertStatus(202);
        $code2b = $this->latestOtpCode($m2, 'register');
        $verifiedM2 = $this->postJson('/api/v1/register/verify', ['code' => $code2b])->assertOk();
        $this->adoptSession($verifiedM2);

        $m3 = $this->syntheticMobile();
        $this->postJson('/api/v1/register', ['mobile' => $m3, 'password' => $this->syntheticPassword()])
            ->assertStatus(202);
        $this->postJson('/api/v1/register/resend', ['mobile' => $m3])->assertStatus(429);
        $this->travel(61)->seconds();
        $this->postJson('/api/v1/register/resend', ['mobile' => $m3])->assertStatus(202);
        $this->travel(61)->seconds();
        $this->postJson('/api/v1/register/resend', ['mobile' => $m3])->assertStatus(202);
        $this->travel(61)->seconds();
        $this->postJson('/api/v1/register/resend', ['mobile' => $m3])->assertStatus(429);
        $this->travel(13)->minutes();
        $this->postJson('/api/v1/register/resend', ['mobile' => $m3])->assertStatus(202);
    }

    public function test_registration_validation_pending_session_binding_and_csrf(): void
    {
        $mobile = $this->syntheticMobile();
        $this->postJson('/api/v1/register', ['mobile' => '123', 'password' => $this->syntheticPassword()])->assertStatus(422);
        $this->postJson('/api/v1/register', ['mobile' => $mobile, 'password' => 'short'])->assertStatus(422);
        $this->postJson('/api/v1/register', ['mobile' => $mobile, 'password' => str_repeat('x', 73)])->assertStatus(422);
        $this->withHeader('X-CSRF-TOKEN', 'wrong')
            ->postJson('/api/v1/register', ['mobile' => $mobile, 'password' => $this->syntheticPassword()])
            ->assertStatus(419);
        $this->withHeader('X-CSRF-TOKEN', $this->p3Csrf);
        $this->postJson('/api/v1/register/resend', ['mobile' => $mobile])->assertUnauthorized();
        $this->postJson('/api/v1/register/verify', ['code' => '123456'])->assertUnauthorized();
        $this->postJson('/api/v1/register', ['mobile' => $mobile, 'password' => $this->syntheticPassword()])->assertStatus(202);
        $this->postJson('/api/v1/register/resend', ['mobile' => $this->syntheticMobile()])->assertStatus(422);
    }

    public function test_recovery_resets_password_bumps_session_version_and_logs_out(): void
    {
        $customer = $this->createCustomerRecord('incomplete');
        $login = $this->loginP3($customer);
        $cookieA = $login->getCookie($this->p3Cookie, false)->getValue();
        $tokenA = $login->json('csrf');
        $this->getJson('/api/v1/session')->assertOk()->assertJsonPath('actor_id', $customer['principal']);

        $this->newAnonymousP3Session();
        $this->postJson('/api/v1/recovery/request', ['mobile' => $customer['mobile']])
            ->assertStatus(202)
            ->assertExactJson(['expires_in' => 120, 'resend_after' => 60]);
        $code = $this->latestOtpCode($customer['mobile'], 'recovery');
        $this->postJson('/api/v1/recovery/verify', ['code' => $code, 'password' => 'short'])
            ->assertStatus(422);
        $newPassword = $this->syntheticPassword();
        $this->postJson('/api/v1/recovery/verify', ['code' => $code, 'password' => $newPassword])
            ->assertNoContent();
        $this->assertDatabaseHas('panel_principals', ['id' => $customer['principal'], 'session_version' => 2]);
        $this->assertDatabaseHas('panel_otp_challenges', [
            'mobile_key' => Mobile::key(Mobile::normalize($customer['mobile'])),
            'purpose' => 'recovery',
        ]);

        $this->freshSessionDriver();
        $this->flushHeaders();
        $this->withUnencryptedCookie($this->p3Cookie, $cookieA)
            ->withHeader('X-CSRF-TOKEN', $tokenA)
            ->getJson('/api/v1/session')->assertUnauthorized();

        $this->newAnonymousP3Session();
        $this->postJson('/api/v1/login', ['mobile' => $customer['mobile'], 'password' => $customer['password']])
            ->assertUnauthorized();
        $this->postJson('/api/v1/login', ['mobile' => $customer['mobile'], 'password' => $newPassword])
            ->assertStatus(202);
        $loginCode = $this->latestOtpCode($customer['mobile'], 'login');
        $fresh = $this->postJson('/api/v1/login/verify', ['code' => $loginCode])->assertOk()
            ->assertJsonPath('actor_id', $customer['principal']);
        $this->adoptSession($fresh);
        $this->postJson('/api/v1/logout', [])->assertNoContent();
        $this->getJson('/api/v1/session')->assertUnauthorized();
    }

    public function test_recovery_hides_unknown_mobile_and_enforces_expiry_attempts_and_resend(): void
    {
        $unknown = $this->syntheticMobile();
        $this->postJson('/api/v1/recovery/request', ['mobile' => $unknown])
            ->assertStatus(202)
            ->assertExactJson(['expires_in' => 120, 'resend_after' => 60]);
        $this->assertDatabaseMissing('panel_otp_deliveries', [
            'mobile_key' => Mobile::key(Mobile::normalize($unknown)),
        ]);
        $this->postJson('/api/v1/recovery/request', ['mobile' => 'bad'])->assertStatus(422);

        $customer = $this->createCustomerRecord('incomplete');
        $this->newAnonymousP3Session();
        $this->postJson('/api/v1/recovery/request', ['mobile' => $customer['mobile']])->assertStatus(202);
        $this->postJson('/api/v1/recovery/request', ['mobile' => $customer['mobile']])->assertStatus(429);
        $code = $this->latestOtpCode($customer['mobile'], 'recovery');
        $this->travel(3)->minutes();
        $this->postJson('/api/v1/recovery/verify', ['code' => $code, 'password' => $this->syntheticPassword()])
            ->assertUnauthorized();

        $this->travel(61)->seconds();
        $this->postJson('/api/v1/recovery/request', ['mobile' => $customer['mobile']])->assertStatus(202);
        $code2 = $this->latestOtpCode($customer['mobile'], 'recovery');
        for ($i = 0; $i < 3; $i++) {
            $bad = $code2 === '000000' ? '999999' : '000000';
            $this->postJson('/api/v1/recovery/verify', ['code' => $bad, 'password' => $this->syntheticPassword()])
                ->assertUnauthorized();
        }
        $this->postJson('/api/v1/recovery/verify', ['code' => $code2, 'password' => $this->syntheticPassword()])
            ->assertUnauthorized();
        $this->postJson('/api/v1/recovery/request', ['mobile' => $customer['mobile']])->assertStatus(429);
        $this->travel(16)->minutes();
        $this->postJson('/api/v1/recovery/request', ['mobile' => $customer['mobile']])->assertStatus(202);
        $code3 = $this->latestOtpCode($customer['mobile'], 'recovery');
        $this->postJson('/api/v1/recovery/verify', ['code' => $code3, 'password' => $new = $this->syntheticPassword()])
            ->assertNoContent();
        $this->assertTrue(password_verify($new, DB::table('panel_principals')
            ->where('id', $customer['principal'])->value('password_hash')));
        $this->assertNotSame($code3, DB::table('panel_otp_deliveries')
            ->orderByDesc('id')->value('code_encrypted'));
    }
}
