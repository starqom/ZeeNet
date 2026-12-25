<?php

namespace Tests\Feature;

use App\Modules\Accounts\Mobile;
use Illuminate\Support\Facades\Crypt;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Hash;
use Illuminate\Support\Str;
use Illuminate\Testing\TestResponse;

trait P3TestHelpers
{
    private string $p3Cookie;
    private string $p3Csrf = '';

    protected function setUpP3(): void
    {
        $this->p3Cookie = config('session.cookie');
        $this->withCredentials()->withServerVariables([
            'REMOTE_ADDR' => 'fd00:'.bin2hex(random_bytes(2)).'::1',
        ]);
        $this->startP3Session();
    }

    protected function syntheticMobile(): string
    {
        return '09'.random_int(100000000, 999999999);
    }

    protected function syntheticDigits(int $length): string
    {
        $out = (string) random_int(1, 9);
        while (strlen($out) < $length) {
            $out .= (string) random_int(0, 9);
        }

        return $out;
    }

    protected function syntheticPassword(): string
    {
        return 'Synth-'.bin2hex(random_bytes(8));
    }

    protected function startP3Session(): TestResponse
    {
        app('session')->forgetDrivers();
        $this->app->forgetInstance('session.store');
        $response = $this->getJson('/api/v1/csrf')->assertOk();
        $cookie = $response->getCookie($this->p3Cookie, false);
        $this->assertNotNull($cookie, 'csrf must issue session cookie');
        $this->withUnencryptedCookie($this->p3Cookie, $cookie->getValue());
        $this->p3Csrf = (string) $response->json('csrf');
        $this->withHeader('X-CSRF-TOKEN', $this->p3Csrf);

        return $response;
    }

    protected function newAnonymousP3Session(): void
    {
        $this->flushHeaders();
        app('session')->forgetDrivers();
        $this->app->forgetInstance('session.store');
        $this->withUnencryptedCookie($this->p3Cookie, Str::random(40));
        $response = $this->getJson('/api/v1/csrf')->assertOk();
        $cookie = $response->getCookie($this->p3Cookie, false);
        $this->assertNotNull($cookie);
        $this->withUnencryptedCookie($this->p3Cookie, $cookie->getValue());
        $this->p3Csrf = (string) $response->json('csrf');
        $this->withHeader('X-CSRF-TOKEN', $this->p3Csrf);
    }

    protected function freshSessionDriver(): void
    {
        app('session')->forgetDrivers();
        $this->app->forgetInstance('session.store');
    }

    protected function adoptSession(TestResponse $response): void
    {
        $cookie = $response->getCookie($this->p3Cookie, false);
        if ($cookie !== null) {
            $this->withUnencryptedCookie($this->p3Cookie, $cookie->getValue());
        }
        $csrf = $response->json('csrf');
        if (is_string($csrf) && $csrf !== '') {
            $this->p3Csrf = $csrf;
            $this->withHeader('X-CSRF-TOKEN', $csrf);
        }
    }

    protected function latestOtpCode(string $mobile, string $purpose = 'login'): string
    {
        $canonical = Mobile::normalize($mobile);
        $this->assertNotNull($canonical);
        $row = DB::table('panel_otp_deliveries')
            ->where('mobile_key', Mobile::key($canonical))
            ->where('purpose', $purpose)
            ->orderByDesc('id')
            ->first();
        $this->assertNotNull($row, 'no simulated OTP delivery found');
        $this->assertSame(Mobile::key($canonical), $row->mobile_key);

        return Crypt::decryptString($row->code_encrypted);
    }

    /**
     * @return array{account:string, principal:string, mobile:string, password:string}
     */
    protected function createCustomerRecord(
        string $identityStatus = 'incomplete',
        ?string $mobile = null,
        ?string $password = null,
    ): array {
        $account = (string) Str::uuid();
        $principal = (string) Str::uuid();
        $mobile ??= $this->syntheticMobile();
        $password ??= $this->syntheticPassword();
        $canonical = Mobile::normalize($mobile);
        $this->assertNotNull($canonical);
        DB::table('accounts')->insert(['id' => $account]);
        DB::table('panel_principals')->insert([
            'id' => $principal,
            'role' => 'customer',
            'account_id' => $account,
            'password_hash' => Hash::make($password),
            'mobile_key' => Mobile::key($canonical),
            'mobile_encrypted' => Crypt::encryptString($canonical),
            'mobile_verified_at' => now(),
        ]);
        DB::table('identity_profiles')->insert([
            'account_id' => $account,
            'status' => $identityStatus,
            'created_at' => now(),
            'updated_at' => now(),
        ]);

        return ['account' => $account, 'principal' => $principal, 'mobile' => $mobile, 'password' => $password];
    }

    /**
     * @return array{account:string, principal:string, mobile:string, password:string}
     */
    protected function createAdminRecord(?string $password = null): array
    {
        $principal = (string) Str::uuid();
        $mobile = $this->syntheticMobile();
        $password ??= $this->syntheticPassword();
        $canonical = Mobile::normalize($mobile);
        $this->assertNotNull($canonical);
        DB::table('panel_principals')->insert([
            'id' => $principal,
            'role' => 'admin',
            'account_id' => null,
            'password_hash' => Hash::make($password),
            'mobile_key' => Mobile::key($canonical),
            'mobile_encrypted' => Crypt::encryptString($canonical),
            'mobile_verified_at' => now(),
        ]);

        return ['account' => '', 'principal' => $principal, 'mobile' => $mobile, 'password' => $password];
    }

    protected function grantAdminPermission(string $principal, array $permissions): void
    {
        foreach ($permissions as $permission) {
            DB::table('admin_permissions')->updateOrInsert(
                ['principal_id' => $principal, 'permission' => $permission],
                ['granted_at' => now(), 'revoked_at' => null]
            );
        }
    }

    protected function loginP3(array $principal): TestResponse
    {
        $this->postJson('/api/v1/login', [
            'mobile' => $principal['mobile'],
            'password' => $principal['password'],
        ])->assertStatus(202);
        $code = $this->latestOtpCode($principal['mobile'], 'login');
        $response = $this->postJson('/api/v1/login/verify', ['code' => $code])->assertOk();
        $this->adoptSession($response);

        return $response;
    }

    protected function registerP3(string $mobile, string $password): TestResponse
    {
        $this->postJson('/api/v1/register', ['mobile' => $mobile, 'password' => $password])
            ->assertStatus(202)
            ->assertExactJson(['expires_in' => 120, 'resend_after' => 60]);
        $code = $this->latestOtpCode($mobile, 'register');
        $response = $this->postJson('/api/v1/register/verify', ['code' => $code])->assertOk();
        $this->adoptSession($response);

        return $response;
    }

    protected function logoutP3(): void
    {
        $this->postJson('/api/v1/logout', [])->assertNoContent();
    }

    protected function seedIdentityProfile(string $accountId, string $status = 'approved', ?string $nationalId = null): void
    {
        $nationalId ??= $this->syntheticDigits(10);
        $values = [
            'first_name' => 'سارا',
            'family_name' => 'آزمایشی',
            'national_id_encrypted' => Crypt::encryptString($nationalId),
            'national_id_hmac' => hash_hmac('sha256', 'national-id:'.$nationalId, (string) config('app.key')),
            'birth_certificate_number_encrypted' => Crypt::encryptString($this->syntheticDigits(6)),
            'address' => 'نشانی آزمایشی شماره یک',
            'birth_date' => '1995-05-10',
            'bank_card_encrypted' => Crypt::encryptString($this->syntheticDigits(16)),
            'bank_card_last4' => '4321',
            'status' => $status,
            'submitted_at' => in_array($status, ['submitted', 'approved', 'rejected'], true) ? now() : null,
            'reviewed_at' => in_array($status, ['approved', 'rejected'], true) ? now() : null,
            'updated_at' => now(),
        ];
        DB::table('identity_profiles')->where('account_id', $accountId)->update($values);
    }

    protected function seedContact(
        string $accountId,
        string $mobile,
        string $firstName = 'مخاطب',
        string $lastName = 'آزمایشی',
        bool $deleted = false,
    ): string {
        $canonical = Mobile::normalize($mobile);
        $this->assertNotNull($canonical);
        $id = (string) Str::uuid();
        DB::table('contacts')->insert([
            'id' => $id,
            'account_id' => $accountId,
            'mobile_key' => Mobile::key($canonical),
            'mobile_encrypted' => Crypt::encryptString($canonical),
            'first_name' => $firstName,
            'last_name' => $lastName,
            'deleted_at' => $deleted ? now() : null,
            'created_at' => now(),
            'updated_at' => now(),
        ]);

        return $id;
    }

    protected function p3Upload(string $path, array $data, ?string $csrf = null): TestResponse
    {
        $this->withHeader('X-CSRF-TOKEN', $csrf ?? $this->p3Csrf);

        return $this->post($path, $data, [
            'Accept' => 'application/json',
            'Content-Type' => 'multipart/form-data; boundary=----zeenet-test',
        ]);
    }

    protected function createXlsx(array $rows): string
    {
        $strings = [];
        $stringIndex = [];
        $sheetRows = '';
        foreach ($rows as $rowIndex => $row) {
            $r = $rowIndex + 1;
            $cells = '';
            foreach (array_values($row) as $colIndex => $cell) {
                $ref = $this->columnName($colIndex + 1).$r;
                if (is_array($cell) && isset($cell['formula'])) {
                    $cells .= '<c r="'.$ref.'"><f>'.htmlspecialchars((string) $cell['formula'], ENT_XML1).'</f><v>'.htmlspecialchars((string) ($cell['value'] ?? ''), ENT_XML1).'</v></c>';
                    continue;
                }
                $value = (string) $cell;
                if (! array_key_exists($value, $stringIndex)) {
                    $stringIndex[$value] = count($strings);
                    $strings[] = $value;
                }
                $cells .= '<c r="'.$ref.'" t="s"><v>'.$stringIndex[$value].'</v></c>';
            }
            $sheetRows .= '<row r="'.$r.'">'.$cells.'</row>';
        }
        $sst = '';
        foreach ($strings as $string) {
            $sst .= '<si><t xml:space="preserve">'.htmlspecialchars($string, ENT_XML1).'</t></si>';
        }
        $files = [
            '[Content_Types].xml' => '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/></Types>',
            '_rels/.rels' => '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>',
            'xl/workbook.xml' => '<?xml version="1.0" encoding="UTF-8"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Sheet1" sheetId="1" r:id="rId1"/></sheets></workbook>',
            'xl/_rels/workbook.xml.rels' => '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/><Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/sharedStrings" Target="sharedStrings.xml"/></Relationships>',
            'xl/sharedStrings.xml' => '<?xml version="1.0" encoding="UTF-8"?><sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" count="'.count($strings).'" uniqueCount="'.count($strings).'">'.$sst.'</sst>',
            'xl/worksheets/sheet1.xml' => '<?xml version="1.0" encoding="UTF-8"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>'.$sheetRows.'</sheetData></worksheet>',
        ];
        $zip = '';
        $central = '';
        foreach ($files as $name => $content) {
            $offset = strlen($zip);
            $crc = crc32($content);
            $size = strlen($content);
            $nameLen = strlen($name);
            $zip .= pack('VvvvvvVVVvv', 0x04034b50, 20, 0, 0, 0, 0, $crc, $size, $size, $nameLen, 0).$name.$content;
            $central .= pack('VvvvvvvVVVvvvvvVV', 0x02014b50, 20, 20, 0, 0, 0, 0, $crc, $size, $size, $nameLen, 0, 0, 0, 0, 0, $offset).$name;
        }
        $count = count($files);
        $eocd = pack('VvvvvVVv', 0x06054b50, 0, 0, $count, $count, strlen($central), strlen($zip), 0);

        return $zip.$central.$eocd;
    }

    private function columnName(int $index): string
    {
        $name = '';
        while ($index > 0) {
            $index--;
            $name = chr(65 + ($index % 26)).$name;
            $index = intdiv($index, 26);
        }

        return $name;
    }

    protected function setGiftConfigFile(): string
    {
        $path = tempnam(sys_get_temp_dir(), 'zngift');
        $this->assertNotFalse($path);
        file_put_contents($path, json_encode([
            'free_plan' => random_int(10000, 90000),
            'panel_purchase' => random_int(10000, 90000),
        ], JSON_THROW_ON_ERROR));
        config(['zeenet.files.ZN_GIFT_FILE' => $path]);
        $this->beforeApplicationDestroyed(function () use ($path): void {
            if (is_file($path)) {
                unlink($path);
            }
        });

        return $path;
    }
}
