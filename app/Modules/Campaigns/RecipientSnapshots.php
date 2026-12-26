<?php

namespace App\Modules\Campaigns;

use App\Modules\Accounts\Contracts\MobileNumber;
use App\Modules\Contacts\Contracts\RecipientSource;
use Carbon\CarbonImmutable;
use Illuminate\Support\Facades\Crypt;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Str;
use Illuminate\Validation\ValidationException;

/**
 * Creates immutable deduplicated recipient snapshots from contacts and manual
 * numbers. Contacts are read only through the Contacts RecipientSource port.
 */
final class RecipientSnapshots
{
    public function __construct(
        private RecipientSource $source,
        private MobileNumber $mobiles,
    ) {}

    private function fail(string $field, string $message): never
    {
        throw ValidationException::withMessages([$field => [$message]]);
    }

    /** @return array<int, string> */
    private function idList(mixed $value, string $field): array
    {
        if ($value === null) {
            return [];
        }
        if (! is_array($value) || ! array_is_list($value)) {
            $this->fail($field, 'must be an array');
        }
        $out = [];
        foreach ($value as $item) {
            if (! is_string($item) || trim($item) === '' || strlen($item) > 64) {
                $this->fail($field, 'invalid identifier');
            }
            $out[] = $item;
        }

        return $out;
    }

    /** @return array<int, string> */
    private function manualList(mixed $value): array
    {
        if ($value === null) {
            return [];
        }
        if (! is_array($value) || ! array_is_list($value)) {
            $this->fail('manual', 'must be an array');
        }
        $out = [];
        foreach ($value as $item) {
            if (! is_string($item) || mb_strlen($item) > 25) {
                $this->fail('manual', 'invalid mobile');
            }
            $canonical = $this->mobiles->normalize($item);
            if ($canonical === null) {
                $this->fail('manual', 'invalid mobile');
            }
            $out[] = $canonical;
        }

        return $out;
    }

    /**
     * @param  array<string, mixed>  $input
     * @return array<string, mixed>
     */
    public function create(string $accountId, array $input): array
    {
        $allowed = ['notebook_ids', 'contact_ids', 'manual'];
        foreach (array_keys($input) as $key) {
            if (! in_array($key, $allowed, true)) {
                $this->fail((string) $key, 'unknown field');
            }
        }
        $notebookIds = $this->idList($input['notebook_ids'] ?? null, 'notebook_ids');
        $contactIds = $this->idList($input['contact_ids'] ?? null, 'contact_ids');
        $manual = $this->manualList($input['manual'] ?? null);
        if ($notebookIds === [] && $contactIds === [] && $manual === []) {
            $this->fail('recipients', 'at least one recipient is required');
        }

        $entries = [];
        if ($notebookIds !== []) {
            foreach ($this->source->fromNotebooks($accountId, $notebookIds) as $row) {
                $entries[] = $row + ['source' => 'notebook'];
            }
        }
        if ($contactIds !== []) {
            foreach ($this->source->fromContacts($accountId, $contactIds) as $row) {
                $entries[] = $row + ['source' => 'contact'];
            }
        }
        foreach ($manual as $canonical) {
            $entries[] = [
                'mobile' => $canonical,
                'first_name' => null,
                'last_name' => null,
                'source' => 'manual',
            ];
        }
        if ($entries === []) {
            $this->fail('recipients', 'at least one recipient is required');
        }

        $submitted = count($entries);
        $seen = [];
        $unique = [];
        $duplicates = 0;
        foreach ($entries as $entry) {
            $canonical = $this->mobiles->normalize($entry['mobile']);
            if ($canonical === null) {
                $this->fail('recipients', 'invalid mobile');
            }
            $key = $this->mobiles->key($canonical);
            if (array_key_exists($key, $seen)) {
                $duplicates++;
                continue;
            }
            $seen[$key] = true;
            $unique[] = [
                'mobile_key' => $key,
                'mobile' => $canonical,
                'first_name' => isset($entry['first_name']) && $entry['first_name'] !== ''
                    ? (string) $entry['first_name'] : null,
                'last_name' => isset($entry['last_name']) && $entry['last_name'] !== ''
                    ? (string) $entry['last_name'] : null,
                'source' => (string) $entry['source'],
            ];
        }

        $id = (string) Str::uuid();
        $now = CarbonImmutable::now('UTC');
        $items = DB::transaction(function () use ($id, $accountId, $unique, $duplicates, $submitted, $now): array {
            DB::table('recipient_snapshots')->insert([
                'id' => $id,
                'account_id' => $accountId,
                'unique_count' => count($unique),
                'duplicate_count' => $duplicates,
                'submitted_count' => $submitted,
                'created_at' => $now,
            ]);
            $out = [];
            foreach ($unique as $item) {
                DB::table('recipient_snapshot_items')->insert([
                    'snapshot_id' => $id,
                    'mobile_key' => $item['mobile_key'],
                    'mobile_encrypted' => Crypt::encryptString($item['mobile']),
                    'first_name' => $item['first_name'],
                    'last_name' => $item['last_name'],
                    'source' => $item['source'],
                    'created_at' => $now,
                ]);
                $out[] = [
                    'mobile' => $item['mobile'],
                    'first_name' => $item['first_name'],
                    'last_name' => $item['last_name'],
                    'source' => $item['source'],
                ];
            }

            return $out;
        });

        return [
            'id' => $id,
            'unique_count' => count($unique),
            'duplicate_count' => $duplicates,
            'submitted_count' => $submitted,
            'created_at' => $now->toIso8601ZuluString(),
            'items' => $items,
        ];
    }

    /** @return array<int, array<string, mixed>> */
    public function list(string $accountId): array
    {
        return DB::table('recipient_snapshots')->where('account_id', $accountId)
            ->orderByDesc('created_at')->orderByDesc('id')->get()
            ->map(fn (object $row): array => [
                'id' => $row->id,
                'unique_count' => (int) $row->unique_count,
                'duplicate_count' => (int) $row->duplicate_count,
                'created_at' => CarbonImmutable::parse($row->created_at)->utc()->toIso8601ZuluString(),
            ])->all();
    }

    /** @return array<string, mixed> */
    public function detail(string $accountId, string $snapshotId): array
    {
        if (! Str::isUuid($snapshotId)) {
            abort(404);
        }
        $row = DB::table('recipient_snapshots')->where('id', $snapshotId)
            ->where('account_id', $accountId)->first();
        if (! $row) {
            abort(404);
        }
        $items = DB::table('recipient_snapshot_items')->where('snapshot_id', $row->id)
            ->orderBy('id')->get()
            ->map(fn (object $item): array => [
                'mobile' => Crypt::decryptString($item->mobile_encrypted),
                'first_name' => $item->first_name,
                'last_name' => $item->last_name,
                'source' => $item->source,
            ])->all();

        return [
            'id' => $row->id,
            'unique_count' => (int) $row->unique_count,
            'duplicate_count' => (int) $row->duplicate_count,
            'submitted_count' => (int) $row->submitted_count,
            'created_at' => CarbonImmutable::parse($row->created_at)->utc()->toIso8601ZuluString(),
            'items' => $items,
        ];
    }
}
