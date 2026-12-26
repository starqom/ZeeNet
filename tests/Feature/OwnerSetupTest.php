<?php

namespace Tests\Feature;

use App\Modules\Accounts\Mobile;
use Illuminate\Foundation\Testing\DatabaseTransactions;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Http;
use Illuminate\Support\Str;
use Tests\TestCase;

final class OwnerSetupTest extends TestCase
{
    use DatabaseTransactions;

    public function test_install_is_private_atomic_and_one_time(): void
    {
        $this->assertSame('testing', config('app.env'));
        $this->assertDatabaseCount('panel_principals', 0);
        $file = tempnam(sys_get_temp_dir(), 'setup-');
        $key = Str::random(48);
        file_put_contents($file, $key);
        config(['zeenet.files.ZN_SETUP_FILE' => $file]);
        try {
            Http::preventStrayRequests();
            Http::fake(['https://api-payamak.com/api/v3/rest/my/credit' => Http::sequence()
                ->push(['status' => 401], 401)
                ->push(['return' => ['status' => 200], 'data' => ['credit' => 100]])]);
            $this->withServerVariables(['REMOTE_ADDR' => 'fd01:'.bin2hex(random_bytes(2)).'::2']);
            $response = $this->getJson('/api/v1/csrf')->assertJsonPath('setup', true)
                ->assertJsonPath('defaults.from', '500010')
                ->assertJsonPath('defaults.pattern_id', 1891)
                ->assertJsonPath('defaults.variable', 'verification-code')
                ->assertJsonPath('defaults.format', 'string')
                ->assertJsonPath('defaults.mode', 'pattern')
                ->assertJsonPath('defaults.template', 'کد ورود شما: {code}');
            $cookie = config('session.cookie');
            $this->withCredentials()->withUnencryptedCookie($cookie, $response->getCookie($cookie, false)->getValue());
            $this->withHeader('X-CSRF-TOKEN', $response->json('csrf'));
            $password = Str::random(40);
            $token = Str::random(40);
            $mobile = '09'.random_int(100000000, 999999999);
            $body = [
                'mobile' => $mobile, 'password' => $password, 'password_confirmation' => $password,
                'token' => $token, 'from' => '1234', 'pattern_id' => '17', 'variable' => 'test-code',
                'format' => 'string', 'setup_key' => $key,
            ];
            $this->postJson('/api/v1/setup', ['setup_key' => 'invalid'] + $body)->assertForbidden();
            Http::assertNothingSent();
            $this->postJson('/api/v1/setup', $body)->assertStatus(503);
            $this->assertDatabaseCount('panel_principals', 0);
            $this->postJson('/api/v1/setup', $body)->assertNoContent();
            $this->assertDatabaseCount('panel_principals', 1);
            $this->assertDatabaseHas('panel_principals', ['mobile_key' => Mobile::key(Mobile::normalize($mobile))]);
            $this->assertStringNotContainsString($token, DB::table('otp_settings')->value('configuration'));
            $response = $this->getJson('/api/v1/csrf')->assertJsonPath('setup', false);
            $this->withUnencryptedCookie($cookie, $response->getCookie($cookie, false)->getValue());
            $this->withHeader('X-CSRF-TOKEN', $response->json('csrf'));
            $this->postJson('/api/v1/setup', $body)->assertNotFound();
            Http::assertSentCount(2);
        } finally {
            config(['zeenet.files.ZN_SETUP_FILE' => null]);
            unlink($file);
        }
    }

    public function test_setup_defaults_are_public_whitelisted_and_bad_file_falls_back(): void
    {
        $this->assertSame('testing', config('app.env'));
        $setup = tempnam(sys_get_temp_dir(), 'setup-');
        $defaults = tempnam(sys_get_temp_dir(), 'defaults-');
        file_put_contents($setup, Str::random(48));
        file_put_contents($defaults, json_encode([
            'from' => '777', 'pattern_id' => 88, 'variable' => 'custom-code',
            'format' => 'object', 'mode' => 'pattern', 'template' => 'کد سفارشی: {code}',
            'token' => 'never-return-this', 'extra' => 'hidden',
        ], JSON_THROW_ON_ERROR));
        config([
            'zeenet.files.ZN_SETUP_FILE' => $setup,
            'zeenet.files.ZN_DEFAULTS_FILE' => $defaults,
        ]);
        try {
            $response = $this->withServerVariables(['REMOTE_ADDR' => 'fd02:'.bin2hex(random_bytes(2)).'::3'])
                ->getJson('/api/v1/csrf')->assertOk()
                ->assertJsonPath('setup', true)
                ->assertJsonPath('defaults.from', '777')
                ->assertJsonPath('defaults.pattern_id', 88)
                ->assertJsonPath('defaults.variable', 'custom-code')
                ->assertJsonPath('defaults.format', 'object')
                ->assertJsonPath('defaults.mode', 'pattern')
                ->assertJsonPath('defaults.template', 'کد سفارشی: {code}')
                ->assertJsonMissingPath('defaults.token')
                ->assertJsonMissingPath('defaults.extra');
            $this->assertStringNotContainsString('never-return-this', $response->getContent());

            file_put_contents($defaults, '{invalid json');
            $this->getJson('/api/v1/csrf')->assertOk()
                ->assertJsonPath('defaults.from', '500010')
                ->assertJsonPath('defaults.pattern_id', 1891)
                ->assertJsonPath('defaults.variable', 'verification-code')
                ->assertJsonPath('defaults.format', 'string')
                ->assertJsonPath('defaults.mode', 'pattern')
                ->assertJsonPath('defaults.template', 'کد ورود شما: {code}');

            file_put_contents($defaults, 'null');
            $this->getJson('/api/v1/csrf')->assertOk()
                ->assertJsonPath('defaults.from', '500010');
        } finally {
            config([
                'zeenet.files.ZN_SETUP_FILE' => null,
                'zeenet.files.ZN_DEFAULTS_FILE' => null,
            ]);
            unlink($setup);
            unlink($defaults);
        }
    }
}
