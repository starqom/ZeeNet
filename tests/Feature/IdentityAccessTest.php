<?php

namespace Tests\Feature;

use App\Modules\Finance\Contracts\GiftEntitlements;
use Illuminate\Foundation\Testing\DatabaseTransactions;
use Illuminate\Http\UploadedFile;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Storage;
use Tests\TestCase;

final class IdentityAccessTest extends TestCase
{
    use DatabaseTransactions;
    use P3TestHelpers;

    protected function setUp(): void
    {
        parent::setUp();
        $this->setUpP3();
    }

    private function png(string $name = 'doc.png'): UploadedFile
    {
        $bytes = base64_decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/p9sAAAAASUVORK5CYII=', true);

        return UploadedFile::fake()->createWithContent($name, $bytes);
    }

    private function pdf(string $name = 'doc.pdf'): UploadedFile
    {
        return UploadedFile::fake()->createWithContent($name, "%PDF-1.4\n1 0 obj\n<<>>\nendobj\n%%EOF\n");
    }

    private function fullIdentityPayload(): array
    {
        return [
            'first_name' => 'سارا',
            'family_name' => 'آزمایشی',
            'national_id' => $this->syntheticDigits(10),
            'birth_certificate_number' => $this->syntheticDigits(6),
            'address' => 'نشانی آزمایشی شماره یک',
            'birth_date' => '1995-05-10',
            'bank_card' => $this->syntheticDigits(16),
        ];
    }

    private function grantSupport(string $adminPrincipal, string $accountId): void
    {
        DB::table('panel_grants')->insert([
            ['principal_id' => $adminPrincipal, 'account_id' => $accountId, 'ability' => 'support.open'],
            ['principal_id' => $adminPrincipal, 'account_id' => $accountId, 'ability' => 'account.read'],
        ]);
    }

    public function test_owner_identity_profile_encrypts_sensitive_fields_masks_card_and_blocks_duplicate_national_id(): void
    {
        $first = $this->createCustomerRecord('incomplete');
        $this->loginP3($first);
        $payload = $this->fullIdentityPayload();
        $response = $this->putJson('/api/v1/identity', $payload)->assertOk()
            ->assertJsonPath('status', 'incomplete')
            ->assertJsonPath('first_name', 'سارا')
            ->assertJsonPath('national_id', $payload['national_id'])
            ->assertJsonPath('mobile_verified', true)
            ->assertJsonMissingPath('bank_card')
            ->assertJsonMissingPath('bank_card_encrypted')
            ->assertJsonMissingPath('national_id_encrypted');
        $this->assertSame('**** **** **** '.substr($payload['bank_card'], -4), $response->json('bank_card_masked'));
        $row = DB::table('identity_profiles')->where('account_id', $first['account'])->first();
        $this->assertNotSame($payload['national_id'], $row->national_id_encrypted);
        $this->assertNotSame($payload['bank_card'], $row->bank_card_encrypted);
        $this->assertSame(substr($payload['bank_card'], -4), $row->bank_card_last4);
        $this->assertSame(64, strlen($row->national_id_hmac));

        $this->putJson('/api/v1/identity', ['first_name' => 'Test', 'unexpected' => true])->assertStatus(422);
        $this->assertGreaterThan(0, DB::table('pg_locks')->where('locktype', 'advisory')
            ->whereRaw('pid = pg_backend_pid()')->count());
        $this->putJson('/api/v1/identity', ['national_id' => '123'])->assertStatus(422);
        $this->putJson('/api/v1/identity', ['bank_card' => 'not-a-card'])->assertStatus(422);
        $this->putJson('/api/v1/identity', ['birth_date' => '1995-02-30'])->assertStatus(422);
        $this->putJson('/api/v1/identity', ['birth_date' => '2026-01-01'])->assertStatus(422);

        DB::table('accounts')->where('id', $first['account'])->update(['disabled_at' => now()]);
        $second = $this->createCustomerRecord('incomplete');
        $this->newAnonymousP3Session();
        $this->loginP3($second);
        $this->putJson('/api/v1/identity', ['national_id' => $payload['national_id']])->assertStatus(409);

        $third = $this->createCustomerRecord('incomplete');
        $this->newAnonymousP3Session();
        $this->loginP3($third);
        $this->putJson('/api/v1/identity', ['first_name' => 'نام'])->assertOk();
        DB::table('identity_profiles')->where('account_id', $third['account'])->update(['status' => 'submitted']);
        $this->putJson('/api/v1/identity', ['first_name' => 'تغییر'])->assertStatus(409);
        DB::table('identity_profiles')->where('account_id', $third['account'])->update(['status' => 'approved']);
        $this->putJson('/api/v1/identity', ['first_name' => 'تغییر'])->assertStatus(409);
    }

    public function test_private_document_upload_submit_download_and_review_lifecycle(): void
    {
        $this->setGiftConfigFile();
        $customer = $this->createCustomerRecord('incomplete');
        $this->loginP3($customer);
        $payload = $this->fullIdentityPayload();

        $this->postJson('/api/v1/identity/submit', [])->assertStatus(409);
        $this->putJson('/api/v1/identity', $payload)->assertOk();
        $this->postJson('/api/v1/identity/submit', [])->assertStatus(409);

        $this->p3Upload('/api/v1/identity/documents', ['kind' => 'national_id_card'])->assertStatus(422);
        $this->p3Upload('/api/v1/identity/documents', [
            'kind' => 'passport', 'file' => $this->pdf(),
        ])->assertStatus(422);
        $this->p3Upload('/api/v1/identity/documents', [
            'kind' => 'national_id_card', 'file' => UploadedFile::fake()->create('fake.pdf', 10, 'application/pdf'),
        ])->assertStatus(422);
        $this->p3Upload('/api/v1/identity/documents', [
            'kind' => 'national_id_card', 'file' => UploadedFile::fake()->create('big.pdf', 6000, 'application/pdf'),
        ])->assertStatus(422);
        $this->withoutHeader('X-CSRF-TOKEN')->p3Upload('/api/v1/identity/documents', [
            'kind' => 'national_id_card', 'file' => $this->pdf(),
        ], 'wrong')->assertStatus(419);
        $this->withHeader('X-CSRF-TOKEN', $this->p3Csrf);

        $pdf = $this->p3Upload('/api/v1/identity/documents', [
            'kind' => 'national_id_card', 'file' => $this->pdf('کارت ملی.pdf'),
        ])->assertStatus(201)
            ->assertJsonPath('kind', 'national_id_card')
            ->assertJsonPath('mime', 'application/pdf')
            ->assertJsonMissingPath('path')
            ->assertJsonMissingPath('sha256');
        $docId = $pdf->json('id');
        $row = DB::table('identity_documents')->where('id', $docId)->first();
        $this->assertStringStartsWith('identity/'.$customer['account'].'/', $row->path);
        $this->assertStringNotContainsString('کارت', $row->path);
        $this->assertTrue(Storage::disk('local')->exists($row->path));
        $this->assertStringNotContainsString('%PDF', (string) $pdf->getContent());

        $this->p3Upload('/api/v1/identity/documents', [
            'kind' => 'birth_certificate', 'file' => $this->png('birth.png'),
        ])->assertStatus(201);
        $this->postJson('/api/v1/identity/submit', [])->assertOk()
            ->assertJsonPath('status', 'submitted');
        $this->assertNotNull(DB::table('identity_profiles')->where('account_id', $customer['account'])->value('submitted_at'));

        $this->putJson('/api/v1/identity', ['address' => 'تغییر بعد از ارسال'])->assertStatus(409);
        $this->p3Upload('/api/v1/identity/documents', [
            'kind' => 'birth_certificate', 'file' => $this->png('again.png'),
        ])->assertStatus(409);

        $download = $this->get('/api/v1/identity/documents/'.$docId)->assertOk();
        $this->assertSame('application/pdf', $download->headers->get('Content-Type'));
        $this->assertSame('nosniff', $download->headers->get('X-Content-Type-Options'));
        $this->assertStringContainsString('private', (string) $download->headers->get('Cache-Control'));
        $this->assertStringContainsString('no-store', (string) $download->headers->get('Cache-Control'));
        $this->assertStringContainsString('attachment', (string) $download->headers->get('Content-Disposition'));

        $other = $this->createCustomerRecord('incomplete');
        $otherDoc = (string) \Illuminate\Support\Str::uuid();
        DB::table('identity_documents')->insert([
            'id' => $otherDoc, 'account_id' => $other['account'], 'kind' => 'national_id_card',
            'original_name' => 'other.pdf', 'mime' => 'application/pdf', 'size' => 4,
            'path' => 'identity/'.$other['account'].'/x.pdf', 'sha256' => str_repeat('a', 64), 'uploaded_at' => now(),
        ]);
        $this->get('/api/v1/identity/documents/'.$otherDoc)->assertNotFound();

        $admin = $this->createAdminRecord();
        $this->grantAdminPermission($admin['principal'], ['identity.review']);
        $this->newAnonymousP3Session();
        $this->loginP3($admin);
        $this->getJson('/api/v1/admin/identity/reviews')->assertOk()
            ->assertJsonPath('total', 1)
            ->assertJsonPath('items.0.account_id', $customer['account'])
            ->assertJsonMissingPath('items.0.bank_card')
            ->assertJsonMissingPath('items.0.national_id_encrypted');
        $this->assertSame('**** **** **** '.substr($payload['bank_card'], -4), $this->getJson('/api/v1/admin/identity/reviews')->json('items.0.bank_card_masked'));
        $adminDoc = $this->get('/api/v1/admin/identity/documents/'.$docId)->assertOk();
        $this->assertSame('application/pdf', $adminDoc->headers->get('Content-Type'));
        $this->postJson('/api/v1/admin/identity/reviews/'.$customer['account'].'/decision', [
            'decision' => 'reject',
        ])->assertStatus(422);
        $this->postJson('/api/v1/admin/identity/reviews/'.$customer['account'].'/decision', [
            'decision' => 'reject', 'reason' => 'تصویر ناخوانا',
        ])->assertOk()->assertJsonPath('status', 'rejected');
        $this->postJson('/api/v1/admin/identity/reviews/'.$customer['account'].'/decision', [
            'decision' => 'approve',
        ])->assertStatus(409);
        $this->assertDatabaseHas('panel_audit', [
            'actor_id' => $admin['principal'], 'action' => 'identity.review', 'allowed' => true,
        ]);

        $this->newAnonymousP3Session();
        $this->loginP3($customer);
        $rejected = $this->getJson('/api/v1/identity')->assertOk()
            ->assertJsonPath('status', 'rejected')
            ->assertJsonPath('rejection_reason', 'تصویر ناخوانا');
        $this->assertCount(2, $rejected->json('documents'));
        $this->putJson('/api/v1/identity', ['address' => 'نشانی اصلاح شده'])->assertOk()
            ->assertJsonPath('status', 'rejected');
        $this->p3Upload('/api/v1/identity/documents', [
            'kind' => 'national_id_card', 'file' => $this->pdf('corrected.pdf'),
        ])->assertStatus(201);
        $this->postJson('/api/v1/identity/submit', [])->assertOk()->assertJsonPath('status', 'submitted');

        $this->newAnonymousP3Session();
        $this->loginP3($admin);
        $approved = $this->postJson('/api/v1/admin/identity/reviews/'.$customer['account'].'/decision', [
            'decision' => 'approve',
        ])->assertOk()
            ->assertJsonPath('status', 'approved')
            ->assertJsonPath('gift.credit_issued', true)
            ->assertJsonPath('gift.status', 'issued');
        $this->assertSame(1, DB::table('gift_entitlements')->where('account_id', $customer['account'])->count());
        $this->assertSame(1, DB::table('wallet_ledger')->where('account_id', $customer['account'])->count());

        $this->newAnonymousP3Session();
        $this->loginP3($customer);
        $this->getJson('/api/v1/session')->assertOk()
            ->assertJsonPath('identity_status', 'approved')
            ->assertJsonPath('mobile_verified', true)
            ->assertJsonPath('admin_permissions', []);
    }

    public function test_approval_decision_rolls_back_when_gift_issuance_fails_and_retry_issues_once(): void
    {
        $this->setGiftConfigFile();
        $customer = $this->createCustomerRecord('incomplete');
        $this->seedIdentityProfile($customer['account'], 'submitted');
        $admin = $this->createAdminRecord();
        $this->grantAdminPermission($admin['principal'], ['identity.review']);
        $this->loginP3($admin);
        $realGifts = $this->app->make(GiftEntitlements::class);
        $this->app->instance(GiftEntitlements::class, new class($realGifts) implements GiftEntitlements
        {
            private int $calls = 0;

            public function __construct(private GiftEntitlements $real) {}

            public function issueFreePlanGift(string $accountId): array
            {
                if ($this->calls++ === 0) {
                    throw new \RuntimeException('gift storage failure');
                }

                return $this->real->issueFreePlanGift($accountId);
            }

            public function confirmPanelPurchaseGift(string $accountId, string $panelId, string $purchaseRef): array
            {
                return $this->real->confirmPanelPurchaseGift($accountId, $panelId, $purchaseRef);
            }
        });
        $this->postJson('/api/v1/admin/identity/reviews/'.$customer['account'].'/decision', [
            'decision' => 'approve',
        ])->assertStatus(500);
        $this->assertSame('submitted', DB::table('identity_profiles')
            ->where('account_id', $customer['account'])->value('status'));
        $this->assertSame(0, DB::table('gift_entitlements')->where('account_id', $customer['account'])->count());
        $this->assertSame(0, DB::table('wallet_ledger')->where('account_id', $customer['account'])->count());

        $this->postJson('/api/v1/admin/identity/reviews/'.$customer['account'].'/decision', [
            'decision' => 'approve',
        ])->assertOk()
            ->assertJsonPath('status', 'approved')
            ->assertJsonPath('gift.status', 'issued')
            ->assertJsonPath('gift.credit_issued', true);
        $this->assertSame('approved', DB::table('identity_profiles')
            ->where('account_id', $customer['account'])->value('status'));
        $this->assertSame(1, DB::table('gift_entitlements')->where('account_id', $customer['account'])->count());
        $this->assertSame(1, DB::table('wallet_ledger')->where('account_id', $customer['account'])->count());
    }

    public function test_admin_permissions_live_revocation_legacy_routes_and_direct_id_denial(): void
    {
        $admin = $this->createAdminRecord();
        $this->grantAdminPermission($admin['principal'], ['identity.review', 'admin.manage']);
        $this->loginP3($admin);
        $this->getJson('/api/v1/session')->assertOk()
            ->assertJsonPath('role', 'admin')
            ->assertJsonPath('identity_status', null)
            ->assertJsonPath('admin_permissions', ['admin.manage', 'identity.review']);
        $this->getJson('/api/v1/admin/identity/reviews')->assertOk()
            ->assertJsonPath('total', 0);

        $admin2 = $this->createAdminRecord();
        $this->grantAdminPermission($admin2['principal'], ['admin.manage']);
        $this->newAnonymousP3Session();
        $this->loginP3($admin2);
        $before = $this->getJson('/api/v1/admin/permissions/'.$admin['principal'])->assertOk()
            ->assertJsonPath('principal_id', $admin['principal'])
            ->assertJsonPath('permissions', ['admin.manage', 'identity.review']);
        $this->assertSame([], array_diff(array_keys($before->json()), ['principal_id', 'permissions']));
        $this->putJson('/api/v1/admin/permissions/'.$admin['principal'], [
            'permissions' => ['line.manage', 'bogus.permission'],
        ])->assertStatus(422);
        $this->putJson('/api/v1/admin/permissions/'.$admin['principal'], [
            'permissions' => ['line.manage', 'line.manage'],
        ])->assertOk()->assertJsonPath('permissions', ['line.manage']);
        $this->getJson('/api/v1/admin/permissions/'.$admin['principal'])->assertOk()
            ->assertJsonPath('permissions', ['line.manage']);
        $this->assertDatabaseHas('admin_permissions', [
            'principal_id' => $admin['principal'], 'permission' => 'identity.review',
        ]);
        $this->assertNotNull(DB::table('admin_permissions')->where('principal_id', $admin['principal'])
            ->where('permission', 'identity.review')->value('revoked_at'));

        $customer = $this->createCustomerRecord('incomplete');
        $this->putJson('/api/v1/admin/permissions/'.$customer['principal'], ['permissions' => ['identity.review']])
            ->assertNotFound();
        $this->putJson('/api/v1/admin/permissions/'.$admin2['principal'], ['permissions' => []])
            ->assertOk()->assertJsonPath('permissions', []);
        $this->getJson('/api/v1/admin/permissions/'.$admin2['principal'])->assertForbidden();

        $this->newAnonymousP3Session();
        $this->loginP3($admin);
        $this->getJson('/api/v1/csrf')->assertOk();
        $this->getJson('/api/v1/admin/identity/reviews')->assertForbidden();
        $this->getJson('/api/v1/session')->assertOk()->assertJsonPath('admin_permissions', ['line.manage']);
        $this->assertDatabaseHas('panel_audit', [
            'actor_id' => $admin['principal'], 'action' => 'identity.reviews.read', 'allowed' => false,
        ]);

        foreach ([
            ['GET', '/api/v1/organizations'],
            ['POST', '/api/v1/organizations'],
            ['GET', '/api/v1/organizations/'.str_repeat('a', 36).'/subusers'],
            ['GET', '/api/v1/subusers'],
            ['GET', '/api/v1/collaborators'],
            ['POST', '/api/v1/accounts/'.$customer['account'].'/act-as'],
            ['POST', '/api/v1/admin/act-as'],
        ] as [$method, $uri]) {
            $response = $method === 'GET' ? $this->getJson($uri) : $this->postJson($uri, []);
            $response->assertNotFound();
        }
    }

    public function test_support_read_is_masked_read_only_bounded_and_audited_without_admin_elevation(): void
    {
        $customer = $this->createCustomerRecord('incomplete');
        $this->loginP3($customer);
        $payload = $this->fullIdentityPayload();
        $this->putJson('/api/v1/identity', $payload)->assertOk();

        $admin = $this->createAdminRecord();
        $this->grantAdminPermission($admin['principal'], ['identity.review', 'admin.manage']);
        $this->grantSupport($admin['principal'], $customer['account']);
        $this->newAnonymousP3Session();
        $this->loginP3($admin);

        $this->getJson('/api/v1/identity')->assertForbidden();
        $this->putJson('/api/v1/identity', ['address' => 'تلاش مدیر'])->assertForbidden();
        $this->p3Upload('/api/v1/identity/documents', [
            'kind' => 'birth_certificate', 'file' => $this->png(),
        ])->assertForbidden();

        $opened = $this->postJson('/api/v1/accounts/'.$customer['account'].'/support', ['reason' => 'بررسی وضعیت'])
            ->assertOk()->assertJsonPath('actor_id', $admin['principal'])->assertJsonPath('role', 'admin');
        $supportId = $opened->json('support_id');
        $this->assertIsString($supportId);

        $this->getJson('/api/v1/identity')->assertForbidden();
        $masked = $this->withHeader('X-Support-Id', $supportId)->getJson('/api/v1/identity')->assertOk();
        $this->assertSame([
            'status' => 'incomplete',
            'masked_name' => 'س***',
            'mobile_verified' => true,
            'support_read_only' => true,
        ], $masked->json());
        $this->assertStringNotContainsString($payload['national_id'], (string) $masked->getContent());
        $this->assertStringNotContainsString(substr($payload['bank_card'], -4), (string) $masked->getContent());

        $this->withHeader('X-Support-Id', $supportId)->putJson('/api/v1/identity', ['address' => 'تغییر'])->assertForbidden();
        $this->withHeader('X-Support-Id', $supportId)->p3Upload('/api/v1/identity/documents', [
            'kind' => 'national_id_card', 'file' => $this->pdf(),
        ])->assertForbidden();
        $this->withHeader('X-Support-Id', $supportId)->postJson('/api/v1/identity/submit', [])->assertForbidden();
        $this->withHeader('X-Support-Id', $supportId)->getJson('/api/v1/admin/identity/reviews')->assertForbidden();
        $this->withHeader('X-Support-Id', $supportId)->getJson('/api/v1/admin/permissions/'.$admin['principal'])
            ->assertForbidden();
        $this->assertDatabaseHas('panel_audit', [
            'actor_id' => $admin['principal'], 'target_id' => $customer['account'],
            'action' => 'support.read', 'allowed' => true,
        ]);

        DB::table('support_sessions')->where('id', $supportId)->update(['expires_at' => now()->subMinute()]);
        $this->withHeader('X-Support-Id', $supportId)->getJson('/api/v1/identity')->assertForbidden();
        $this->assertDatabaseHas('panel_audit', [
            'actor_id' => $admin['principal'], 'action' => 'support.expire', 'allowed' => false,
        ]);
        $this->withHeader('X-Support-Id', $supportId)->deleteJson('/api/v1/support', [])->assertNotFound();
    }

    public function test_unauthenticated_and_customer_denials_on_admin_and_identity_routes(): void
    {
        $this->newAnonymousP3Session();
        $this->getJson('/api/v1/identity')->assertUnauthorized();
        $this->getJson('/api/v1/admin/identity/reviews')->assertUnauthorized();
        $this->getJson('/api/v1/admin/permissions/'.str_repeat('a', 36))->assertUnauthorized();
        $this->putJson('/api/v1/identity', ['first_name' => 'x'])->assertUnauthorized();

        $customer = $this->createCustomerRecord('incomplete');
        $this->loginP3($customer);
        $this->getJson('/api/v1/admin/identity/reviews')->assertForbidden();
        $this->getJson('/api/v1/admin/permissions/'.$customer['principal'])->assertForbidden();
        $this->postJson('/api/v1/admin/identity/reviews/'.$customer['account'].'/decision', [
            'decision' => 'approve',
        ])->assertForbidden();
        $this->getJson('/api/v1/admin/contacts/'.str_repeat('a', 36).'/restore')->assertStatus(405);
        $this->postJson('/api/v1/admin/contacts/'.str_repeat('a', 36).'/restore', [])->assertForbidden();
    }
}
