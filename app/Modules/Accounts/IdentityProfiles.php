<?php

namespace App\Modules\Accounts;

use Illuminate\Http\UploadedFile;
use Illuminate\Support\Facades\Crypt;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Storage;
use Illuminate\Support\Str;
use Illuminate\Validation\ValidationException;

final class IdentityProfiles
{
    private const REQUIRED_FIELDS = [
        'first_name', 'family_name', 'national_id_encrypted',
        'birth_certificate_number_encrypted', 'address', 'birth_date', 'bank_card_encrypted',
    ];

    private const DOCUMENT_KINDS = ['national_id_card', 'birth_certificate'];

    private function ensureProfile(string $accountId): object
    {
        $row = DB::table('identity_profiles')->where('account_id', $accountId)->first();
        if ($row) {
            return $row;
        }
        DB::table('identity_profiles')->insert([
            'account_id' => $accountId, 'status' => 'incomplete',
            'created_at' => now(), 'updated_at' => now(),
        ]);

        return DB::table('identity_profiles')->where('account_id', $accountId)->first();
    }

    private function maskedCard(?string $last4): ?string
    {
        return $last4 ? '**** **** **** '.$last4 : null;
    }

    private function mobileVerified(string $accountId): bool
    {
        return DB::table('panel_principals')->where('account_id', $accountId)
            ->whereNotNull('mobile_verified_at')->exists();
    }

    /** @return array<int, array<string, mixed>> */
    public function documents(string $accountId): array
    {
        return DB::table('identity_documents')->where('account_id', $accountId)
            ->orderBy('uploaded_at')->orderBy('id')->get()
            ->map(fn (object $doc): array => [
                'id' => $doc->id, 'kind' => $doc->kind,
                'original_name' => $doc->original_name, 'mime' => $doc->mime,
                'size' => (int) $doc->size, 'uploaded_at' => $doc->uploaded_at,
            ])->all();
    }

    /** @return array<string, mixed> */
    public function projection(string $accountId): array
    {
        $row = $this->ensureProfile($accountId);

        return [
            'status' => $row->status,
            'first_name' => $row->first_name,
            'family_name' => $row->family_name,
            'national_id' => $row->national_id_encrypted ? Crypt::decryptString($row->national_id_encrypted) : null,
            'birth_certificate_number' => $row->birth_certificate_number_encrypted
                ? Crypt::decryptString($row->birth_certificate_number_encrypted) : null,
            'address' => $row->address,
            'birth_date' => $row->birth_date,
            'bank_card_masked' => $this->maskedCard($row->bank_card_last4),
            'mobile_verified' => $this->mobileVerified($accountId),
            'rejection_reason' => $row->rejection_reason,
            'submitted_at' => $row->submitted_at,
            'reviewed_at' => $row->reviewed_at,
            'documents' => $this->documents($accountId),
        ];
    }

    /** @return array<string, mixed> */
    public function supportProjection(string $accountId): array
    {
        $row = $this->ensureProfile($accountId);
        $name = $row->first_name ?? $row->family_name;
        $masked = $name ? mb_substr($name, 0, 1).'***' : '***';

        return [
            'status' => $row->status,
            'masked_name' => $masked,
            'mobile_verified' => $this->mobileVerified($accountId),
            'support_read_only' => true,
        ];
    }

    private function digits(mixed $value): ?string
    {
        if (! is_string($value) && ! is_int($value)) {
            return null;
        }

        return Mobile::digits(trim((string) $value));
    }

    /** @return array<string, mixed> */
    private function validatedProfileInput(array $input): array
    {
        $out = [];
        $fail = static function (string $message): never {
            throw ValidationException::withMessages(['identity' => [$message]]);
        };
        if (array_diff(array_keys($input), [
            'first_name', 'family_name', 'national_id', 'birth_certificate_number', 'bank_card', 'birth_date', 'address',
        ])) {
            $fail('unknown identity field');
        }
        if (array_key_exists('first_name', $input)) {
            $value = is_string($input['first_name']) ? trim($input['first_name']) : null;
            if ($value === null || $value === '' || mb_strlen($value) > 100) {
                $fail('invalid first name');
            }
            $out['first_name'] = $value;
        }
        if (array_key_exists('family_name', $input)) {
            $value = is_string($input['family_name']) ? trim($input['family_name']) : null;
            if ($value === null || $value === '' || mb_strlen($value) > 100) {
                $fail('invalid family name');
            }
            $out['family_name'] = $value;
        }
        if (array_key_exists('address', $input)) {
            $value = is_string($input['address']) ? trim($input['address']) : null;
            if ($value === null || $value === '' || mb_strlen($value) > 500) {
                $fail('invalid address');
            }
            $out['address'] = $value;
        }
        if (array_key_exists('national_id', $input)) {
            $digits = $this->digits($input['national_id']);
            if ($digits === null || ! preg_match('/\A[0-9]{10}\z/', $digits)) {
                $fail('invalid national id');
            }
            $out['national_id'] = $digits;
        }
        if (array_key_exists('birth_certificate_number', $input)) {
            $digits = $this->digits($input['birth_certificate_number']);
            if ($digits === null || ! preg_match('/\A[0-9]{6,10}\z/', $digits)) {
                $fail('invalid birth certificate number');
            }
            $out['birth_certificate_number'] = $digits;
        }
        if (array_key_exists('bank_card', $input)) {
            $digits = $this->digits($input['bank_card']);
            $digits = $digits === null ? null : str_replace([' ', '-'], '', $digits);
            if ($digits === null || ! preg_match('/\A[0-9]{16}\z/', $digits)) {
                $fail('invalid bank card');
            }
            $out['bank_card'] = $digits;
        }
        if (array_key_exists('birth_date', $input)) {
            $value = is_string($input['birth_date']) ? trim($input['birth_date']) : null;
            if ($value === null || ! preg_match('/\A(\d{4})-(\d{2})-(\d{2})\z/', $value, $m)
                || ! checkdate((int) $m[2], (int) $m[3], (int) $m[1])) {
                $fail('invalid birth date');
            }
            $latest = now()->subYears(18)->toDateString();
            if ($value > $latest || $value < '1900-01-01') {
                $fail('birth date out of range');
            }
            $out['birth_date'] = $value;
        }

        return $out;
    }

    /** @return array<string, mixed> */
    public function update(string $accountId, array $input): array
    {
        $validated = $this->validatedProfileInput($input);

        DB::transaction(function () use ($accountId, $validated): void {
            $this->ensureProfile($accountId);
            $row = DB::table('identity_profiles')->where('account_id', $accountId)->lockForUpdate()->first();
            abort_if(in_array($row->status, ['submitted', 'approved'], true), 409);
            $updates = ['updated_at' => now()];
            foreach (['first_name', 'family_name', 'address', 'birth_date'] as $plain) {
                if (array_key_exists($plain, $validated)) {
                    $updates[$plain] = $validated[$plain];
                }
            }
            if (array_key_exists('national_id', $validated)) {
                $hmac = hash_hmac('sha256', 'national-id:'.$validated['national_id'], (string) config('app.key'));
                DB::select('SELECT pg_advisory_xact_lock(hashtextextended(?, 0))', ['national:'.$hmac]);
                $duplicate = DB::table('identity_profiles')
                    ->where('national_id_hmac', $hmac)
                    ->where('account_id', '!=', $accountId)
                    ->exists();
                abort_if($duplicate, 409);
                $updates['national_id_encrypted'] = Crypt::encryptString($validated['national_id']);
                $updates['national_id_hmac'] = $hmac;
            }
            if (array_key_exists('birth_certificate_number', $validated)) {
                $updates['birth_certificate_number_encrypted'] = Crypt::encryptString($validated['birth_certificate_number']);
            }
            if (array_key_exists('bank_card', $validated)) {
                $updates['bank_card_encrypted'] = Crypt::encryptString($validated['bank_card']);
                $updates['bank_card_last4'] = substr($validated['bank_card'], -4);
            }
            DB::table('identity_profiles')->where('account_id', $accountId)->update($updates);
        });

        return $this->projection($accountId);
    }

    /** @return array<string, mixed> */
    public function addDocument(string $accountId, mixed $kind, mixed $file): array
    {
        if (! is_string($kind) || ! in_array($kind, self::DOCUMENT_KINDS, true)) {
            throw ValidationException::withMessages(['kind' => ['invalid document kind']]);
        }
        if (! $file instanceof UploadedFile || ! $file->isValid()) {
            throw ValidationException::withMessages(['file' => ['invalid file']]);
        }
        $size = (int) $file->getSize();
        if ($size <= 0 || $size > 5 * 1024 * 1024) {
            throw ValidationException::withMessages(['file' => ['invalid file size']]);
        }
        $bytes = (string) file_get_contents($file->getRealPath());
        if (strlen($bytes) !== $size) {
            $size = strlen($bytes);
        }
        if (str_starts_with($bytes, '%PDF-')) {
            $mime = 'application/pdf';
            $ext = 'pdf';
        } elseif (str_starts_with($bytes, "\x89PNG\r\n\x1a\n")) {
            $mime = 'image/png';
            $ext = 'png';
        } elseif (str_starts_with($bytes, "\xFF\xD8\xFF")) {
            $mime = 'image/jpeg';
            $ext = 'jpg';
        } else {
            throw ValidationException::withMessages(['file' => ['unsupported file content']]);
        }
        $original = preg_replace('/[\x00-\x1F\x7F]/u', '', basename(str_replace('\\', '/', $file->getClientOriginalName()))) ?? '';
        $original = mb_substr($original !== '' ? $original : 'document.'.$ext, 0, 255);
        $id = (string) Str::uuid();
        $path = 'identity/'.$accountId.'/'.Str::uuid().'.'.$ext;

        $oldPath = DB::transaction(function () use ($accountId, $kind, $original, $mime, $size, $bytes, $id, $path): ?string {
            $this->ensureProfile($accountId);
            $row = DB::table('identity_profiles')->where('account_id', $accountId)->lockForUpdate()->first();
            abort_if(in_array($row->status, ['submitted', 'approved'], true), 409);
            $old = DB::table('identity_documents')->where('account_id', $accountId)
                ->where('kind', $kind)->orderBy('id')->get();
            Storage::disk('local')->put($path, $bytes);
            DB::table('identity_documents')->insert([
                'id' => $id, 'account_id' => $accountId, 'kind' => $kind,
                'original_name' => $original, 'mime' => $mime, 'size' => $size,
                'path' => $path, 'sha256' => hash('sha256', $bytes), 'uploaded_at' => now(),
            ]);
            DB::table('identity_documents')->whereIn('id', $old->pluck('id')->all())->delete();

            return $old->first()->path ?? null;
        });
        if (is_string($oldPath) && $oldPath !== $path) {
            Storage::disk('local')->delete($oldPath);
        }

        return [
            'id' => $id, 'kind' => $kind, 'original_name' => $original,
            'mime' => $mime, 'size' => $size,
            'uploaded_at' => DB::table('identity_documents')->where('id', $id)->value('uploaded_at'),
        ];
    }

    public function document(string $documentId, ?string $accountId = null): ?object
    {
        if (! Str::isUuid($documentId)) {
            return null;
        }
        $query = DB::table('identity_documents')->where('id', $documentId);
        if ($accountId !== null) {
            $query->where('account_id', $accountId);
        }
        $row = $query->first();
        if (! $row || ! Storage::disk('local')->exists($row->path)) {
            return null;
        }

        return $row;
    }

    /** @return array<string, mixed> */
    public function submit(string $accountId): array
    {
        DB::transaction(function () use ($accountId): void {
            $this->ensureProfile($accountId);
            $row = DB::table('identity_profiles')->where('account_id', $accountId)->lockForUpdate()->first();
            abort_if(in_array($row->status, ['submitted', 'approved'], true), 409);
            foreach (self::REQUIRED_FIELDS as $field) {
                abort_if($row->$field === null || $row->$field === '', 409);
            }
            abort_unless($this->mobileVerified($accountId), 409);
            $kinds = DB::table('identity_documents')->where('account_id', $accountId)
                ->distinct()->pluck('kind')->all();
            foreach (self::DOCUMENT_KINDS as $kind) {
                abort_unless(in_array($kind, $kinds, true), 409);
            }
            DB::table('identity_profiles')->where('account_id', $accountId)->update([
                'status' => 'submitted', 'submitted_at' => now(), 'reviewed_at' => null,
                'reviewed_by' => null, 'rejection_reason' => null, 'updated_at' => now(),
            ]);
        });

        return $this->projection($accountId);
    }

    /** @return array<int, array<string, mixed>> */
    public function reviewQueue(string $status): array
    {
        $rows = DB::table('identity_profiles')->where('status', $status)
            ->orderBy('submitted_at')->orderBy('account_id')->get();
        $out = [];
        foreach ($rows as $row) {
            $out[] = [
                'account_id' => $row->account_id,
                'status' => $row->status,
                'first_name' => $row->first_name,
                'family_name' => $row->family_name,
                'national_id' => $row->national_id_encrypted ? Crypt::decryptString($row->national_id_encrypted) : null,
                'birth_certificate_number' => $row->birth_certificate_number_encrypted
                    ? Crypt::decryptString($row->birth_certificate_number_encrypted) : null,
                'address' => $row->address,
                'birth_date' => $row->birth_date,
                'bank_card_masked' => $this->maskedCard($row->bank_card_last4),
                'mobile_verified' => $this->mobileVerified($row->account_id),
                'submitted_at' => $row->submitted_at,
                'reviewed_at' => $row->reviewed_at,
                'rejection_reason' => $row->rejection_reason,
                'documents' => $this->documents($row->account_id),
            ];
        }

        return $out;
    }

    /** @return array{status:string} */
    public function review(string $accountId, mixed $decision, mixed $reason, string $reviewerId): array
    {
        if (! is_string($decision) || ! in_array($decision, ['approve', 'reject'], true)) {
            throw ValidationException::withMessages(['decision' => ['invalid decision']]);
        }
        if (! Str::isUuid($accountId)) {
            abort(404);
        }
        $reasonText = null;
        if ($decision === 'reject') {
            $reasonText = is_string($reason) ? trim($reason) : '';
            if ($reasonText === '' || mb_strlen($reasonText) > 500) {
                throw ValidationException::withMessages(['reason' => ['reason required']]);
            }
        }

        return DB::transaction(function () use ($accountId, $decision, $reasonText, $reviewerId): array {
            $row = DB::table('identity_profiles')->where('account_id', $accountId)->lockForUpdate()->first();
            if (! $row) {
                abort(404);
            }
            abort_if($row->status !== 'submitted', 409);
            if ($decision === 'approve') {
                DB::table('identity_profiles')->where('account_id', $accountId)->update([
                    'status' => 'approved', 'reviewed_at' => now(), 'reviewed_by' => $reviewerId,
                    'rejection_reason' => null, 'updated_at' => now(),
                ]);

                return ['status' => 'approved'];
            }
            DB::table('identity_profiles')->where('account_id', $accountId)->update([
                'status' => 'rejected', 'reviewed_at' => now(), 'reviewed_by' => $reviewerId,
                'rejection_reason' => $reasonText, 'updated_at' => now(),
            ]);

            return ['status' => 'rejected'];
        });
    }
}
