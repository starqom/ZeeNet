<?php

namespace Tests\Feature;

use App\Modules\Accounts\Mobile;
use App\Modules\Providers\QmSms;
use Illuminate\Foundation\Testing\DatabaseTransactions;
use Illuminate\Support\Carbon;
use Illuminate\Support\Facades\Crypt;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Http;
use Illuminate\Support\Str;
use Tests\TestCase;

final class OtpDeliverySettingsTest extends TestCase
{
    use DatabaseTransactions;
    use P3TestHelpers;

    private const API = 'https://api-payamak.com/api/v3/rest/';
    private const DEFAULT_TEMPLATE = 'کد ورود شما: {code}';

    private string $token;
    private bool $creditUp = true;
    private string $sendOutcome = 'accepted';
    private bool $authorizationValid = true;
    /** @var array<int, array{url:string, body:array}> */
    private array $providerRequests = [];
    /** @var array<string, string> */
    private array $sentCodes = [];
    /** @var array<int, object> */
    private array $dispatchDuringPost = [];
    /** @var array<int, string> */
    private array $seenDispatchIds = [];

    protected function setUp(): void
    {
        parent::setUp();
        $this->setUpP3();
        $this->token = Str::random(40);
        Http::preventStrayRequests();
        Http::fake(function ($request) {
            if (! $request->hasHeader('Authorization', $this->token)) {
                $this->authorizationValid = false;
            }
            if (str_ends_with($request->url(), '/my/credit')) {
                return $this->creditUp
                    ? Http::response(['return' => ['status' => 200], 'data' => ['credit' => 100]])
                    : Http::response(['return' => ['status' => 401]], 401);
            }
            $url = $request->url();
            $body = $request->data();
            $this->providerRequests[] = ['url' => $url, 'body' => $body];
            $dispatch = DB::table('otp_dispatches')->get()
                ->first(fn ($row) => ! in_array($row->id, $this->seenDispatchIds, true));
            $this->assertNotNull($dispatch, 'provider request must follow dispatch insertion');
            $this->seenDispatchIds[] = $dispatch->id;
            $this->dispatchDuringPost[] = $dispatch;
            if ($this->sendOutcome === 'http_503') {
                return Http::response(['return' => ['status' => 503]], 503);
            }
            if ($url === self::API.'sms/send') {
                $message = (string) ($body['message'] ?? '');
                if (preg_match('/(?<!\d)([0-9]{6})(?!\d)/', $message, $match)) {
                    $this->sentCodes[(string) $body['recipients'][0]] = $match[1];
                }
            } elseif ($url === self::API.'sms/pattern-send') {
                $message = $body['message'] ?? null;
                $params = is_string($message) ? json_decode($message, true) : $message;
                if (is_array($params) && count($params) === 1 && is_string(reset($params))) {
                    $this->sentCodes[(string) $body['recipients'][0]] = (string) reset($params);
                }
            }
            $messageId = $this->sendOutcome === 'invalid_id' ? null : 12345;

            return Http::response([
                'return' => ['status' => 200],
                'data' => ['messageid' => $messageId],
            ]);
        });
    }

    protected function tearDown(): void
    {
        Carbon::setTestNow();
        parent::tearDown();
    }

    private static function recipient(string $mobile): string
    {
        return '0'.substr((string) Mobile::normalize($mobile), 3);
    }

    /** @return array<string, array{url:string, body:array}> */
    private function sendRequests(string $path): array
    {
        $out = [];
        foreach ($this->providerRequests as $request) {
            if ($request['url'] === self::API.$path) {
                $out[] = $request;
            }
        }

        return $out;
    }

    private function codeFor(string $mobile): string
    {
        $recipient = self::recipient($mobile);
        $this->assertArrayHasKey($recipient, $this->sentCodes, 'provider did not receive a six-digit OTP for the recipient');
        $this->assertMatchesRegularExpression('/\A[0-9]{6}\z/', $this->sentCodes[$recipient]);

        return $this->sentCodes[$recipient];
    }

    private function loginAdmin(array $admin): void
    {
        $this->postJson('/api/v1/login', [
            'mobile' => $admin['mobile'],
            'password' => $admin['password'],
        ])->assertStatus(202);
        $code = $this->codeFor($admin['mobile']);
        $verified = $this->postJson('/api/v1/login/verify', ['code' => $code])->assertOk();
        $this->adoptSession($verified);
    }

    public function test_custom_variable_and_owner_only_probe_without_auth_challenge(): void
    {
        $admin = $this->createAdminRecord();
        $sms = app(QmSms::class);
        $sms->save($admin['principal'], [
            'from' => '1234', 'token' => $this->token, 'mode' => 'text',
            'template' => 'Login {my-code}', 'variable' => 'my-code',
        ]);
        $this->loginAdmin($admin);
        $this->assertMatchesRegularExpression('/^Login [0-9]{6}$/', $this->sendRequests('sms/send')[0]['body']['message']);
        $this->postJson('/api/v1/settings/otp/test', [
            'password' => $admin['password'], 'recipient' => 'forbidden',
        ])->assertStatus(422);
        $this->postJson('/api/v1/settings/otp/test', ['password' => $admin['password']])->assertStatus(202);
        $this->postJson('/api/v1/settings/otp/test', ['password' => $admin['password']])->assertStatus(429);
        $this->assertCount(2, $this->sendRequests('sms/send'));
        $this->assertSame([self::recipient($admin['mobile'])], $this->sendRequests('sms/send')[1]['body']['recipients']);
        $input = ['password' => $admin['password'], 'mode' => 'text', 'from' => '1234', 'variable' => 'my-code'];
        $this->putJson('/api/v1/settings/otp', $input + ['template' => '{code} {other}'])->assertStatus(422);
        $this->putJson('/api/v1/settings/otp', $input + ['template' => '{my-code}', 'enabled' => false])
            ->assertOk()->assertJsonPath('enabled', false);
        $this->assertFalse($sms->send($admin['principal'], (string) Str::uuid(), $admin['mobile'], '123456'));
        $this->assertCount(2, $this->sendRequests('sms/send'));
    }

    public function test_reissue_rotates_delivery_id_and_rejects_stale_session(): void
    {
        $admin = $this->createAdminRecord();
        $otp = app(\App\Modules\Accounts\OtpChallenges::class);
        $one = $otp->issue('register', $admin['mobile'], 'payload');
        $this->travel(61)->seconds();
        $two = $otp->issue('register', $admin['mobile'], expectedId: $one['id']);
        $this->assertNotSame($one['id'], $two['id']);
        $this->travel(61)->seconds();
        $this->assertNull($otp->issue('register', $admin['mobile'], expectedId: $one['id']));
        $this->assertNull($otp->consume($one['id'], 'register', $two['code']));
    }

    public function test_pattern_mode_uses_legacy_default_then_editable_variable_and_format(): void
    {
        $admin = $this->createAdminRecord();
        app(QmSms::class)->save($admin['principal'], [
            'from' => '1234', 'token' => $this->token, 'pattern_id' => 12,
            'variable' => 'verification-code', 'format' => 'string',
        ]);

        $this->postJson('/api/v1/login', [
            'mobile' => $admin['mobile'], 'password' => $admin['password'],
        ])->assertStatus(202);
        $first = $this->sendRequests('sms/pattern-send');
        $this->assertCount(1, $first);
        $this->assertSame('1234', $first[0]['body']['from']);
        $this->assertSame([self::recipient($admin['mobile'])], $first[0]['body']['recipients']);
        $this->assertSame(12, $first[0]['body']['pattern_id']);
        $this->assertSame(0, $first[0]['body']['type']);
        $this->assertIsString($first[0]['body']['message']);
        $params = json_decode($first[0]['body']['message'], true, 8, JSON_THROW_ON_ERROR);
        $this->assertSame(['verification-code'], array_keys($params));
        $code = $this->codeFor($admin['mobile']);
        $verified = $this->postJson('/api/v1/login/verify', ['code' => $code])->assertOk();
        $this->adoptSession($verified);
        $this->assertTrue($this->authorizationValid);

        $settings = $this->getJson('/api/v1/settings/otp')->assertOk()
            ->assertJsonPath('from', '1234')
            ->assertJsonPath('mode', 'pattern')
            ->assertJsonPath('pattern_id', 12)
            ->assertJsonPath('variable', 'verification-code')
            ->assertJsonPath('format', 'string')
            ->assertJsonPath('template', self::DEFAULT_TEMPLATE)
            ->assertJsonMissingPath('token');
        $this->assertStringNotContainsString($this->token, $settings->getContent());

        $updated = $this->putJson('/api/v1/settings/otp', [
            'password' => $admin['password'], 'token' => '', 'mode' => 'pattern',
            'from' => '4321', 'pattern_id' => 99, 'variable' => 'login-code', 'format' => 'object',
        ])->assertOk()
            ->assertJsonPath('from', '4321')
            ->assertJsonPath('mode', 'pattern')
            ->assertJsonPath('variable', 'login-code')
            ->assertJsonPath('format', 'object')
            ->assertJsonMissingPath('token');
        $this->assertStringNotContainsString($this->token, $updated->getContent());
        $stored = json_decode(Crypt::decryptString(DB::table('otp_settings')->value('configuration')), true, 512, JSON_THROW_ON_ERROR);
        $this->assertSame($this->token, $stored['token']);
        $this->assertSame('login-code', $stored['variable']);

        $this->logoutP3();
        $this->newAnonymousP3Session();
        $this->travel(61)->seconds();
        $this->postJson('/api/v1/login', [
            'mobile' => $admin['mobile'], 'password' => $admin['password'],
        ])->assertStatus(202);
        $requests = $this->sendRequests('sms/pattern-send');
        $this->assertCount(2, $requests);
        $latest = $requests[1];
        $this->assertSame('4321', $latest['body']['from']);
        $this->assertSame(99, $latest['body']['pattern_id']);
        $this->assertIsArray($latest['body']['message']);
        $this->assertSame(['login-code'], array_keys($latest['body']['message']));
        $this->assertSame($this->codeFor($admin['mobile']), $latest['body']['message']['login-code']);
        $this->assertTrue($this->authorizationValid);
    }

    public function test_settings_validate_and_persist_custom_text_mode_without_leaking_or_overwriting_token(): void
    {
        $admin = $this->createAdminRecord();
        app(QmSms::class)->save($admin['principal'], [
            'from' => '1234', 'token' => $this->token, 'pattern_id' => 12,
            'variable' => 'test-code', 'format' => 'string',
        ]);
        $this->loginAdmin($admin);

        $this->getJson('/api/v1/settings/otp')->assertOk()
            ->assertJsonPath('mode', 'pattern')
            ->assertJsonPath('template', self::DEFAULT_TEMPLATE)
            ->assertJsonMissingPath('token');

        $saved = $this->putJson('/api/v1/settings/otp', [
            'password' => $admin['password'], 'token' => '', 'mode' => 'text',
            'from' => '500010', 'variable' => 'verification-code',
            'template' => 'کد تایید شما: {code}',
        ])->assertOk()
            ->assertJsonPath('from', '500010')
            ->assertJsonPath('mode', 'text')
            ->assertJsonPath('variable', 'verification-code')
            ->assertJsonPath('template', 'کد تایید شما: {code}')
            ->assertJsonPath('pattern_id', 12)
            ->assertJsonPath('format', 'string')
            ->assertJsonMissingPath('token');
        $this->assertStringNotContainsString($this->token, $saved->getContent());
        $stored = json_decode(Crypt::decryptString(DB::table('otp_settings')->value('configuration')), true, 512, JSON_THROW_ON_ERROR);
        $this->assertSame($this->token, $stored['token']);
        $this->assertSame('text', $stored['mode']);
        $this->assertSame('کد تایید شما: {code}', $stored['template']);

        \Illuminate\Support\Facades\RateLimiter::clear('settings:'.$admin['principal']);
        $failedBefore = DB::table('panel_audit')->where('actor_id', $admin['principal'])
            ->where('action', 'otp.configure')->where('allowed', false)->count();
        $invalidPayloads = [
            ['mode' => 'text', 'from' => '500010', 'variable' => 'verification-code', 'template' => 'بدون جایگزین کد'],
            ['mode' => 'text', 'from' => '500010', 'variable' => 'verification-code', 'template' => ''],
            ['mode' => 'voice', 'from' => '500010', 'variable' => 'verification-code', 'template' => 'کد: {code}'],
            ['mode' => 'pattern', 'from' => '500010', 'variable' => 'verification-code', 'format' => 'string'],
            ['mode' => 'pattern', 'from' => '500010', 'variable' => 'verification-code', 'pattern_id' => 12],
            ['mode' => 'text', 'from' => '500010', 'variable' => 'verification-code', 'template' => "کد\x01: {code}"],
            ['mode' => 'text', 'from' => '500010', 'variable' => 'verification-code', 'template' => str_repeat('a', 495).'{code}'],
            ['mode' => 'pattern', 'from' => '500010', 'variable' => 'verification-code', 'pattern_id' => 0, 'format' => 'string'],
            ['mode' => 'pattern', 'from' => '500010', 'variable' => 'verification-code', 'pattern_id' => 2147483648, 'format' => 'string'],
        ];
        foreach ($invalidPayloads as $payload) {
            \Illuminate\Support\Facades\RateLimiter::clear('settings:'.$admin['principal']);
            $this->putJson('/api/v1/settings/otp', [
                'password' => $admin['password'], 'token' => '',
            ] + $payload)->assertStatus(422);
        }
        $this->assertSame($failedBefore + count($invalidPayloads), DB::table('panel_audit')
            ->where('actor_id', $admin['principal'])->where('action', 'otp.configure')->where('allowed', false)->count());

        \Illuminate\Support\Facades\RateLimiter::clear('settings:'.$admin['principal']);
        $this->creditUp = false;
        $this->putJson('/api/v1/settings/otp', [
            'password' => $admin['password'], 'token' => '', 'mode' => 'text',
            'from' => '5555', 'variable' => 'next-code', 'template' => 'کد جدید: {code}',
        ])->assertStatus(503);
        $this->creditUp = true;
        $unchanged = json_decode(Crypt::decryptString(DB::table('otp_settings')->value('configuration')), true, 512, JSON_THROW_ON_ERROR);
        $this->assertSame('500010', $unchanged['from']);
        $this->assertSame('text', $unchanged['mode']);
        $this->assertSame('کد تایید شما: {code}', $unchanged['template']);
        $this->assertSame($this->token, $unchanged['token']);

        $this->putJson('/api/v1/settings/otp', [
            'password' => 'bad-password', 'token' => '', 'mode' => 'text',
            'from' => '9999', 'variable' => 'bad-code', 'template' => 'کد بد: {code}',
        ])->assertForbidden();
        $still = json_decode(Crypt::decryptString(DB::table('otp_settings')->value('configuration')), true, 512, JSON_THROW_ON_ERROR);
        $this->assertSame('500010', $still['from']);
        $this->assertSame($this->token, $still['token']);
        $this->assertSame($failedBefore + count($invalidPayloads) + 2, DB::table('panel_audit')
            ->where('actor_id', $admin['principal'])->where('action', 'otp.configure')->where('allowed', false)->count());
        $this->assertTrue($this->authorizationValid);
    }

    public function test_custom_text_mode_sends_real_provider_text_for_login_registration_and_recovery(): void
    {
        $admin = $this->createAdminRecord();
        app(QmSms::class)->save($admin['principal'], [
            'from' => '500010', 'token' => $this->token, 'mode' => 'text',
            'template' => 'کد ورود شما: {code}',
        ]);
        Carbon::setTestNow('2026-12-26 12:00:00');

        $this->postJson('/api/v1/login', [
            'mobile' => $admin['mobile'], 'password' => $admin['password'],
        ])->assertStatus(202);
        $loginRequests = $this->sendRequests('sms/send');
        $this->assertCount(1, $loginRequests);
        $this->assertSame([], $this->sendRequests('sms/pattern-send'));
        $loginBody = $loginRequests[0]['body'];
        $this->assertSame('500010', $loginBody['from']);
        $this->assertSame([self::recipient($admin['mobile'])], $loginBody['recipients']);
        $this->assertSame(0, $loginBody['type']);
        $this->assertMatchesRegularExpression('/\Aکد ورود شما: [0-9]{6}\z/u', $loginBody['message']);
        $loginCode = $this->codeFor($admin['mobile']);
        $verified = $this->postJson('/api/v1/login/verify', ['code' => $loginCode])->assertOk();
        $this->assertStringNotContainsString($loginCode, (string) $verified->getContent());
        $this->adoptSession($verified);

        $this->logoutP3();
        $this->newAnonymousP3Session();
        $mobile = $this->syntheticMobile();
        $password = $this->syntheticPassword();
        $registered = $this->postJson('/api/v1/register', [
            'mobile' => $mobile, 'password' => $password,
        ])->assertStatus(202)->assertExactJson(['expires_in' => 120, 'resend_after' => 60]);
        $registerCode = $this->codeFor($mobile);
        $this->assertStringNotContainsString($registerCode, (string) $registered->getContent());
        $registerRequests = $this->sendRequests('sms/send');
        $this->assertCount(2, $registerRequests);
        $this->assertSame([self::recipient($mobile)], $registerRequests[1]['body']['recipients']);
        $this->assertMatchesRegularExpression('/\Aکد ورود شما: [0-9]{6}\z/u', $registerRequests[1]['body']['message']);
        $registeredVerification = $this->postJson('/api/v1/register/verify', ['code' => $registerCode])->assertOk();
        $this->adoptSession($registeredVerification);
        $this->postJson('/api/v1/register', [
            'mobile' => $mobile, 'password' => $password,
        ])->assertStatus(409);
        $this->assertCount(2, $this->sendRequests('sms/send'));

        $this->logoutP3();
        $this->newAnonymousP3Session();
        $this->postJson('/api/v1/recovery/request', ['mobile' => $admin['mobile']])->assertStatus(202);
        $recoveryCode = $this->codeFor($admin['mobile']);
        $recoveryRequests = $this->sendRequests('sms/send');
        $this->assertCount(3, $recoveryRequests);
        $this->assertSame([self::recipient($admin['mobile'])], $recoveryRequests[2]['body']['recipients']);
        $newPassword = $this->syntheticPassword();
        $this->postJson('/api/v1/recovery/verify', [
            'code' => $recoveryCode, 'password' => $newPassword,
        ])->assertNoContent();
        $this->assertTrue(password_verify($newPassword, DB::table('panel_principals')
            ->where('id', $admin['principal'])->value('password_hash')));

        $unknown = $this->syntheticMobile();
        $this->postJson('/api/v1/recovery/request', ['mobile' => $unknown])->assertStatus(202);
        $this->assertCount(3, $this->sendRequests('sms/send'));
        $this->assertSame(3, DB::table('otp_dispatches')->where('state', 'ACCEPTED')->count());
        foreach ($this->dispatchDuringPost as $dispatch) {
            $this->assertSame('UNKNOWN', $dispatch->state);
            $this->assertNull($dispatch->finished_at);
        }
        $this->assertTrue($this->authorizationValid);
    }

    public function test_dispatch_is_unknown_during_post_then_failed_send_is_unknown_without_retry(): void
    {
        $admin = $this->createAdminRecord();
        app(QmSms::class)->save($admin['principal'], [
            'from' => '1234', 'token' => $this->token, 'pattern_id' => 12,
            'variable' => 'verification-code', 'format' => 'string',
        ]);
        $this->sendOutcome = 'invalid_id';

        $this->postJson('/api/v1/login', [
            'mobile' => $admin['mobile'], 'password' => $admin['password'],
        ])->assertStatus(503);
        $this->assertCount(1, $this->sendRequests('sms/pattern-send'));
        $this->assertCount(1, $this->dispatchDuringPost);
        $this->assertSame('UNKNOWN', $this->dispatchDuringPost[0]->state);
        $this->assertNull($this->dispatchDuringPost[0]->finished_at);
        $this->assertDatabaseCount('otp_dispatches', 1);
        $dispatch = DB::table('otp_dispatches')->first();
        $this->assertSame('UNKNOWN', $dispatch->state);
        $this->assertNotNull($dispatch->finished_at);
        $this->assertDatabaseHas('login_challenges', ['principal_id' => $admin['principal'], 'issues' => 1]);
        $this->assertSame(0, DB::table('login_challenges')->where('principal_id', $admin['principal'])->whereNotNull('consumed_at')->count());
        $this->assertTrue($this->authorizationValid);
    }

    public function test_failed_provider_resend_keeps_rotated_challenge_bound_to_session(): void
    {
        $admin = $this->createAdminRecord();
        app(QmSms::class)->save($admin['principal'], [
            'from' => '500010', 'token' => $this->token, 'mode' => 'text',
            'template' => self::DEFAULT_TEMPLATE,
        ]);
        $mobile = $this->syntheticMobile();
        $password = $this->syntheticPassword();
        $canonical = Mobile::normalize($mobile);
        $this->assertNotNull($canonical);
        $mobileKey = Mobile::key($canonical);

        $this->postJson('/api/v1/register', ['mobile' => $mobile, 'password' => $password])
            ->assertStatus(202);
        $firstCode = $this->codeFor($mobile);
        $firstChallenge = DB::table('panel_otp_challenges')
            ->where('mobile_key', $mobileKey)->where('purpose', 'register')->value('id');
        $this->assertIsString($firstChallenge);

        $this->travel(61)->seconds();
        $this->sendOutcome = 'http_503';
        $this->postJson('/api/v1/register/resend', ['mobile' => $mobile])->assertStatus(503);
        $rotated = DB::table('panel_otp_challenges')
            ->where('mobile_key', $mobileKey)->where('purpose', 'register')->value('id');
        $this->assertIsString($rotated);
        $this->assertNotSame($firstChallenge, $rotated);

        $this->postJson('/api/v1/register/verify', ['code' => $firstCode])->assertUnauthorized();
        $this->travel(61)->seconds();
        $this->sendOutcome = 'accepted';
        $this->postJson('/api/v1/register/resend', ['mobile' => $mobile])->assertStatus(202);
        $this->postJson('/api/v1/register/verify', ['code' => $this->codeFor($mobile)])
            ->assertOk()
            ->assertJsonPath('role', 'customer');
    }

    public function test_custom_text_transport_failure_returns_503_once_per_request(): void
    {
        $admin = $this->createAdminRecord();
        app(QmSms::class)->save($admin['principal'], [
            'from' => '500010', 'token' => $this->token, 'mode' => 'text',
            'template' => 'کد ورود شما: {code}',
        ]);
        $this->sendOutcome = 'http_503';

        $this->postJson('/api/v1/login', [
            'mobile' => $admin['mobile'], 'password' => $admin['password'],
        ])->assertStatus(503);
        $this->assertCount(1, $this->sendRequests('sms/send'));
        $this->assertDatabaseCount('otp_dispatches', 1);
        $row = DB::table('otp_dispatches')->first();
        $this->assertSame('UNKNOWN', $row->state);
        $this->assertNotNull($row->finished_at);
        $this->assertSame('UNKNOWN', $this->dispatchDuringPost[0]->state);
        $this->assertNull($this->dispatchDuringPost[0]->finished_at);
        $this->assertTrue($this->authorizationValid);
    }

    public function test_inactive_fields_keep_prior_values_when_switching_or_sending_null(): void
    {
        $admin = $this->createAdminRecord();
        app(QmSms::class)->save($admin['principal'], [
            'from' => '1234', 'token' => $this->token, 'pattern_id' => 12,
            'variable' => 'test-code', 'format' => 'string',
        ]);
        $this->loginAdmin($admin);
        $customText = 'کد ورود شما: {code}';

        $this->putJson('/api/v1/settings/otp', [
            'password' => $admin['password'], 'token' => '', 'mode' => 'text',
            'from' => '500010', 'variable' => 'verification-code', 'template' => $customText,
        ])->assertOk()
            ->assertJsonPath('pattern_id', 12)
            ->assertJsonPath('format', 'string')
            ->assertJsonPath('template', $customText);

        \Illuminate\Support\Facades\RateLimiter::clear('settings:'.$admin['principal']);
        $this->putJson('/api/v1/settings/otp', [
            'password' => $admin['password'], 'token' => '', 'mode' => 'text',
            'from' => '500010', 'variable' => 'verification-code', 'template' => $customText,
            'pattern_id' => null, 'format' => null,
        ])->assertOk()
            ->assertJsonPath('mode', 'text')
            ->assertJsonPath('pattern_id', 12)
            ->assertJsonPath('format', 'string')
            ->assertJsonPath('template', $customText);
        $this->getJson('/api/v1/settings/otp')->assertOk()
            ->assertJsonPath('pattern_id', 12)
            ->assertJsonPath('format', 'string')
            ->assertJsonPath('template', $customText);
        $stored = json_decode(Crypt::decryptString(DB::table('otp_settings')->value('configuration')), true, 512, JSON_THROW_ON_ERROR);
        $this->assertSame(12, $stored['pattern_id']);
        $this->assertSame('string', $stored['format']);
        $this->assertSame($customText, $stored['template']);

        \Illuminate\Support\Facades\RateLimiter::clear('settings:'.$admin['principal']);
        $this->putJson('/api/v1/settings/otp', [
            'password' => $admin['password'], 'token' => '', 'mode' => 'pattern',
            'from' => '4321', 'variable' => 'login-code', 'pattern_id' => 77, 'format' => 'object',
            'template' => null,
        ])->assertOk()
            ->assertJsonPath('mode', 'pattern')
            ->assertJsonPath('pattern_id', 77)
            ->assertJsonPath('format', 'object')
            ->assertJsonPath('template', $customText);
        $stored = json_decode(Crypt::decryptString(DB::table('otp_settings')->value('configuration')), true, 512, JSON_THROW_ON_ERROR);
        $this->assertSame('pattern', $stored['mode']);
        $this->assertSame(77, $stored['pattern_id']);
        $this->assertSame('object', $stored['format']);
        $this->assertSame($customText, $stored['template']);
    }

    public function test_omitted_mode_defaults_to_pattern_consistently_for_validation_and_storage(): void
    {
        $admin = $this->createAdminRecord();
        $customText = 'کد سفارشی: {code}';
        app(QmSms::class)->save($admin['principal'], [
            'from' => '500010', 'token' => $this->token, 'mode' => 'text',
            'template' => $customText,
        ]);
        $this->loginAdmin($admin);

        \Illuminate\Support\Facades\RateLimiter::clear('settings:'.$admin['principal']);
        $this->putJson('/api/v1/settings/otp', [
            'password' => $admin['password'], 'token' => '',
            'from' => '4321', 'pattern_id' => 44, 'variable' => 'login-code', 'format' => 'object',
        ])->assertOk()
            ->assertJsonPath('mode', 'pattern')
            ->assertJsonPath('pattern_id', 44)
            ->assertJsonPath('format', 'object')
            ->assertJsonPath('template', $customText);
        $stored = json_decode(Crypt::decryptString(DB::table('otp_settings')->value('configuration')), true, 512, JSON_THROW_ON_ERROR);
        $this->assertSame('pattern', $stored['mode']);
        $this->assertSame(44, $stored['pattern_id']);
        $this->assertSame('object', $stored['format']);
        $this->assertSame($customText, $stored['template']);
    }

    public function test_legacy_encrypted_row_normalizes_missing_mode_and_template(): void
    {
        $admin = $this->createAdminRecord();
        DB::table('otp_settings')->insert([
            'id' => 1,
            'owner_id' => $admin['principal'],
            'configuration' => Crypt::encryptString(json_encode([
                'from' => '1234', 'token' => $this->token, 'pattern_id' => 12,
                'variable' => 'verification-code', 'format' => 'object',
            ], JSON_THROW_ON_ERROR)),
            'updated_at' => now(),
        ]);
        $this->loginAdmin($admin);

        $response = $this->getJson('/api/v1/settings/otp')->assertOk()
            ->assertJsonPath('from', '1234')
            ->assertJsonPath('mode', 'pattern')
            ->assertJsonPath('pattern_id', 12)
            ->assertJsonPath('variable', 'verification-code')
            ->assertJsonPath('format', 'object')
            ->assertJsonPath('template', self::DEFAULT_TEMPLATE)
            ->assertJsonMissingPath('token');
        $this->assertStringNotContainsString($this->token, $response->getContent());
    }

    public function test_service_save_rejects_invalid_template_and_pattern_bounds_directly(): void
    {
        $admin = $this->createAdminRecord();
        $sms = app(QmSms::class);
        $cases = [
            ['mode' => 'text', 'from' => '500010', 'variable' => 'verification-code', 'template' => "کد\x01 {code}"],
            ['mode' => 'text', 'from' => '500010', 'variable' => 'verification-code', 'template' => str_repeat('a', 495).'{code}'],
            ['mode' => 'pattern', 'from' => '500010', 'variable' => 'verification-code', 'pattern_id' => 0, 'format' => 'string'],
            ['mode' => 'pattern', 'from' => '500010', 'variable' => 'verification-code', 'pattern_id' => 2147483648, 'format' => 'string'],
            ['mode' => null, 'from' => '500010', 'variable' => 'verification-code', 'template' => 'کد: {code}'],
        ];
        foreach ($cases as $case) {
            try {
                $sms->save($admin['principal'], ['token' => $this->token] + $case);
                $this->fail('invalid OTP settings were accepted by QmSms::save');
            } catch (\Symfony\Component\HttpKernel\Exception\HttpExceptionInterface $failure) {
                $this->assertSame(422, $failure->getStatusCode());
            }
        }
        $this->assertDatabaseCount('otp_settings', 0);
        $this->assertSame([], $this->providerRequests);
    }
}
