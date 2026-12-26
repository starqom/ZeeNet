<?php

namespace Tests\Feature;

use Illuminate\Foundation\Testing\DatabaseTransactions;
use Illuminate\Http\UploadedFile;
use Illuminate\Support\Facades\DB;
use Tests\TestCase;

final class ContactsTest extends TestCase
{
    use DatabaseTransactions;
    use P3TestHelpers;

    protected function setUp(): void
    {
        parent::setUp();
        $this->setUpP3();
    }

    private function csvUpload(string $content, string $name = 'contacts.csv', string $mime = 'text/csv'): UploadedFile
    {
        return UploadedFile::fake()->createWithContent($name, $content);
    }

    private function createNotebook(string $name): string
    {
        return $this->postJson('/api/v1/notebooks', ['name' => $name])->assertStatus(201)->json('id');
    }

    private function persianDigits(string $ascii): string
    {
        return strtr($ascii, array_combine(
            str_split('0123456789'),
            array_map(fn (int $digit): string => mb_chr(0x06F0 + $digit), range(0, 9)),
        ));
    }

    public function test_notebook_shared_profile_custom_values_search_delete_restore_and_duplicate_attach(): void
    {
        $customer = $this->createCustomerRecord('incomplete');
        $this->loginP3($customer);
        $work = $this->createNotebook('کاری');
        $friends = $this->createNotebook('دوستان');
        $this->postJson('/api/v1/notebooks', ['name' => ''])->assertStatus(422);
        $this->postJson('/api/v1/notebooks', ['name' => str_repeat('x', 101)])->assertStatus(422);

        $fieldA = $this->postJson('/api/v1/notebooks/'.$work.'/fields', ['name' => 'شغل'])->assertStatus(201)->json('id');
        $this->postJson('/api/v1/notebooks/'.$work.'/fields', ['name' => 'شغل'])->assertStatus(409);
        $fieldB = $this->postJson('/api/v1/notebooks/'.$friends.'/fields', ['name' => 'شهر'])->assertStatus(201)->json('id');
        for ($i = 0; $i < 19; $i++) {
            $this->postJson('/api/v1/notebooks/'.$friends.'/fields', ['name' => 'فیلد '.$i])->assertStatus(201);
        }
        $this->postJson('/api/v1/notebooks/'.$friends.'/fields', ['name' => 'اضافه'])->assertStatus(422);

        $mobile = $this->syntheticMobile();
        $created = $this->postJson('/api/v1/contacts', [
            'notebook_id' => $work,
            'mobile' => $mobile,
            'first_name' => 'علی',
            'last_name' => 'رضایی',
            'custom_values' => [$fieldA => 'برنامه‌نویس'],
        ])->assertStatus(201)
            ->assertJsonPath('created', true)
            ->assertJsonPath('contact.mobile', \App\Modules\Accounts\Mobile::normalize($mobile));
        $contactId = $created->json('contact.id');
        $row = DB::table('contacts')->where('id', $contactId)->first();
        $this->assertNotSame($mobile, $row->mobile_encrypted);
        $this->assertSame(64, strlen($row->mobile_key));

        $duplicate = $this->postJson('/api/v1/contacts', [
            'notebook_id' => $work,
            'mobile' => '+98'.substr($mobile, 1),
            'first_name' => 'نام دیگر',
        ])->assertOk()->assertJsonPath('created', false)
            ->assertJsonPath('contact.id', $contactId)
            ->assertJsonPath('contact.first_name', 'علی');
        $this->assertSame(1, DB::table('contacts')->where('account_id', $customer['account'])->count());
        $this->assertSame(1, DB::table('notebook_memberships')->where('contact_id', $contactId)->count());

        $this->postJson('/api/v1/contacts', [
            'notebook_id' => $friends, 'mobile' => $this->persianDigits($mobile),
            'custom_values' => [$fieldB => 'تهران'],
        ])->assertOk()->assertJsonPath('created', false)
            ->assertJsonPath('contact.id', $contactId);
        $this->assertSame(2, DB::table('notebook_memberships')->where('contact_id', $contactId)->count());

        $this->patchJson('/api/v1/notebooks/'.$work.'/contacts/'.$contactId, [
            'custom_values' => [$fieldA => 'مدیر'],
        ])->assertOk()->assertJsonPath('custom_values.'.$fieldA, 'مدیر');
        $this->patchJson('/api/v1/notebooks/'.$work.'/contacts/'.$contactId, [
            'custom_values' => [$fieldB => 'تهران'],
        ])->assertStatus(422);
        $this->patchJson('/api/v1/notebooks/'.$friends.'/contacts/'.$contactId, [
            'custom_values' => [$fieldB => 'شیراز'],
        ])->assertOk();

        $detail = $this->getJson('/api/v1/contacts/'.$contactId)->assertOk()
            ->assertJsonPath('first_name', 'علی')
            ->assertJsonPath('mobile', \App\Modules\Accounts\Mobile::normalize($mobile));
        $byNotebook = collect($detail->json('notebooks'))->keyBy('id');
        $this->assertSame('مدیر', $byNotebook[$work]['custom_values'][$fieldA]);
        $this->assertSame('شیراز', $byNotebook[$friends]['custom_values'][$fieldB]);
        $this->assertArrayNotHasKey($fieldB, $byNotebook[$work]['custom_values']);

        $this->patchJson('/api/v1/contacts/'.$contactId, ['last_name' => 'احمدی'])->assertOk()
            ->assertJsonPath('last_name', 'احمدی');
        $inWork = $this->getJson('/api/v1/contacts?notebook_id='.$work)->assertOk();
        $this->assertSame($contactId, $inWork->json('contacts.0.id'));
        $this->assertSame('احمدی', $inWork->json('contacts.0.last_name'));

        $byLeadingZero = $this->getJson('/api/v1/contacts?q='.rawurlencode($mobile))->assertOk();
        $this->assertCount(1, $byLeadingZero->json('contacts'));
        $this->assertSame($contactId, $byLeadingZero->json('contacts.0.id'));
        $persian = $this->persianDigits($mobile);
        $byPersian = $this->getJson('/api/v1/contacts?q='.rawurlencode($persian))->assertOk();
        $this->assertCount(1, $byPersian->json('contacts'));
        $byName = $this->getJson('/api/v1/contacts?q='.rawurlencode('احمدی'))->assertOk();
        $this->assertCount(1, $byName->json('contacts'));
        $this->getJson('/api/v1/contacts?unknown=1')->assertStatus(422);
        $this->getJson('/api/v1/contacts?per_page=0')->assertStatus(422);

        $this->deleteJson('/api/v1/notebooks/'.$work.'/contacts/'.$contactId)->assertNoContent();
        $this->assertDatabaseHas('contacts', ['id' => $contactId]);
        $this->assertDatabaseMissing('notebook_memberships', ['notebook_id' => $work, 'contact_id' => $contactId]);
        $this->getJson('/api/v1/contacts/'.$contactId)->assertOk()
            ->assertJsonPath('notebooks.0.id', $friends);

        $this->deleteJson('/api/v1/notebooks/'.$work.'/fields/'.$fieldA)->assertNoContent();
        $this->deleteJson('/api/v1/notebooks/'.$friends.'/fields/'.$fieldB)->assertNoContent();
        $detail = $this->getJson('/api/v1/contacts/'.$contactId)->assertOk();
        $this->assertArrayNotHasKey($fieldB, collect($detail->json('notebooks'))->keyBy('id')[$friends]['custom_values']);

        $this->deleteJson('/api/v1/contacts/'.$contactId)->assertNoContent();
        $this->getJson('/api/v1/contacts/'.$contactId)->assertNotFound();
        $this->postJson('/api/v1/contacts', ['mobile' => $mobile])->assertStatus(409);
        $this->postJson('/api/v1/contacts/'.$contactId.'/restore', [])->assertOk()
            ->assertJsonPath('id', $contactId);
        $this->getJson('/api/v1/contacts/'.$contactId)->assertOk();

        $this->deleteJson('/api/v1/notebooks/'.$friends)->assertNoContent();
        $withDeleted = $this->getJson('/api/v1/notebooks?include_deleted=1')->assertOk();
        $deletedNotebook = collect($withDeleted->json('notebooks'))->firstWhere('id', $friends);
        $this->assertNotNull($deletedNotebook['deleted_at']);
        $defaultList = $this->getJson('/api/v1/notebooks')->assertOk();
        $this->assertNull(collect($defaultList->json('notebooks'))->firstWhere('id', $friends));
        $this->postJson('/api/v1/notebooks/'.$friends.'/restore', [])->assertOk();
        $this->assertNull(DB::table('notebooks')->where('id', $friends)->value('deleted_at'));
    }

    public function test_cross_account_direct_ids_are_not_found_and_support_read_is_masked_read_only(): void
    {
        $owner = $this->createCustomerRecord('incomplete');
        $this->loginP3($owner);
        $notebook = $this->createNotebook('مالک');
        $mobile = $this->syntheticMobile();
        $contactId = $this->postJson('/api/v1/contacts', [
            'notebook_id' => $notebook, 'mobile' => $mobile, 'first_name' => 'مخاطب', 'last_name' => 'مالک',
        ])->assertStatus(201)->json('contact.id');
        $field = $this->postJson('/api/v1/notebooks/'.$notebook.'/fields', ['name' => 'یادداشت'])->json('id');
        $this->patchJson('/api/v1/notebooks/'.$notebook.'/contacts/'.$contactId, [
            'custom_values' => [$field => 'محرمانه'],
        ])->assertOk();

        $intruder = $this->createCustomerRecord('incomplete');
        $this->newAnonymousP3Session();
        $this->loginP3($intruder);
        $this->patchJson('/api/v1/notebooks/'.$notebook, ['name' => 'سرقت'])->assertNotFound();
        $this->deleteJson('/api/v1/notebooks/'.$notebook)->assertNotFound();
        $this->postJson('/api/v1/notebooks/'.$notebook.'/fields', ['name' => 'x'])->assertNotFound();
        $this->deleteJson('/api/v1/notebooks/'.$notebook.'/fields/'.$field)->assertNotFound();
        $this->postJson('/api/v1/notebooks/'.$notebook.'/restore', [])->assertNotFound();
        $this->getJson('/api/v1/contacts?notebook_id='.$notebook)->assertNotFound();
        $this->getJson('/api/v1/contacts/'.$contactId)->assertNotFound();
        $this->patchJson('/api/v1/contacts/'.$contactId, ['first_name' => 'x'])->assertNotFound();
        $this->deleteJson('/api/v1/contacts/'.$contactId)->assertNotFound();
        $this->postJson('/api/v1/contacts/'.$contactId.'/restore', [])->assertNotFound();
        $this->deleteJson('/api/v1/notebooks/'.$notebook.'/contacts/'.$contactId)->assertNotFound();
        $this->patchJson('/api/v1/notebooks/'.$notebook.'/contacts/'.$contactId, [
            'custom_values' => [$field => 'x'],
        ])->assertNotFound();
        $this->postJson('/api/v1/contacts', ['notebook_id' => $notebook, 'mobile' => $this->syntheticMobile()])
            ->assertNotFound();

        $admin = $this->createAdminRecord();
        DB::table('panel_grants')->insert([
            ['principal_id' => $admin['principal'], 'account_id' => $owner['account'], 'ability' => 'support.open'],
            ['principal_id' => $admin['principal'], 'account_id' => $owner['account'], 'ability' => 'account.read'],
        ]);
        $this->newAnonymousP3Session();
        $this->loginP3($admin);
        $supportId = $this->postJson('/api/v1/accounts/'.$owner['account'].'/support', ['reason' => 'پشتیبانی'])
            ->assertOk()->json('support_id');

        $this->withHeader('X-Support-Id', $supportId)->getJson('/api/v1/contacts')->assertOk()
            ->assertJsonPath('contacts.0.id', $contactId)
            ->assertJsonPath('contacts.0.mobile_masked', '+98•••••••'.substr($mobile, -4))
            ->assertJsonMissingPath('contacts.0.mobile')
            ->assertJsonMissingPath('contacts.0.notebooks');
        $this->withoutHeader('X-Support-Id')->getJson('/api/v1/contacts')->assertForbidden();
        $detail = $this->withHeader('X-Support-Id', $supportId)->getJson('/api/v1/contacts/'.$contactId)->assertOk();
        $this->assertSame(['id', 'mobile_masked', 'display_name_masked'], array_keys($detail->json()));
        $this->assertStringNotContainsString($mobile, (string) $detail->getContent());
        $this->assertStringNotContainsString('محرمانه', (string) $detail->getContent());
        $notebooks = $this->withHeader('X-Support-Id', $supportId)->getJson('/api/v1/notebooks')->assertOk();
        $this->assertSame(['notebooks'], array_keys($notebooks->json()));
        $this->assertArrayNotHasKey('fields', $notebooks->json('notebooks.0'));
        $this->assertArrayNotHasKey('contacts', $notebooks->json('notebooks.0'));

        $this->withHeader('X-Support-Id', $supportId)->postJson('/api/v1/notebooks', ['name' => 'x'])->assertForbidden();
        $this->withHeader('X-Support-Id', $supportId)->patchJson('/api/v1/contacts/'.$contactId, ['first_name' => 'x'])
            ->assertForbidden();
        $this->withHeader('X-Support-Id', $supportId)->deleteJson('/api/v1/contacts/'.$contactId)->assertForbidden();
        $this->withHeader('X-Support-Id', $supportId)->patchJson('/api/v1/notebooks/'.$notebook.'/contacts/'.$contactId, [
            'custom_values' => [$field => 'x'],
        ])->assertForbidden();
        $this->withHeader('X-Support-Id', $supportId)->getJson('/api/v1/contacts/imports/sample')->assertForbidden();
        $this->assertDatabaseHas('panel_audit', [
            'actor_id' => $admin['principal'], 'target_id' => $owner['account'],
            'action' => 'support.read', 'allowed' => true,
        ]);

        $deletedMobile = $this->syntheticMobile();
        $deletedId = $this->seedContact($owner['account'], $deletedMobile);
        $this->withHeader('X-Support-Id', $supportId)->deleteJson('/api/v1/contacts/'.$deletedId)->assertForbidden();
        $this->newAnonymousP3Session();
        $this->loginP3($owner);
        $this->deleteJson('/api/v1/contacts/'.$deletedId)->assertNoContent();
        $adminNoPerm = $this->createAdminRecord();
        $this->newAnonymousP3Session();
        $this->loginP3($adminNoPerm);
        $this->postJson('/api/v1/admin/contacts/'.$deletedId.'/restore', [])->assertForbidden();
        $this->grantAdminPermission($adminNoPerm['principal'], ['contacts.restore']);
        $this->postJson('/api/v1/admin/contacts/'.$deletedId.'/restore', [])->assertOk()
            ->assertJsonPath('id', $deletedId);
        $this->assertNull(DB::table('contacts')->where('id', $deletedId)->value('deleted_at'));
        $this->assertDatabaseHas('panel_audit', [
            'actor_id' => $adminNoPerm['principal'], 'action' => 'contacts.restore', 'allowed' => true,
        ]);
        $this->postJson('/api/v1/admin/contacts/'.str_repeat('a', 36).'/restore', [])->assertNotFound();
    }

    public function test_csv_import_preview_report_error_csv_neutralization_commit_and_retry(): void
    {
        $customer = $this->createCustomerRecord('incomplete');
        $this->loginP3($customer);
        $notebook = $this->createNotebook('ورود');
        $existingMobile = $this->syntheticMobile();
        $existingId = $this->postJson('/api/v1/contacts', [
            'mobile' => $existingMobile, 'first_name' => 'قدیمی', 'last_name' => 'موجود',
        ])->assertStatus(201)->json('contact.id');
        $validMobile = $this->syntheticMobile();
        $formula = '=SUM(1,1)';
        $csv = "mobile,first_name,last_name\n"
            .$existingMobile.',اسم جدید,فامیل جدید'."\n"
            .$validMobile.',نام معتبر,فامیل معتبر'."\n"
            .$validMobile.',تکراری,تکراری'."\n"
            .'12345,"'.$formula.'",بد'."\n"
            .'+98'.substr($existingMobile, 1).",تکراری دوم,بد\n";

        $sample = $this->get('/api/v1/contacts/imports/sample')->assertOk();
        $this->assertStringStartsWith('text/csv', (string) $sample->headers->get('Content-Type'));
        $this->assertStringContainsString('09XXXXXXXXX', (string) $sample->getContent());

        $this->withoutHeader('X-CSRF-TOKEN');
        $this->p3Upload('/api/v1/contacts/imports', [
            'notebook_id' => $notebook,
            'file' => $this->csvUpload($csv),
        ], 'wrong')->assertStatus(419);
        $this->withHeader('X-CSRF-TOKEN', $this->p3Csrf);

        $preview = $this->p3Upload('/api/v1/contacts/imports', [
            'notebook_id' => $notebook,
            'file' => $this->csvUpload($csv),
        ])->assertStatus(201);
        $importId = $preview->json('id');
        $this->assertSame([
            'total' => 5, 'valid' => 1, 'invalid' => 1, 'duplicate' => 2, 'conflict' => 1,
        ], $preview->json('summary'));
        $this->assertSame(['mobile', 'first_name', 'last_name'], $preview->json('columns'));
        $this->assertSame(['mobile' => 'mobile', 'first_name' => 'first_name', 'last_name' => 'last_name'], $preview->json('mapping'));
        $statuses = array_column($preview->json('rows'), 'status', 'row_number');
        $this->assertSame(['2' => 'conflict', '3' => 'valid', '4' => 'duplicate', '5' => 'invalid', '6' => 'duplicate'], $statuses);
        $this->assertSame(1, DB::table('contacts')->where('account_id', $customer['account'])->count());

        $this->getJson('/api/v1/contacts/imports/'.$importId)->assertOk()
            ->assertJsonPath('status', 'previewed')
            ->assertJsonPath('summary.total', 5);
        $errors = $this->get('/api/v1/contacts/imports/'.$importId.'/errors.csv')->assertOk();
        $this->assertStringStartsWith('text/csv', (string) $errors->headers->get('Content-Type'));
        $stream = fopen('php://temp', 'r+');
        fwrite($stream, (string) $errors->getContent());
        rewind($stream);
        $rows = [];
        while (($line = fgetcsv($stream, null, ',', '"', '\\')) !== false) {
            $rows[] = $line;
        }
        fclose($stream);
        $this->assertSame('row_number', $rows[0][0]);
        $formulaRow = collect(array_slice($rows, 1))->first(fn (array $row) => $row[1] === 'invalid');
        $this->assertSame("'=SUM(1,1)", $formulaRow[4]);

        $commit = $this->postJson('/api/v1/contacts/imports/'.$importId.'/commit', [])->assertOk()
            ->assertJsonPath('status', 'committed')
            ->assertJsonPath('committed.created', 1)
            ->assertJsonPath('committed.attached', 1)
            ->assertJsonPath('committed.skipped', 2)
            ->assertJsonPath('committed.updated', 0)
            ->assertJsonPath('committed.rejected', 1);
        $this->postJson('/api/v1/contacts/imports/'.$importId.'/commit', [])->assertStatus(409);
        $this->assertSame(2, DB::table('contacts')->where('account_id', $customer['account'])->count());
        $this->assertSame('قدیمی', DB::table('contacts')->where('id', $existingId)->value('first_name'));
        $this->assertSame(1, DB::table('notebook_memberships')->where('notebook_id', $notebook)->where('contact_id', $existingId)->count());
        $created = DB::table('contacts')->where('account_id', $customer['account'])
            ->where('id', '!=', $existingId)->first();
        $this->assertSame('نام معتبر', $created->first_name);
        $this->assertSame(1, DB::table('notebook_memberships')->where('notebook_id', $notebook)->where('contact_id', $created->id)->count());
    }

    public function test_import_strategies_fill_empty_replace_confirmation_and_first_duplicate_wins(): void
    {
        $customer = $this->createCustomerRecord('incomplete');
        $this->loginP3($customer);
        $notebook = $this->createNotebook('استراتژی');
        $mobile = $this->syntheticMobile();
        $contactId = $this->postJson('/api/v1/contacts', [
            'mobile' => $mobile, 'last_name' => 'قدیمی',
        ])->assertStatus(201)->json('contact.id');
        $newMobile = $this->syntheticMobile();
        $csv = "mobile,first_name,last_name\n"
            .$mobile.",پر شده,جدید\n"
            .$newMobile.",اول,یک\n"
            .$newMobile.",دوم,دو\n";
        $preview = $this->p3Upload('/api/v1/contacts/imports', [
            'notebook_id' => $notebook,
            'file' => $this->csvUpload($csv),
        ])->assertStatus(201);
        $this->assertSame(['total' => 3, 'valid' => 1, 'invalid' => 0, 'duplicate' => 1, 'conflict' => 1], $preview->json('summary'));
        $importId = $preview->json('id');
        $this->postJson('/api/v1/contacts/imports/'.$importId.'/commit', ['strategy' => 'replace'])->assertStatus(422);
        $this->postJson('/api/v1/contacts/imports/'.$importId.'/commit', [
            'strategy' => 'replace', 'confirm_replace' => false,
        ])->assertStatus(422);
        $this->postJson('/api/v1/contacts/imports/'.$importId.'/commit', ['strategy' => 'bogus'])->assertStatus(422);

        $this->postJson('/api/v1/contacts/imports/'.$importId.'/commit', ['strategy' => 'fill_empty'])->assertOk()
            ->assertJsonPath('committed.created', 1)
            ->assertJsonPath('committed.updated', 1)
            ->assertJsonPath('committed.skipped', 1);
        $existing = $this->getJson('/api/v1/contacts/'.$contactId)->assertOk();
        $this->assertSame('پر شده', $existing->json('first_name'));
        $this->assertSame('قدیمی', $existing->json('last_name'));
        $first = DB::table('contacts')->where('account_id', $customer['account'])
            ->where('id', '!=', $contactId)->first();
        $this->assertSame('اول', $first->first_name);
        $this->assertSame('یک', $first->last_name);

        $preview2 = $this->p3Upload('/api/v1/contacts/imports', [
            'notebook_id' => $notebook,
            'file' => $this->csvUpload("mobile,first_name,last_name\n".$mobile.",جایگزین,جدید\n"),
        ])->assertStatus(201);
        $import2 = $preview2->json('id');
        $this->postJson('/api/v1/contacts/imports/'.$import2.'/commit', [
            'strategy' => 'replace', 'confirm_replace' => true,
        ])->assertOk()->assertJsonPath('committed.updated', 1);
        $replaced = $this->getJson('/api/v1/contacts/'.$contactId)->assertOk();
        $this->assertSame('جایگزین', $replaced->json('first_name'));
        $this->assertSame('جدید', $replaced->json('last_name'));
    }

    public function test_xlsx_formula_is_rejected_without_evaluation_and_xlsx_import_validates_content(): void
    {
        $customer = $this->createCustomerRecord('incomplete');
        $this->loginP3($customer);
        $notebook = $this->createNotebook('اکسل');
        $goodMobile = $this->syntheticMobile();
        $xlsx = $this->createXlsx([
            ['mobile', 'first_name', 'last_name'],
            [$goodMobile, 'نام', 'فامیل'],
            [$this->syntheticMobile(), ['formula' => '=HYPERLINK("http://invalid.example","x")', 'value' => '999'], 'فرمول'],
        ]);
        $preview = $this->p3Upload('/api/v1/contacts/imports', [
            'notebook_id' => $notebook,
            'file' => UploadedFile::fake()->createWithContent('contacts.xlsx', $xlsx),
        ])->assertStatus(201);
        $this->assertSame(['total' => 2, 'valid' => 1, 'invalid' => 1, 'duplicate' => 0, 'conflict' => 0], $preview->json('summary'));
        $this->assertSame('invalid', $preview->json('rows.1.status'));
        $this->assertStringContainsString('formula', strtolower((string) $preview->json('rows.1.message')));
        $this->postJson('/api/v1/contacts/imports/'.$preview->json('id').'/commit', [])->assertOk()
            ->assertJsonPath('committed.created', 1)
            ->assertJsonPath('committed.rejected', 1);
        $this->assertSame(1, DB::table('contacts')->where('account_id', $customer['account'])->count());
        $this->assertDatabaseMissing('contacts', ['first_name' => '999']);

        $this->p3Upload('/api/v1/contacts/imports', [
            'notebook_id' => $notebook,
            'file' => UploadedFile::fake()->createWithContent('fake.xlsx', 'not a zip archive'),
        ])->assertStatus(422);
        $this->p3Upload('/api/v1/contacts/imports', [
            'notebook_id' => $notebook,
            'file' => UploadedFile::fake()->createWithContent('macro.xlsm', $xlsx),
        ])->assertStatus(422);
        $this->p3Upload('/api/v1/contacts/imports', [
            'notebook_id' => $notebook,
            'file' => $this->csvUpload("mobile,first_name,last_name\n".$goodMobile.",x,y\n", 'data.txt', 'text/plain'),
        ])->assertStatus(201);
    }

    public function test_import_validation_limits_mapping_and_cross_account_denial(): void
    {
        $customer = $this->createCustomerRecord('incomplete');
        $this->loginP3($customer);
        $notebook = $this->createNotebook('اعتبارسنجی');
        $other = $this->createCustomerRecord('incomplete');

        $this->p3Upload('/api/v1/contacts/imports', [
            'notebook_id' => $notebook,
            'file' => UploadedFile::fake()->create('big.csv', 10241, 'text/csv'),
        ])->assertStatus(422);
        $this->p3Upload('/api/v1/contacts/imports', [
            'notebook_id' => $notebook,
            'file' => $this->csvUpload("mobile,first_name\n".$this->syntheticMobile().",a\0b\n"),
        ])->assertStatus(422);
        $this->p3Upload('/api/v1/contacts/imports', [
            'notebook_id' => $notebook,
            'file' => $this->csvUpload("first_name,last_name\nعلی,رضایی\n"),
        ])->assertStatus(422);
        $this->p3Upload('/api/v1/contacts/imports', [
            'notebook_id' => $notebook,
            'file' => $this->csvUpload("mobile,first_name\n".$this->syntheticMobile().",a\n", 'data.pdf', 'application/pdf'),
        ])->assertStatus(422);
        $this->p3Upload('/api/v1/contacts/imports', [
            'notebook_id' => $notebook,
            'file' => $this->csvUpload("mobile,first_name\n".$this->syntheticMobile().",a\n"),
            'mapping' => json_encode(['mobile' => 'missing'], JSON_THROW_ON_ERROR),
        ])->assertStatus(422);
        $this->p3Upload('/api/v1/contacts/imports', [
            'notebook_id' => $notebook,
            'file' => $this->csvUpload("phone,first_name\n".$this->syntheticMobile().",a\n"),
            'mapping' => json_encode(['mobile' => 'phone'], JSON_THROW_ON_ERROR),
        ])->assertStatus(201);

        $tooMany = "mobile,first_name\n".str_repeat('09'.str_repeat('1', 9).",a\n", 100001);
        $this->p3Upload('/api/v1/contacts/imports', [
            'notebook_id' => $notebook,
            'file' => $this->csvUpload($tooMany),
        ])->assertStatus(422);

        $otherNotebook = $this->createNotebookForOther($other, 'غریبه');
        $this->p3Upload('/api/v1/contacts/imports', [
            'notebook_id' => $otherNotebook,
            'file' => $this->csvUpload("mobile,first_name\n".$this->syntheticMobile().",a\n"),
        ])->assertNotFound();
        $this->getJson('/api/v1/contacts/imports/'.str_repeat('a', 36))->assertNotFound();
        $this->getJson('/api/v1/contacts/imports/'.str_repeat('a', 36).'/errors.csv')->assertNotFound();
        $this->postJson('/api/v1/contacts/imports/'.str_repeat('a', 36).'/commit', [])->assertNotFound();
        $this->get('/api/v1/contacts/imports/sample')->assertOk();
    }

    public function test_import_rejects_soft_deleted_contact_until_restored_for_all_strategies(): void
    {
        $customer = $this->createCustomerRecord('incomplete');
        $this->loginP3($customer);
        $notebook = $this->createNotebook('حذف‌شده');
        $mobile = $this->syntheticMobile();
        $contactId = $this->postJson('/api/v1/contacts', [
            'mobile' => $mobile, 'first_name' => 'اصلی', 'last_name' => 'قدیمی',
        ])->assertStatus(201)->json('contact.id');
        $this->deleteJson('/api/v1/contacts/'.$contactId)->assertNoContent();
        $this->assertNotNull(DB::table('contacts')->where('id', $contactId)->value('deleted_at'));

        foreach ([
            'keep_existing' => [],
            'fill_empty' => [],
            'replace' => ['confirm_replace' => true],
        ] as $strategy => $extra) {
            $preview = $this->p3Upload('/api/v1/contacts/imports', [
                'notebook_id' => $notebook,
                'file' => $this->csvUpload("mobile,first_name,last_name\n".$mobile.",تغییر,جدید\n"),
            ])->assertStatus(201);
            $preview->assertJsonPath('summary.valid', 0)
                ->assertJsonPath('summary.conflict', 1)
                ->assertJsonPath('rows.0.status', 'conflict')
                ->assertJsonPath('rows.0.message', 'deleted contact requires restore');
            $this->postJson('/api/v1/contacts/imports/'.$preview->json('id').'/commit', array_merge([
                'strategy' => $strategy,
            ], $extra))->assertOk()
                ->assertJsonPath('committed.created', 0)
                ->assertJsonPath('committed.attached', 0)
                ->assertJsonPath('committed.updated', 0)
                ->assertJsonPath('committed.rejected', 1);
            $row = DB::table('contacts')->where('id', $contactId)->first();
            $this->assertSame('اصلی', $row->first_name);
            $this->assertSame('قدیمی', $row->last_name);
            $this->assertNotNull($row->deleted_at);
            $this->assertSame(0, DB::table('notebook_memberships')
                ->where('notebook_id', $notebook)->where('contact_id', $contactId)->count());
            $this->getJson('/api/v1/contacts/'.$contactId)->assertNotFound();
        }

        $this->postJson('/api/v1/contacts/'.$contactId.'/restore', [])->assertOk();
        $preview = $this->p3Upload('/api/v1/contacts/imports', [
            'notebook_id' => $notebook,
            'file' => $this->csvUpload("mobile,first_name,last_name\n".$mobile.",تغییر,جدید\n"),
        ])->assertStatus(201);
        $this->postJson('/api/v1/contacts/imports/'.$preview->json('id').'/commit', [])->assertOk()
            ->assertJsonPath('committed.attached', 1)
            ->assertJsonPath('committed.rejected', 0);
        $this->assertSame(1, DB::table('notebook_memberships')
            ->where('notebook_id', $notebook)->where('contact_id', $contactId)->count());
    }

    private function createNotebookForOther(array $customer, string $name): string
    {
        $id = (string) \Illuminate\Support\Str::uuid();
        DB::table('notebooks')->insert([
            'id' => $id, 'account_id' => $customer['account'], 'name' => $name,
            'created_at' => now(), 'updated_at' => now(),
        ]);

        return $id;
    }
}
