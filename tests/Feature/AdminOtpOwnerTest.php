<?php

namespace Tests\Feature;

use App\Modules\Accounts\Contracts\AdminDirectory;
use App\Modules\Providers\QmSms;
use Illuminate\Foundation\Testing\DatabaseTransactions;
use Illuminate\Support\Facades\Crypt;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Http;
use Illuminate\Support\Str;
use Tests\TestCase;

final class AdminOtpOwnerTest extends TestCase
{
    use DatabaseTransactions;
    use P3TestHelpers;

    private const API = 'https://api-payamak.com/api/v3/rest/';
    private const DEFAULT_TEMPLATE = 'کد ورود شما: {code}';

    protected function setUp(): void
    {
        parent::setUp();
        $this->setUpP3();
        DB::table('otp_settings')->delete();
        Http::preventStrayRequests();
    }

    /**
     * @return array<int, string>
     */
    private function navigationUrls(array $navigation): array
    {
        $urls = [];
        $walk = function (array $items) use (&$walk, &$urls): void {
            foreach ($items as $item) {
                if (is_array($item) && isset($item['url']) && is_string($item['url'])) {
                    $urls[] = $item['url'];
                }
                if (is_array($item) && isset($item['items']) && is_array($item['items'])) {
                    $walk($item['items']);
                }
            }
        };
        $walk($navigation);

        return $urls;
    }

    /**
     * @param  array{account:string, principal:string, mobile:string, password:string}  $admin
     */
    private function loginAdminWithSimulation(array $admin): void
    {
        $this->postJson('/api/v1/login', [
            'mobile' => $admin['mobile'],
            'password' => $admin['password'],
        ])->assertStatus(202)->assertExactJson(['expires_in' => 120, 'resend_after' => 60]);
        $code = $this->latestOtpCode($admin['mobile'], 'login');
        $verified = $this->postJson('/api/v1/login/verify', ['code' => $code])->assertOk();
        $this->adoptSession($verified);
    }

    public function test_admin_without_settings_row_is_owner_and_sees_schema_valid_defaults(): void
    {
        Http::fake(function () {
            throw new \RuntimeException('unexpected provider request while unconfigured');
        });
        $sms = app(QmSms::class);
        $this->assertNull($sms->owner());
        $this->assertInstanceOf(AdminDirectory::class, app(AdminDirectory::class));

        $admin = $this->createAdminRecord();
        $this->assertSame($admin['principal'], app(AdminDirectory::class)->adminId());
        $this->assertSame($admin['principal'], $sms->owner());
        $this->assertFalse($sms->configured());
        $this->assertDatabaseCount('otp_settings', 0);

        $this->loginAdminWithSimulation($admin);
        Http::assertNothingSent();

        $session = $this->getJson('/api/v1/session')->assertOk()
            ->assertJsonPath('role', 'admin')
            ->assertJsonPath('can_configure', true);
        $this->assertContains('/settings/otp', $this->navigationUrls($session->json('navigation')));

        $settings = $this->getJson('/api/v1/settings/otp')->assertOk()
            ->assertJsonPath('enabled', true)
            ->assertJsonPath('provider', 'qmsms')
            ->assertJsonPath('from', '500010')
            ->assertJsonPath('mode', 'pattern')
            ->assertJsonPath('pattern_id', 1891)
            ->assertJsonPath('variable', 'verification-code')
            ->assertJsonPath('format', 'string')
            ->assertJsonPath('template', self::DEFAULT_TEMPLATE)
            ->assertJsonMissingPath('token')
            ->assertJsonMissingPath('configuration');
        $this->assertCount(8, $settings->json());
        $this->assertFalse($sms->configured());
        Http::assertNothingSent();
    }

    public function test_owner_only_nullable_placeholder_can_be_configured_without_leaking_token(): void
    {
        $admin = $this->createAdminRecord();
        DB::table('otp_settings')->insert([
            'id' => 1,
            'owner_id' => $admin['principal'],
            'configuration' => null,
            'updated_at' => now(),
        ]);
        $sms = app(QmSms::class);
        $this->assertSame($admin['principal'], $sms->owner());
        $this->assertFalse($sms->configured());

        $this->loginAdminWithSimulation($admin);

        $token = 'synthetic-'.bin2hex(random_bytes(12));
        Http::fake([
            self::API.'my/credit' => Http::response([
                'return' => ['status' => 200],
                'data' => ['credit' => 100],
            ]),
        ]);
        $saved = $this->putJson('/api/v1/settings/otp', [
            'password' => $admin['password'],
            'token' => $token,
            'from' => '500010',
            'mode' => 'text',
            'variable' => 'login-code',
            'template' => 'رمز ورود: {code}',
        ])->assertOk()
            ->assertJsonPath('enabled', true)
            ->assertJsonPath('from', '500010')
            ->assertJsonPath('mode', 'text')
            ->assertJsonPath('pattern_id', 1891)
            ->assertJsonPath('variable', 'login-code')
            ->assertJsonPath('format', 'string')
            ->assertJsonPath('template', 'رمز ورود: {code}')
            ->assertJsonMissingPath('token');

        $this->assertTrue($sms->configured());
        $this->assertSame($admin['principal'], DB::table('otp_settings')->where('id', 1)->value('owner_id'));
        $stored = json_decode(
            Crypt::decryptString((string) DB::table('otp_settings')->where('id', 1)->value('configuration')),
            true,
            512,
            JSON_THROW_ON_ERROR
        );
        $this->assertSame($token, $stored['token']);
        $this->assertSame('text', $stored['mode']);
        $this->assertSame('login-code', $stored['variable']);
        $this->assertStringNotContainsString($token, $saved->getContent());
        Http::assertSentCount(1);
        Http::assertNotSent(fn ($request) => str_ends_with($request->url(), '/sms/send')
            || str_ends_with($request->url(), '/sms/pattern-send'));
    }

    public function test_migration_backfills_once_for_existing_admin_and_preserves_configured_row(): void
    {
        $path = app_path('Modules/Providers/Migrations/2026_12_26_000001_allow_owner_only_otp_settings.php');
        $this->assertFileExists($path);
        $migration = require $path;

        $this->assertDatabaseCount('otp_settings', 0);
        $this->assertDatabaseCount('panel_principals', 0);
        $migration->up();
        $this->assertDatabaseCount('otp_settings', 0);

        $admin = $this->createAdminRecord();
        $migration->up();
        $row = DB::table('otp_settings')->where('id', 1)->first();
        $this->assertNotNull($row);
        $this->assertSame($admin['principal'], $row->owner_id);
        $this->assertNull($row->configuration);
        $this->assertNotNull($row->updated_at);

        $configuration = Crypt::encryptString(json_encode(['from' => '7777'], JSON_THROW_ON_ERROR));
        DB::table('otp_settings')->where('id', 1)->update([
            'configuration' => $configuration,
            'updated_at' => '2026-01-02 03:04:05+00',
        ]);
        $before = DB::table('otp_settings')->where('id', 1)->first();
        $migration->up();
        $after = DB::table('otp_settings')->where('id', 1)->first();
        $this->assertSame($before->owner_id, $after->owner_id);
        $this->assertSame($before->configuration, $after->configuration);
        $this->assertSame($before->updated_at, $after->updated_at);
        $this->assertSame($configuration, $after->configuration);
    }

    public function test_migration_down_removes_placeholder_and_restores_not_null(): void
    {
        $path = app_path('Modules/Providers/Migrations/2026_12_26_000001_allow_owner_only_otp_settings.php');
        $this->assertFileExists($path);
        $migration = require $path;
        $admin = $this->createAdminRecord();

        $migration->up();
        $this->assertDatabaseHas('otp_settings', [
            'id' => 1,
            'owner_id' => $admin['principal'],
            'configuration' => null,
        ]);

        $migration->down();
        $this->assertDatabaseCount('otp_settings', 0);
        $nullable = DB::selectOne(
            "SELECT is_nullable FROM information_schema.columns WHERE table_schema = 'public' AND table_name = ? AND column_name = ?",
            ['otp_settings', 'configuration']
        );
        $this->assertSame('NO', $nullable?->is_nullable);

        $migration->up();
        $nullable = DB::selectOne(
            "SELECT is_nullable FROM information_schema.columns WHERE table_schema = 'public' AND table_name = ? AND column_name = ?",
            ['otp_settings', 'configuration']
        );
        $this->assertSame('YES', $nullable?->is_nullable);
        $this->assertDatabaseHas('otp_settings', [
            'id' => 1,
            'owner_id' => $admin['principal'],
            'configuration' => null,
        ]);
    }

    public function test_secondary_admin_and_persisted_owner_mismatch_remain_fail_closed(): void
    {
        Http::fake(function () {
            throw new \RuntimeException('unexpected provider request while unconfigured');
        });
        $first = $this->createAdminRecord('Synthetic-First-Pass-1');
        $second = $this->createAdminRecord('Synthetic-Second-Pass-2');
        $owner = strcmp($first['principal'], $second['principal']) < 0 ? $first : $second;
        $secondary = $owner === $first ? $second : $first;
        $sms = app(QmSms::class);
        $this->assertSame($owner['principal'], $sms->owner());

        $this->loginAdminWithSimulation($secondary);
        $secondarySession = $this->getJson('/api/v1/session')->assertOk()
            ->assertJsonPath('can_configure', false);
        $this->assertNotContains('/settings/otp', $this->navigationUrls($secondarySession->json('navigation')));
        $this->getJson('/api/v1/settings/otp')->assertForbidden();
        $this->putJson('/api/v1/settings/otp', [
            'password' => $secondary['password'],
        ])->assertForbidden();

        $this->logoutP3();
        $this->newAnonymousP3Session();
        $persisted = (string) Str::uuid();
        DB::table('otp_settings')->insert([
            'id' => 1,
            'owner_id' => $persisted,
            'configuration' => null,
            'updated_at' => now(),
        ]);
        $this->assertSame($persisted, $sms->owner());
        $this->loginAdminWithSimulation($owner);
        $ownerSession = $this->getJson('/api/v1/session')->assertOk()
            ->assertJsonPath('can_configure', false);
        $this->assertNotContains('/settings/otp', $this->navigationUrls($ownerSession->json('navigation')));
        $this->getJson('/api/v1/settings/otp')->assertForbidden();
        $this->putJson('/api/v1/settings/otp', [
            'password' => $owner['password'],
        ])->assertForbidden();
    }
}
