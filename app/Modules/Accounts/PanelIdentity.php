<?php

namespace App\Modules\Accounts;

use Illuminate\Support\Facades\Crypt;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Hash;
use Illuminate\Support\Str;

final class PanelIdentity
{
    public function createOwner(string $mobile, #[\SensitiveParameter] string $password): string
    {
        DB::statement('LOCK TABLE panel_principals IN SHARE ROW EXCLUSIVE MODE');
        abort_if(DB::table('panel_principals')->exists(), 409);
        $id = (string) Str::uuid();
        DB::table('panel_principals')->insert([
            'id' => $id, 'role' => 'admin', 'password_hash' => Hash::make($password),
            'mobile_key' => Mobile::key($mobile), 'mobile_encrypted' => Crypt::encryptString($mobile),
        ]);

        return $id;
    }

    public function authenticate(string $mobile, #[\SensitiveParameter] string $password): ?object
    {
        $actor = DB::table('panel_principals')->where('mobile_key', Mobile::key($mobile))->first();
        if (! $actor?->password_hash) {
            Hash::make(Str::random(32));
            return null;
        }
        if (! Hash::check($password, $actor->password_hash) || ! hash_equals(Crypt::decryptString($actor->mobile_encrypted), $mobile)) {
            return null;
        }

        return $actor;
    }

    public function verified(string $id): void
    {
        DB::table('panel_principals')->where('id', $id)->whereNull('mobile_verified_at')
            ->update(['mobile_verified_at' => now()]);
    }

    public function recordSettings(string $actor, bool $allowed): void
    {
        DB::table('panel_audit')->insert(['actor_id' => $actor, 'action' => 'otp.configure', 'allowed' => $allowed]);
    }

    public function createCustomer(string $mobileKey, string $mobileEncrypted, #[\SensitiveParameter] string $passwordHash): object
    {
        $accountId = (string) Str::uuid();
        $principalId = (string) Str::uuid();
        DB::table('accounts')->insert(['id' => $accountId, 'created_at' => now(), 'updated_at' => now()]);
        DB::table('panel_principals')->insert([
            'id' => $principalId, 'account_id' => $accountId, 'role' => 'customer',
            'password_hash' => $passwordHash, 'session_version' => 1,
            'mobile_key' => $mobileKey, 'mobile_encrypted' => $mobileEncrypted,
            'mobile_verified_at' => now(),
        ]);
        DB::table('identity_profiles')->insert([
            'account_id' => $accountId, 'status' => 'incomplete',
            'created_at' => now(), 'updated_at' => now(),
        ]);

        return DB::table('panel_principals')->where('id', $principalId)->first();
    }

    public function resetPassword(string $principalId, #[\SensitiveParameter] string $password): bool
    {
        $updated = DB::table('panel_principals')->where('id', $principalId)
            ->whereNull('disabled_at')
            ->update([
                'password_hash' => Hash::make($password),
                'session_version' => DB::raw('session_version + 1'),
            ]);

        return $updated === 1;
    }
}
