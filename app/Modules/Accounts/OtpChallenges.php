<?php

namespace App\Modules\Accounts;

use Carbon\CarbonImmutable;
use Closure;
use Illuminate\Support\Facades\Crypt;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Hash;
use Illuminate\Support\Str;

final class OtpChallenges
{
    /**
     * Issue a single-use OTP challenge. Returns null when the resend interval,
     * the three-issues-per-15-minutes window or the failure cap forbids it.
     * The plaintext code is returned only to the trusted delivery caller and is
     * never stored or logged.
     *
     * @return array{id:string, mobile_key:string, code:string}|null
     */
    public function issue(
        string $purpose,
        string $canonicalMobile,
        ?string $payload = null,
        ?string $principalId = null,
        int $sessionVersion = 0,
        ?string $expectedId = null,
    ): ?array {
        $mobileKey = Mobile::key($canonicalMobile);

        return DB::transaction(function () use ($purpose, $canonicalMobile, $payload, $principalId, $sessionVersion, $mobileKey, $expectedId): ?array {
            // Serialize even the first issuance, when no row exists to lock.
            DB::select('SELECT pg_advisory_xact_lock(hashtextextended(?, 0))', ['otp:'.$purpose.':'.$mobileKey]);
            $row = DB::table('panel_otp_challenges')
                ->where('mobile_key', $mobileKey)->where('purpose', $purpose)
                ->lockForUpdate()->first();
            if ($expectedId !== null && (! $row || $row->id !== $expectedId || $row->consumed_at !== null)) {
                return null;
            }
            $now = CarbonImmutable::now();
            $sameWindow = $row !== null && CarbonImmutable::parse($row->window_start)->addMinutes(15)->gt($now);
            if ($row) {
                $cooldown = $row->consumed_at === null
                    && CarbonImmutable::parse($row->issued_at)->addMinute()->gt($now);
                if ($cooldown || ($sameWindow && ($row->issues >= 3 || $row->failures >= 3))) {
                    return null;
                }
            }

            $id = (string) Str::uuid();
            $code = str_pad((string) random_int(0, 999999), 6, '0', STR_PAD_LEFT);
            $values = [
                'mobile_encrypted' => Crypt::encryptString($canonicalMobile),
                'code_hash' => Hash::make($code),
                'principal_id' => $principalId,
                'session_version' => $sessionVersion,
                'consumed_at' => null,
                'issued_at' => $now,
                'expires_at' => $now->addMinutes(2),
                'window_start' => $sameWindow ? $row->window_start : $now,
                'issues' => $sameWindow ? $row->issues + 1 : 1,
                'failures' => $sameWindow ? $row->failures : 0,
            ];
            if ($payload !== null) {
                $values['payload_encrypted'] = Crypt::encryptString($payload);
            }
            if ($row) {
                DB::table('panel_otp_challenges')->where('id', $row->id)->update(['id' => $id] + $values);
            } else {
                DB::table('panel_otp_challenges')->insert($values + [
                    'id' => $id, 'purpose' => $purpose, 'mobile_key' => $mobileKey,
                ]);
            }

            return ['id' => $id, 'mobile_key' => $mobileKey, 'code' => $code];
        });
    }

    public function consume(string $id, string $purpose, #[\SensitiveParameter] string $code, ?Closure $inside = null): mixed
    {
        return DB::transaction(function () use ($id, $purpose, $code, $inside): mixed {
            $row = DB::table('panel_otp_challenges')
                ->where('id', $id)->where('purpose', $purpose)->lockForUpdate()->first();
            if (! $row || $row->consumed_at !== null || (int) $row->failures >= 3
                || CarbonImmutable::parse($row->expires_at)->lte(now())) {
                return null;
            }
            if (! Hash::check($code, $row->code_hash)) {
                DB::table('panel_otp_challenges')->where('id', $id)->increment('failures');

                return null;
            }
            DB::table('panel_otp_challenges')->where('id', $id)->update(['consumed_at' => now()]);

            return $inside !== null ? $inside($row) : $row;
        });
    }

    public function recordSimulatedDelivery(
        string $challengeId,
        ?string $actorId,
        string $mobileKey,
        string $purpose,
        #[\SensitiveParameter] string $code,
    ): void {
        DB::table('panel_otp_deliveries')->insert([
            'challenge_id' => $challengeId,
            'actor_id' => $actorId,
            'mobile_key' => $mobileKey,
            'purpose' => $purpose,
            'code_encrypted' => Crypt::encryptString($code),
            'created_at' => now(),
        ]);
    }
}
