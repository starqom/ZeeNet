<?php

namespace App\Modules\SmsEngine;

use App\Modules\SmsEngine\Contracts\SchedulerLeaseStore;
use Carbon\CarbonImmutable;
use Illuminate\Support\Facades\DB;
use InvalidArgumentException;

/** Single-owner scheduler lease with a monotonic fence and PostgreSQL clock. */
final class SchedulerLease implements SchedulerLeaseStore
{
    public function __construct(private DatabaseClock $clock) {}

    public function acquire(string $name, string $ownerId, int $seconds = 30): ?int
    {
        if (! preg_match('/\A[a-zA-Z0-9_.:-]{1,64}\z/', $ownerId)
            || ! preg_match('/\A[a-zA-Z0-9_.:-]{1,64}\z/', $name)) {
            throw new InvalidArgumentException('lease identity');
        }

        return DB::transaction(function () use ($name, $ownerId, $seconds): ?int {
            $now = $this->clock->now();
            $expires = $now->addSeconds(max(1, min(3600, $seconds)))->toISOString();
            DB::table('outbox_leases')->insertOrIgnore([
                'name' => $name, 'owner_id' => $ownerId, 'fence' => 1,
                'expires_at' => $expires, 'updated_at' => $now->toISOString(),
            ]);
            $row = DB::table('outbox_leases')->where('name', $name)->lockForUpdate()->first();
            if (! $row) {
                return null;
            }
            if ($row->owner_id === $ownerId && CarbonImmutable::parse($row->expires_at)->gt($now)) {
                return (int) $row->fence;
            }
            if (CarbonImmutable::parse($row->expires_at)->gt($now)) {
                return null;
            }
            $fence = (int) $row->fence + 1;
            DB::table('outbox_leases')->where('name', $name)->update([
                'owner_id' => $ownerId, 'fence' => $fence, 'expires_at' => $expires,
                'updated_at' => $now->toISOString(),
            ]);

            return $fence;
        });
    }

    public function renew(string $name, string $ownerId, int $fence, int $seconds = 30): bool
    {
        $now = $this->clock->now();
        $updated = DB::table('outbox_leases')->where('name', $name)->where('owner_id', $ownerId)
            ->where('fence', $fence)->where('expires_at', '>', $now->toISOString())->update([
                'expires_at' => $now->addSeconds(max(1, min(3600, $seconds)))->toISOString(),
                'updated_at' => $now->toISOString(),
            ]);

        return $updated === 1;
    }

    public function release(string $name, string $ownerId, int $fence): bool
    {
        $now = $this->clock->now();

        return DB::table('outbox_leases')->where('name', $name)->where('owner_id', $ownerId)
            ->where('fence', $fence)->update([
                'expires_at' => $now->toISOString(),
                'updated_at' => $now->toISOString(),
            ]) === 1;
    }
}
