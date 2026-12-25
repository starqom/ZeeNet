<?php

namespace App\Modules\Contacts;

use App\Modules\Accounts\Contracts\MobileNumber;
use App\Modules\Contacts\Contracts\RecipientSource;
use Illuminate\Support\Facades\Crypt;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Str;
use Illuminate\Validation\ValidationException;

final class ContactBook implements RecipientSource
{
    public function __construct(private MobileNumber $mobiles) {}

    private function fail(string $field, string $message): never
    {
        throw ValidationException::withMessages([$field => [$message]]);
    }

    private function nameValue(mixed $value, string $field, int $max = 100, bool $required = false): ?string
    {
        if ($value === null) {
            if ($required) {
                $this->fail($field, 'name required');
            }

            return null;
        }
        if (! is_string($value)) {
            $this->fail($field, 'invalid name');
        }
        $trimmed = trim($value);
        if ($required && $trimmed === '') {
            $this->fail($field, 'name required');
        }
        if (mb_strlen($trimmed) > $max) {
            $this->fail($field, 'name too long');
        }

        return $trimmed === '' ? null : $trimmed;
    }

    private function notebookName(mixed $value): string
    {
        if (! is_string($value)) {
            $this->fail('name', 'name required');
        }
        $trimmed = trim($value);
        if ($trimmed === '' || mb_strlen($trimmed) > 100) {
            $this->fail('name', 'invalid notebook name');
        }

        return $trimmed;
    }

    private function fieldName(mixed $value): string
    {
        if (! is_string($value)) {
            $this->fail('name', 'name required');
        }
        $trimmed = trim($value);
        if ($trimmed === '' || mb_strlen($trimmed) > 60) {
            $this->fail('name', 'invalid field name');
        }

        return $trimmed;
    }

    private function ownedNotebook(string $accountId, string $id, bool $includeDeleted = false): object
    {
        if (! Str::isUuid($id)) {
            abort(404);
        }
        $query = DB::table('notebooks')->where('id', $id)->where('account_id', $accountId);
        if (! $includeDeleted) {
            $query->whereNull('deleted_at');
        }
        $row = $query->first();
        if (! $row) {
            abort(404);
        }

        return $row;
    }

    private function ownedContact(string $accountId, string $id, bool $includeDeleted = false): object
    {
        if (! Str::isUuid($id)) {
            abort(404);
        }
        $query = DB::table('contacts')->where('id', $id)->where('account_id', $accountId);
        if (! $includeDeleted) {
            $query->whereNull('deleted_at');
        }
        $row = $query->first();
        if (! $row) {
            abort(404);
        }

        return $row;
    }

    /** @return array<int, array{id:string, name:string}> */
    private function fields(string $notebookId): array
    {
        return DB::table('notebook_fields')->where('notebook_id', $notebookId)
            ->orderBy('created_at')->orderBy('name')->get()
            ->map(fn (object $f): array => ['id' => $f->id, 'name' => $f->name])->all();
    }

    /** @return array<string, mixed> */
    public function notebookProjection(object $row, bool $support = false): array
    {
        $count = DB::table('notebook_memberships')->where('notebook_id', $row->id)->count();
        $base = [
            'id' => $row->id, 'name' => $row->name, 'contact_count' => $count,
        ];
        if (! $support) {
            $base['fields'] = $this->fields($row->id);
        }
        $base['created_at'] = $row->created_at;
        $base['updated_at'] = $row->updated_at;
        $base['deleted_at'] = $row->deleted_at;

        return $base;
    }

    /** @return array<int, array<string, mixed>> */
    public function listNotebooks(string $accountId, mixed $includeDeleted, bool $support = false): array
    {
        $raw = $includeDeleted === null ? null : (string) $includeDeleted;
        if ($raw !== null && ! in_array($raw, ['0', '1', ''], true)) {
            abort(422);
        }
        $query = DB::table('notebooks')->where('account_id', $accountId);
        if ($raw !== '1') {
            $query->whereNull('deleted_at');
        }
        $rows = $query->orderBy('created_at')->orderBy('id')->get();
        $out = [];
        foreach ($rows as $row) {
            $out[] = $this->notebookProjection($row, $support);
        }

        return $out;
    }

    /** @return array<string, mixed> */
    public function createNotebook(string $accountId, mixed $name): array
    {
        $name = $this->notebookName($name);
        $id = (string) Str::uuid();
        $now = now();
        DB::table('notebooks')->insert([
            'id' => $id, 'account_id' => $accountId, 'name' => $name,
            'created_at' => $now, 'updated_at' => $now,
        ]);

        return $this->notebookProjection($this->ownedNotebook($accountId, $id));
    }

    /** @return array<string, mixed> */
    public function renameNotebook(string $accountId, string $id, mixed $name): array
    {
        $row = $this->ownedNotebook($accountId, $id);
        $name = $this->notebookName($name);
        DB::table('notebooks')->where('id', $row->id)->update(['name' => $name, 'updated_at' => now()]);

        return $this->notebookProjection($this->ownedNotebook($accountId, $id));
    }

    public function deleteNotebook(string $accountId, string $id): void
    {
        $row = $this->ownedNotebook($accountId, $id);
        DB::table('notebooks')->where('id', $row->id)->whereNull('deleted_at')
            ->update(['deleted_at' => now(), 'updated_at' => now()]);
    }

    /** @return array<string, mixed> */
    public function restoreNotebook(string $accountId, string $id): array
    {
        $row = $this->ownedNotebook($accountId, $id, true);
        DB::table('notebooks')->where('id', $row->id)->update(['deleted_at' => null, 'updated_at' => now()]);

        return $this->notebookProjection($this->ownedNotebook($accountId, $id));
    }

    /** @return array{id:string, name:string} */
    public function addField(string $accountId, string $notebookId, mixed $name): array
    {
        $notebook = $this->ownedNotebook($accountId, $notebookId);
        $name = $this->fieldName($name);
        $id = (string) Str::uuid();

        return DB::transaction(function () use ($accountId, $notebook, $name, $id): array {
            DB::table('notebooks')->where('id', $notebook->id)->lockForUpdate()->first();
            if (DB::table('notebook_fields')->where('notebook_id', $notebook->id)->where('name', $name)->exists()) {
                abort(409);
            }
            abort_if(DB::table('notebook_fields')->where('notebook_id', $notebook->id)->count() >= 20, 422);
            DB::table('notebook_fields')->insert([
                'id' => $id, 'account_id' => $accountId, 'notebook_id' => $notebook->id,
                'name' => $name, 'created_at' => now(),
            ]);

            return ['id' => $id, 'name' => $name];
        });
    }

    public function deleteField(string $accountId, string $notebookId, string $fieldId): void
    {
        $notebook = $this->ownedNotebook($accountId, $notebookId);
        if (! Str::isUuid($fieldId)) {
            abort(404);
        }
        $field = DB::table('notebook_fields')->where('id', $fieldId)
            ->where('notebook_id', $notebook->id)->first();
        if (! $field) {
            abort(404);
        }
        DB::transaction(function () use ($notebook, $field): void {
            $memberships = DB::table('notebook_memberships')->where('notebook_id', $notebook->id)->get();
            foreach ($memberships as $membership) {
                $values = json_decode((string) $membership->custom_values, true);
                $values = is_array($values) ? $values : [];
                if (array_key_exists($field->id, $values)) {
                    unset($values[$field->id]);
                    DB::table('notebook_memberships')
                        ->where('notebook_id', $membership->notebook_id)
                        ->where('contact_id', $membership->contact_id)
                        ->update(['custom_values' => json_encode((object) $values)]);
                }
            }
            DB::table('notebook_fields')->where('id', $field->id)->delete();
        });
    }

    /** @return array<string, string|null> */
    private function validateCustomValues(array $raw, string $notebookId): array
    {
        $fieldIds = DB::table('notebook_fields')->where('notebook_id', $notebookId)->pluck('id')->all();
        $out = [];
        foreach ($raw as $fieldId => $value) {
            if (! is_string($fieldId) || ! in_array($fieldId, $fieldIds, true)) {
                $this->fail('custom_values', 'unknown field');
            }
            if ($value !== null && ! is_string($value)) {
                $this->fail('custom_values', 'invalid value');
            }
            if (is_string($value) && mb_strlen($value) > 500) {
                $this->fail('custom_values', 'value too long');
            }
            $out[$fieldId] = $value === null ? null : trim($value);
        }

        return $out;
    }

    private function decodeCustomValues(mixed $raw): array
    {
        if (is_string($raw)) {
            $decoded = json_decode($raw, true);
        } elseif (is_array($raw)) {
            $decoded = $raw;
        } else {
            $decoded = [];
        }

        return is_array($decoded) ? $decoded : [];
    }

    /** @return array<int, array<string, mixed>> */
    private function contactNotebooks(string $accountId, string $contactId): array
    {
        $rows = DB::table('notebook_memberships as m')
            ->join('notebooks as n', 'n.id', '=', 'm.notebook_id')
            ->where('m.account_id', $accountId)->where('m.contact_id', $contactId)
            ->whereNull('n.deleted_at')
            ->orderBy('n.created_at')->orderBy('n.id')
            ->select(['n.id', 'n.name', 'm.custom_values'])
            ->get();
        $out = [];
        foreach ($rows as $row) {
            $values = $this->decodeCustomValues($row->custom_values);
            $validFields = DB::table('notebook_fields')->where('notebook_id', $row->id)->pluck('id')->all();
            $filtered = array_intersect_key($values, array_flip($validFields));
            $out[] = ['id' => $row->id, 'name' => $row->name, 'custom_values' => (object) $filtered];
        }

        return $out;
    }

    /** @return array<string, mixed> */
    private function ownerContact(object $row, bool $withNotebooks): array
    {
        $out = [
            'id' => $row->id,
            'mobile' => Crypt::decryptString($row->mobile_encrypted),
            'first_name' => $row->first_name,
            'last_name' => $row->last_name,
            'created_at' => $row->created_at,
            'updated_at' => $row->updated_at,
        ];
        if ($withNotebooks) {
            $out['notebooks'] = $this->contactNotebooks($row->account_id, $row->id);
        }

        return $out;
    }

    /** @return array{id:string, mobile_masked:string, display_name_masked:string} */
    private function supportContact(object $row): array
    {
        $canonical = Crypt::decryptString($row->mobile_encrypted);
        $name = $row->first_name ?? $row->last_name;
        $masked = $name ? mb_substr($name, 0, 1).'***' : '***';

        return [
            'id' => $row->id,
            'mobile_masked' => '+98'.str_repeat('•', 7).substr($canonical, -4),
            'display_name_masked' => $masked,
        ];
    }

    /** @return array{contacts:array<int, array<string, mixed>>, pagination:array<string, int>} */
    public function listContacts(string $accountId, array $query, bool $support = false): array
    {
        $allowed = ['q', 'notebook_id', 'include_deleted', 'page', 'per_page'];
        $unknown = array_diff(array_keys($query), $allowed);
        if ($unknown !== []) {
            abort(422);
        }
        $stringValue = function (string $key) use ($query): ?string {
            if (! array_key_exists($key, $query)) {
                return null;
            }
            if (! is_string($query[$key]) && ! is_int($query[$key])) {
                abort(422);
            }
            $value = trim((string) $query[$key]);

            return $value === '' ? null : $value;
        };
        $q = $stringValue('q') ?? '';
        if (mb_strlen($q) > 100) {
            abort(422);
        }
        $includeDeleted = $stringValue('include_deleted');
        if ($includeDeleted !== null && ! in_array($includeDeleted, ['0', '1'], true)) {
            abort(422);
        }
        $notebookId = $stringValue('notebook_id');
        if ($notebookId !== null) {
            $this->ownedNotebook($accountId, $notebookId);
        }
        $positive = function (string $key, int $default, int $max) use ($stringValue): int {
            $value = $stringValue($key);
            if ($value === null) {
                return $default;
            }
            if (! preg_match('/\A[1-9]\d*\z/', $value) || strlen($value) > 9) {
                abort(422);
            }
            $number = (int) $value;
            if ($number > $max) {
                abort(422);
            }

            return $number;
        };
        $page = $positive('page', 1, 1000000);
        $perPage = $positive('per_page', 20, 100);

        $queryBuilder = DB::table('contacts')->where('account_id', $accountId);
        if ($includeDeleted !== '1') {
            $queryBuilder->whereNull('deleted_at');
        }
        if ($notebookId !== null) {
            $queryBuilder->whereExists(function ($q) use ($notebookId): void {
                $q->selectRaw('1')->from('notebook_memberships as m')
                    ->whereColumn('m.contact_id', 'contacts.id')
                    ->where('m.notebook_id', $notebookId);
            });
        }
        $rows = $queryBuilder->orderBy('created_at')->orderBy('seq')->get();

        $normalizedQ = $this->mobiles->normalize($q);
        if ($normalizedQ === null && $q !== '') {
            $digits = $this->mobiles->digits($q);
            $digitsOnly = preg_replace('/[^0-9]/', '', $digits);
            if (is_string($digitsOnly) && $digitsOnly !== '' && $digitsOnly === $digits) {
                $normalizedQ = $this->mobiles->normalize($digitsOnly);
            }
        }
        $mobileKey = $normalizedQ !== null ? $this->mobiles->key($normalizedQ) : null;
        $needle = mb_strtolower($q);
        $filtered = [];
        foreach ($rows as $row) {
            if ($q !== '') {
                $matched = $mobileKey !== null && hash_equals($row->mobile_key, $mobileKey);
                if (! $matched && $needle !== '') {
                    foreach ([$row->first_name, $row->last_name] as $name) {
                        if (is_string($name) && mb_strpos(mb_strtolower($name), $needle) !== false) {
                            $matched = true;
                            break;
                        }
                    }
                }
                if (! $matched) {
                    continue;
                }
            }
            $filtered[] = $row;
        }
        $total = count($filtered);
        $items = [];
        foreach (array_slice($filtered, ($page - 1) * $perPage, $perPage) as $row) {
            $items[] = $support ? $this->supportContact($row) : $this->ownerContact($row, false);
        }

        return [
            'contacts' => $items,
            'pagination' => [
                'page' => $page, 'per_page' => $perPage,
                'total' => $total, 'total_pages' => max(1, (int) ceil($total / $perPage)),
            ],
        ];
    }

    /** @return array{created:bool, contact:array<string, mixed>, notebook_id:?string} */
    public function createContact(string $accountId, array $input): array
    {
        $mobileInput = $input['mobile'] ?? null;
        if (! is_string($mobileInput)) {
            $this->fail('mobile', 'mobile required');
        }
        $canonical = $this->mobiles->normalize($mobileInput);
        if ($canonical === null) {
            $this->fail('mobile', 'invalid mobile');
        }
        $mobileKey = $this->mobiles->key($canonical);
        $firstName = array_key_exists('first_name', $input)
            ? $this->nameValue($input['first_name'], 'first_name') : null;
        $lastName = array_key_exists('last_name', $input)
            ? $this->nameValue($input['last_name'], 'last_name') : null;
        $notebookId = $input['notebook_id'] ?? null;
        if ($notebookId !== null && ! is_string($notebookId)) {
            $this->fail('notebook_id', 'invalid notebook');
        }
        if ($notebookId !== null) {
            $this->ownedNotebook($accountId, $notebookId);
        }
        $customRaw = $input['custom_values'] ?? null;
        if ($customRaw !== null) {
            if (! is_array($customRaw)) {
                $this->fail('custom_values', 'invalid custom values');
            }
            if ($notebookId === null && $customRaw !== []) {
                $this->fail('custom_values', 'notebook required for custom values');
            }
        }
        $custom = $notebookId !== null && is_array($customRaw)
            ? $this->validateCustomValues($customRaw, $notebookId) : [];

        return DB::transaction(function () use (
            $accountId, $canonical, $mobileKey, $firstName, $lastName, $notebookId, $custom, $customRaw
        ): array {
            // Serialize duplicate creation per account and mobile key.
            DB::statement('SELECT pg_advisory_xact_lock(hashtext(?))', ['contact:'.$accountId.':'.$mobileKey]);
            $existing = DB::table('contacts')->where('account_id', $accountId)
                ->where('mobile_key', $mobileKey)->lockForUpdate()->first();
            if ($existing) {
                if ($existing->deleted_at !== null) {
                    abort(409);
                }
                if ($notebookId !== null) {
                    $membership = DB::table('notebook_memberships')->where('notebook_id', $notebookId)
                        ->where('contact_id', $existing->id)->first();
                    if (! $membership) {
                        DB::table('notebook_memberships')->insert([
                            'notebook_id' => $notebookId, 'contact_id' => $existing->id,
                            'account_id' => $accountId,
                            'custom_values' => json_encode((object) $custom), 'created_at' => now(),
                        ]);
                    } elseif (is_array($customRaw)) {
                        $merged = array_merge($this->decodeCustomValues($membership->custom_values), $custom);
                        DB::table('notebook_memberships')->where('notebook_id', $notebookId)
                            ->where('contact_id', $existing->id)
                            ->update(['custom_values' => json_encode((object) $merged)]);
                    }
                }

                return ['created' => false, 'contact' => $this->ownerContact($existing, false), 'notebook_id' => $notebookId];
            }
            $id = (string) Str::uuid();
            $now = now();
            DB::table('contacts')->insert([
                'id' => $id, 'account_id' => $accountId, 'mobile_key' => $mobileKey,
                'mobile_encrypted' => Crypt::encryptString($canonical),
                'first_name' => $firstName, 'last_name' => $lastName,
                'created_at' => $now, 'updated_at' => $now,
            ]);
            if ($notebookId !== null) {
                DB::table('notebook_memberships')->insert([
                    'notebook_id' => $notebookId, 'contact_id' => $id, 'account_id' => $accountId,
                    'custom_values' => json_encode((object) $custom), 'created_at' => $now,
                ]);
            }
            $row = DB::table('contacts')->where('id', $id)->first();

            return ['created' => true, 'contact' => $this->ownerContact($row, false), 'notebook_id' => $notebookId];
        });
    }

    /** @return array<string, mixed> */
    public function getContact(string $accountId, string $id, bool $support = false): array
    {
        $row = $this->ownedContact($accountId, $id);

        return $support ? $this->supportContact($row) : $this->ownerContact($row, true);
    }

    /** @return array<string, mixed> */
    public function updateContact(string $accountId, string $id, array $input): array
    {
        $row = $this->ownedContact($accountId, $id);
        $updates = ['updated_at' => now()];
        foreach (['first_name', 'last_name'] as $field) {
            if (array_key_exists($field, $input)) {
                $updates[$field] = $this->nameValue($input[$field], $field);
            }
        }
        DB::table('contacts')->where('id', $row->id)->update($updates);

        return $this->ownerContact($this->ownedContact($accountId, $id), true);
    }

    public function deleteContact(string $accountId, string $id): void
    {
        $row = $this->ownedContact($accountId, $id);
        DB::table('contacts')->where('id', $row->id)->whereNull('deleted_at')
            ->update(['deleted_at' => now(), 'updated_at' => now()]);
    }

    /** @return array<string, mixed> */
    public function restoreContact(string $accountId, string $id): array
    {
        $row = $this->ownedContact($accountId, $id, true);
        DB::table('contacts')->where('id', $row->id)->update(['deleted_at' => null, 'updated_at' => now()]);

        return $this->ownerContact($this->ownedContact($accountId, $id), true);
    }

    /** @return array<string, mixed>|null */
    public function adminRestoreContact(string $id): ?array
    {
        if (! Str::isUuid($id)) {
            return null;
        }
        $row = DB::table('contacts')->where('id', $id)->first();
        if (! $row) {
            return null;
        }
        DB::table('contacts')->where('id', $id)->update(['deleted_at' => null, 'updated_at' => now()]);

        return $this->ownerContact(DB::table('contacts')->where('id', $id)->first(), true);
    }

    public function removeMembership(string $accountId, string $notebookId, string $contactId): void
    {
        $this->ownedNotebook($accountId, $notebookId);
        $this->ownedContact($accountId, $contactId);
        $membership = DB::table('notebook_memberships')->where('notebook_id', $notebookId)
            ->where('contact_id', $contactId)->first();
        if (! $membership) {
            abort(404);
        }
        DB::table('notebook_memberships')->where('notebook_id', $notebookId)
            ->where('contact_id', $contactId)->delete();
    }

    /** @return array{contact_id:string, notebook_id:string, custom_values:object} */
    public function updateMembership(string $accountId, string $notebookId, string $contactId, mixed $customValues): array
    {
        $this->ownedNotebook($accountId, $notebookId);
        $this->ownedContact($accountId, $contactId);
        $membership = DB::table('notebook_memberships')->where('notebook_id', $notebookId)
            ->where('contact_id', $contactId)->first();
        if (! $membership) {
            abort(404);
        }
        if (! is_array($customValues)) {
            $this->fail('custom_values', 'invalid custom values');
        }
        $validated = $this->validateCustomValues($customValues, $notebookId);
        $merged = array_merge($this->decodeCustomValues($membership->custom_values), $validated);
        DB::table('notebook_memberships')->where('notebook_id', $notebookId)
            ->where('contact_id', $contactId)
            ->update(['custom_values' => json_encode((object) $merged)]);

        return [
            'contact_id' => $contactId, 'notebook_id' => $notebookId,
            'custom_values' => (object) $merged,
        ];
    }

    public function fromNotebooks(string $accountId, array $notebookIds): array
    {
        if ($notebookIds === []) {
            return [];
        }
        foreach ($notebookIds as $id) {
            if (! is_string($id) || ! Str::isUuid($id)) {
                abort(404);
            }
        }
        $distinct = array_values(array_unique($notebookIds));
        $owned = DB::table('notebooks')->where('account_id', $accountId)
            ->whereNull('deleted_at')->whereIn('id', $distinct)->pluck('id')->all();
        if (count($owned) !== count($distinct)) {
            abort(404);
        }
        $rows = DB::table('notebook_memberships as m')
            ->join('contacts as c', 'c.id', '=', 'm.contact_id')
            ->where('m.account_id', $accountId)
            ->whereIn('m.notebook_id', $distinct)
            ->whereNull('c.deleted_at')
            ->orderBy('c.created_at')->orderBy('c.seq')
            ->select(['m.notebook_id', 'c.mobile_encrypted', 'c.first_name', 'c.last_name'])
            ->get();
        $grouped = [];
        foreach ($rows as $row) {
            $grouped[$row->notebook_id][] = $row;
        }
        $ordered = [];
        foreach ($distinct as $notebookId) {
            foreach ($grouped[$notebookId] ?? [] as $row) {
                $ordered[] = $row;
            }
        }

        return array_map(fn (object $row): array => [
            'mobile' => Crypt::decryptString($row->mobile_encrypted),
            'first_name' => $row->first_name,
            'last_name' => $row->last_name,
        ], $ordered);
    }

    public function fromContacts(string $accountId, array $contactIds): array
    {
        if ($contactIds === []) {
            return [];
        }
        foreach ($contactIds as $id) {
            if (! is_string($id) || ! Str::isUuid($id)) {
                abort(404);
            }
        }
        $distinct = array_values(array_unique($contactIds));
        $owned = DB::table('contacts')->where('account_id', $accountId)
            ->whereNull('deleted_at')->whereIn('id', $distinct)->pluck('id')->all();
        if (count($owned) !== count($distinct)) {
            abort(404);
        }
        $rows = DB::table('contacts')->where('account_id', $accountId)
            ->whereNull('deleted_at')->whereIn('id', $distinct)
            ->orderBy('created_at')->orderBy('seq')->get();

        return $rows->map(fn (object $row): array => [
            'mobile' => Crypt::decryptString($row->mobile_encrypted),
            'first_name' => $row->first_name,
            'last_name' => $row->last_name,
        ])->all();
    }
}
