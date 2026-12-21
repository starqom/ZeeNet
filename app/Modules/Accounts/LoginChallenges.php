<?php

namespace App\Modules\Accounts;

use Carbon\CarbonImmutable;
use Closure;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Hash;
use Illuminate\Support\Str;

final class LoginChallenges
{
    // Only a trusted issuer can supply a destination. No OTP in HTTP responses.
    public function issue(string $principal, Closure $deliver, int $version): ?string
    {
        return DB::transaction(function () use ($principal, $deliver, $version) {
            $actor = DB::table('panel_principals')->where('id', $principal)
                ->whereNull('disabled_at')->lockForUpdate()->first();
            if (! $actor || $actor->session_version !== $version) {
                return null;
            }
            $row = DB::table('login_challenges')->where('principal_id', $principal)->lockForUpdate()->first();
            $now = CarbonImmutable::now();
            $sameWindow = $row && CarbonImmutable::parse($row->window_start)->addMinutes(15)->gt($now);
            if ($row && (CarbonImmutable::parse($row->issued_at)->addMinute()->gt($now)
                || ($sameWindow && ($row->issues >= 3 || $row->failures >= 3)))) {
                return null;
            }

            $id = (string) Str::uuid();
            $code = str_pad((string) random_int(0, 999999), 6, '0', STR_PAD_LEFT);
            DB::table('login_challenges')->updateOrInsert(['principal_id' => $principal], [
                'id' => $id, 'purpose' => 'login', 'code_hash' => Hash::make($code),
                'session_version' => $actor->session_version, 'consumed_at' => null,
                'issued_at' => $now, 'expires_at' => $now->addMinutes(2),
                'window_start' => $sameWindow ? $row->window_start : $now,
                'issues' => $sameWindow ? $row->issues + 1 : 1,
                'failures' => $sameWindow ? $row->failures : 0,
            ]);
            DB::afterCommit(fn () => $deliver($principal, $id, $code));

            return $id;
        });
    }

    public function consume(string $id, #[\SensitiveParameter] string $code): ?object
    {
        return DB::transaction(function () use ($id, $code) {
            $query = DB::table('login_challenges')->where('id', $id)->where('purpose', 'login');
            $principal = (clone $query)->value('principal_id');
            if (! $principal) {
                return null;
            }
            // Always take the principal lock before the challenge, including reissues.
            $actor = DB::table('panel_principals')->where('id', $principal)
                ->whereNull('disabled_at')->lockForUpdate()->first();
            $row = (clone $query)->lockForUpdate()->first();
            if (! $actor || ! $row || $actor->session_version !== $row->session_version
                || $row->consumed_at || $row->failures >= 3 || CarbonImmutable::parse($row->expires_at)->lte(now())) {
                return null;
            }
            $valid = Hash::check($code, $row->code_hash);
            if (! $valid) {
                $query->increment('failures');
                return null;
            }
            $query->update(['consumed_at' => now()]);

            return $actor;
        });
    }
}
