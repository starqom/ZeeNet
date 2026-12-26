<?php

namespace Tests\Feature;

use App\Modules\Accounts\Mobile;
use Illuminate\Foundation\Testing\DatabaseTransactions;
use Illuminate\Support\Facades\DB;
use Tests\TestCase;

final class RecipientsTest extends TestCase
{
    use DatabaseTransactions;
    use P3TestHelpers;

    protected function setUp(): void
    {
        parent::setUp();
        $this->setUpP3();
    }

    private function persianDigits(string $ascii): string
    {
        return strtr($ascii, array_combine(
            str_split('0123456789'),
            array_map(fn (int $digit): string => mb_chr(0x06F0 + $digit), range(0, 9)),
        ));
    }

    public function test_snapshot_dedupes_across_sources_counts_duplicates_once_and_is_frozen(): void
    {
        $customer = $this->createCustomerRecord('approved');
        $this->loginP3($customer);
        $notebookA = $this->postJson('/api/v1/notebooks', ['name' => 'الف'])->assertStatus(201)->json('id');
        $notebookB = $this->postJson('/api/v1/notebooks', ['name' => 'ب'])->assertStatus(201)->json('id');
        $m1 = $this->syntheticMobile();
        $m2 = $this->syntheticMobile();
        $m3 = $this->syntheticMobile();
        $m4 = $this->syntheticMobile();

        $c1 = $this->postJson('/api/v1/contacts', [
            'notebook_id' => $notebookA, 'mobile' => $m1, 'first_name' => 'الف', 'last_name' => 'یک',
        ])->assertStatus(201)->json('contact.id');
        $c2 = $this->postJson('/api/v1/contacts', [
            'notebook_id' => $notebookA, 'mobile' => $m2, 'first_name' => 'ب', 'last_name' => 'دو',
        ])->assertStatus(201)->json('contact.id');
        $this->postJson('/api/v1/contacts', ['notebook_id' => $notebookB, 'mobile' => $m1])
            ->assertOk()->assertJsonPath('contact.id', $c1);
        $c3 = $this->postJson('/api/v1/contacts', [
            'mobile' => $m3, 'first_name' => 'ج', 'last_name' => 'سه',
        ])->assertStatus(201)->json('contact.id');

        $response = $this->postJson('/api/v1/recipients/snapshots', [
            'notebook_ids' => [$notebookA, $notebookB],
            'contact_ids' => [$c3],
            'manual' => ['+98'.substr($m1, 1), $m4, $this->persianDigits($m4)],
        ])->assertStatus(201)
            ->assertJsonPath('unique_count', 4)
            ->assertJsonPath('duplicate_count', 3)
            ->assertJsonPath('submitted_count', 7);
        $snapshotId = $response->json('id');
        $this->assertIsString($snapshotId);
        $items = $response->json('items');
        $this->assertCount(4, $items);
        $this->assertSame([
            Mobile::normalize($m1), Mobile::normalize($m2), Mobile::normalize($m3), Mobile::normalize($m4),
        ], array_column($items, 'mobile'));
        $this->assertSame(['notebook', 'notebook', 'contact', 'manual'], array_column($items, 'source'));
        $this->assertSame('الف', $items[0]['first_name']);
        $this->assertNull($items[3]['first_name']);
        $this->assertSame(4, DB::table('recipient_snapshot_items')->where('snapshot_id', $snapshotId)->count());
        $row = DB::table('recipient_snapshot_items')->where('snapshot_id', $snapshotId)->first();
        $this->assertNotSame(Mobile::normalize($m1), $row->mobile_encrypted);

        $this->patchJson('/api/v1/contacts/'.$c1, ['first_name' => 'تغییر یافته'])->assertOk();
        $this->deleteJson('/api/v1/contacts/'.$c2)->assertNoContent();
        $frozen = $this->getJson('/api/v1/recipients/snapshots/'.$snapshotId)->assertOk()
            ->assertJsonPath('unique_count', 4)
            ->assertJsonPath('items.0.first_name', 'الف')
            ->assertJsonPath('items.1.last_name', 'دو')
            ->assertJsonPath('items.1.mobile', Mobile::normalize($m2));
        $this->assertCount(4, $frozen->json('items'));

        $list = $this->getJson('/api/v1/recipients/snapshots')->assertOk();
        $this->assertCount(1, $list->json('snapshots'));
        $this->assertSame($snapshotId, $list->json('snapshots.0.id'));
        $this->assertSame(4, $list->json('snapshots.0.unique_count'));
        $this->assertSame(3, $list->json('snapshots.0.duplicate_count'));

        $second = $this->postJson('/api/v1/recipients/snapshots', [
            'notebook_ids' => [$notebookA],
        ])->assertStatus(201)
            ->assertJsonPath('unique_count', 1)
            ->assertJsonPath('duplicate_count', 0)
            ->assertJsonPath('items.0.first_name', 'تغییر یافته');
        $this->assertNotSame($snapshotId, $second->json('id'));
    }

    public function test_identity_gate_cross_account_validation_support_and_denials(): void
    {
        foreach (['incomplete', 'submitted', 'rejected'] as $status) {
            $customer = $this->createCustomerRecord($status);
            $this->newAnonymousP3Session();
            $this->loginP3($customer);
            $this->postJson('/api/v1/recipients/snapshots', ['manual' => [$this->syntheticMobile()]])
                ->assertForbidden();
        }

        $approved = $this->createCustomerRecord('approved');
        $this->newAnonymousP3Session();
        $this->loginP3($approved);
        $notebook = $this->postJson('/api/v1/notebooks', ['name' => 'من'])->assertStatus(201)->json('id');
        $contact = $this->postJson('/api/v1/contacts', [
            'notebook_id' => $notebook, 'mobile' => $this->syntheticMobile(),
        ])->assertStatus(201)->json('contact.id');

        $this->postJson('/api/v1/recipients/snapshots', [])->assertStatus(422);
        $this->postJson('/api/v1/recipients/snapshots', ['notebook_ids' => [], 'contact_ids' => [], 'manual' => []])
            ->assertStatus(422);
        $this->postJson('/api/v1/recipients/snapshots', ['manual' => ['12345']])->assertStatus(422);
        $this->postJson('/api/v1/recipients/snapshots', ['manual' => [str_repeat('x', 25)]])->assertStatus(422);
        $snapshot = $this->postJson('/api/v1/recipients/snapshots', ['contact_ids' => [$contact]])
            ->assertStatus(201)->json('id');

        $other = $this->createCustomerRecord('approved');
        $otherNotebook = (string) \Illuminate\Support\Str::uuid();
        DB::table('notebooks')->insert([
            'id' => $otherNotebook, 'account_id' => $other['account'], 'name' => 'دیگر',
            'created_at' => now(), 'updated_at' => now(),
        ]);
        $otherContact = $this->seedContact($other['account'], $this->syntheticMobile());

        $this->postJson('/api/v1/recipients/snapshots', ['notebook_ids' => [$otherNotebook]])->assertNotFound();
        $this->postJson('/api/v1/recipients/snapshots', ['contact_ids' => [$otherContact]])->assertNotFound();
        $this->postJson('/api/v1/recipients/snapshots', ['contact_ids' => [(string) \Illuminate\Support\Str::uuid()]])
            ->assertNotFound();

        $this->deleteJson('/api/v1/contacts/'.$contact)->assertNoContent();
        $this->postJson('/api/v1/recipients/snapshots', ['contact_ids' => [$contact]])->assertNotFound();
        $this->postJson('/api/v1/recipients/snapshots', ['manual' => [$this->syntheticMobile()]])
            ->assertStatus(201);

        $this->newAnonymousP3Session();
        $this->loginP3($other);
        $this->getJson('/api/v1/recipients/snapshots/'.$snapshot)->assertNotFound();
        $this->getJson('/api/v1/recipients/snapshots')->assertOk()->assertJsonPath('snapshots', []);

        $admin = $this->createAdminRecord();
        DB::table('panel_grants')->insert([
            ['principal_id' => $admin['principal'], 'account_id' => $approved['account'], 'ability' => 'support.open'],
            ['principal_id' => $admin['principal'], 'account_id' => $approved['account'], 'ability' => 'account.read'],
        ]);
        $this->newAnonymousP3Session();
        $this->loginP3($admin);
        $this->getJson('/api/v1/recipients/snapshots')->assertForbidden();
        $supportId = $this->postJson('/api/v1/accounts/'.$approved['account'].'/support', ['reason' => 'بررسی'])
            ->assertOk()->json('support_id');
        $this->withHeader('X-Support-Id', $supportId)->getJson('/api/v1/recipients/snapshots')->assertForbidden();
        $this->withHeader('X-Support-Id', $supportId)->getJson('/api/v1/recipients/snapshots/'.$snapshot)
            ->assertForbidden();
        $this->withHeader('X-Support-Id', $supportId)->postJson('/api/v1/recipients/snapshots', [
            'manual' => [$this->syntheticMobile()],
        ])->assertForbidden();

        $this->newAnonymousP3Session();
        $this->getJson('/api/v1/recipients/snapshots')->assertUnauthorized();
        $this->postJson('/api/v1/recipients/snapshots', ['manual' => [$this->syntheticMobile()]])->assertUnauthorized();
    }

    public function test_deleted_notebook_and_manual_dedupe_edge_cases(): void
    {
        $customer = $this->createCustomerRecord('approved');
        $this->loginP3($customer);
        $notebook = $this->postJson('/api/v1/notebooks', ['name' => 'حذفی'])->assertStatus(201)->json('id');
        $mobile = $this->syntheticMobile();
        $this->postJson('/api/v1/contacts', ['notebook_id' => $notebook, 'mobile' => $mobile])->assertStatus(201);
        $this->deleteJson('/api/v1/notebooks/'.$notebook)->assertNoContent();
        $this->postJson('/api/v1/recipients/snapshots', ['notebook_ids' => [$notebook]])->assertNotFound();

        $snapshot = $this->postJson('/api/v1/recipients/snapshots', ['manual' => [
            $mobile, $this->persianDigits($mobile), '+98'.substr($mobile, 1), '0098'.substr($mobile, 1),
        ]])->assertStatus(201)
            ->assertJsonPath('unique_count', 1)
            ->assertJsonPath('duplicate_count', 3)
            ->assertJsonPath('submitted_count', 4)
            ->assertJsonPath('items.0.mobile', Mobile::normalize($mobile));
        $this->assertCount(1, $snapshot->json('items'));
        $this->assertSame(1, DB::table('recipient_snapshot_items')
            ->where('snapshot_id', $snapshot->json('id'))->count());
    }
}
