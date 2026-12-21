<?php

namespace App\Modules\SmsEngine;

use App\Modules\SmsEngine\Contracts\ResultOutbox;
use Carbon\CarbonImmutable;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Str;
use InvalidArgumentException;

/**
 * PostgreSQL-backed durable outbox with atomic claims, renewable leases and
 * monotonic fences. Lease/fence/backoff time comes from PostgreSQL server time.
 */
final class Outbox implements ResultOutbox
{
    public function __construct(private RedisWakeup $wakeup, private DatabaseClock $clock) {}

    /**
     * @param  array<string,mixed>  $event
     * @return array{id:string,duplicate:bool}
     */
    public function enqueue(string $accountId, string $uniqueKey, array $event, int $priority = 100, int $maxAttempts = 5, ?CarbonImmutable $availableAt = null): array
    {
        if (! RedisWakeup::isUuid($accountId) || ! RedisWakeup::isUuid($uniqueKey)) {
            throw new InvalidArgumentException('outbox key');
        }
        $event = SmsResultV1::validate($event);
        if ($event['account_id'] !== $accountId) {
            throw new InvalidArgumentException('outbox account');
        }
        if ($priority < 0 || $priority > 1000 || $maxAttempts < 1 || $maxAttempts > 20) {
            throw new InvalidArgumentException('outbox options');
        }
        $now = $this->clock->now();
        $row = [
            'id' => $event['id'],
            'account_id' => $accountId,
            'topic' => $event['type'],
            'unique_key' => $uniqueKey,
            'payload' => SmsResultV1::toJson($event),
            'correlation_id' => $event['correlation_id'],
            'occurrence_id' => $event['payload']['occurrence_id'],
            'attempt_id' => $event['payload']['attempt_id'],
            'idempotency_key' => $event['payload']['idempotency_key'],
            'priority' => $priority,
            'status' => 'pending',
            'attempts' => 0,
            'max_attempts' => $maxAttempts,
            'available_at' => ($availableAt ?? $now)->toISOString(),
            'fence' => 0,
            'created_at' => $now->toISOString(),
            'updated_at' => $now->toISOString(),
        ];
        $inserted = DB::table('outbox_messages')->insertOrIgnore($row);
        if ($inserted === 1) {
            $this->notifyAfterCommit($event['id']);

            return ['id' => $event['id'], 'duplicate' => false];
        }
        $existing = DB::table('outbox_messages')->where('account_id', $accountId)
            ->where('unique_key', $uniqueKey)->first(['id', 'payload']);
        if (! $existing) {
            throw new InvalidArgumentException('outbox duplicate mismatch');
        }
        $existingEvent = json_decode((string) $existing->payload, true, 32, JSON_THROW_ON_ERROR);
        if ($existing->id !== $event['id']
            || json_encode($this->normalized($existingEvent), JSON_THROW_ON_ERROR)
                !== json_encode($this->normalized($event), JSON_THROW_ON_ERROR)) {
            throw new InvalidArgumentException('outbox duplicate mismatch');
        }

        return ['id' => (string) $existing->id, 'duplicate' => true];
    }

    private function normalized(mixed $value): mixed
    {
        if (! is_array($value)) {
            return $value;
        }
        if (! array_is_list($value)) {
            ksort($value);
        }
        foreach ($value as $key => $item) {
            $value[$key] = $this->normalized($item);
        }

        return $value;
    }

    private function notifyAfterCommit(string $id): void
    {
        if (DB::transactionLevel() > 0) {
            DB::afterCommit(fn () => $this->wakeup->notify($id));
        } else {
            $this->wakeup->notify($id);
        }
    }

    /**
     * Claim one due message. Urgent rows (priority <= config threshold) have a
     * reserved share of capacity so normal backlog cannot starve them.
     */
    public function claim(string $workerId, int $leaseSeconds = 60, ?int $capacity = null, ?int $reservedUrgent = null): ?object
    {
        $workerId = trim($workerId);
        if (! preg_match('/\A[a-zA-Z0-9_.:-]{1,64}\z/', $workerId)) {
            throw new InvalidArgumentException('worker id');
        }
        $capacity = max(1, $capacity ?? (int) config('outbox.worker_capacity', 16));
        $reservedUrgent = max(0, min($capacity, $reservedUrgent ?? (int) config('outbox.urgent_reserve', 1)));
        $leaseSeconds = max(1, min(3600, $leaseSeconds));
        $urgentMax = (int) config('outbox.urgent_priority_max', 20);

        return DB::transaction(function () use ($workerId, $leaseSeconds, $capacity, $reservedUrgent, $urgentMax) {
            // Serialize capacity accounting only; each worker still claims one
            // row atomically under FOR UPDATE SKIP LOCKED.
            DB::select("SELECT pg_advisory_xact_lock(hashtext('zeenet:outbox:claim'))");
            $now = $this->clock->now();
            $active = (int) DB::table('outbox_messages')->where('status', 'leased')
                ->where('lease_expires_at', '>', $now->toISOString())->count();
            if ($active >= $capacity) {
                return null;
            }
            $due = function ($query) use ($now): void {
                $query->where(function ($inner) use ($now): void {
                    $inner->where(function ($pending) use ($now): void {
                        $pending->where('status', 'pending')->where('available_at', '<=', $now->toISOString());
                    })->orWhere(function ($expired) use ($now): void {
                        $expired->where('status', 'leased')->where('lease_expires_at', '<=', $now->toISOString());
                    });
                })->whereColumn('attempts', '<', 'max_attempts');
            };

            // Reserve the configured slots for urgent work. Normal rows may use
            // only the non-reserved capacity even while urgent rows are absent.
            $normalLimitReached = $active >= max(0, $capacity - $reservedUrgent);
            $row = DB::table('outbox_messages')->where('priority', '<=', $urgentMax)
                ->where($due)->orderBy('priority')->orderBy('available_at')->orderBy('created_at')
                ->lock('for update skip locked')->first();
            if (! $row && ! $normalLimitReached) {
                $row = DB::table('outbox_messages')->where('priority', '>', $urgentMax)
                    ->where($due)->orderBy('priority')->orderBy('available_at')->orderBy('created_at')
                    ->lock('for update skip locked')->first();
            }
            if (! $row) {
                return null;
            }
            $updated = DB::table('outbox_messages')->where('id', $row->id)
                ->where('status', $row->status)->where('fence', $row->fence)->update([
                    'status' => 'leased',
                    'worker_id' => $workerId,
                    'lease_expires_at' => $now->addSeconds($leaseSeconds)->toISOString(),
                    'fence' => $row->fence + 1,
                    'attempts' => $row->attempts + 1,
                    'updated_at' => $now->toISOString(),
                ]);
            if ($updated !== 1) {
                return null;
            }

            return DB::table('outbox_messages')->where('id', $row->id)->first();
        });
    }

    public function renew(string $id, string $workerId, int $fence, int $leaseSeconds = 60): bool
    {
        $now = $this->clock->now();
        $updated = DB::table('outbox_messages')->where('id', $id)->where('status', 'leased')
            ->where('worker_id', $workerId)->where('fence', $fence)
            ->where('lease_expires_at', '>', $now->toISOString())->update([
                'lease_expires_at' => $now->addSeconds(max(1, min(3600, $leaseSeconds)))->toISOString(),
                'updated_at' => $now->toISOString(),
            ]);

        return $updated === 1;
    }

    /** Complete an owned lease. UNKNOWN is terminal and never claimed again. */
    public function ack(string $id, string $workerId, int $fence, string $outcome = 'DONE'): bool
    {
        if (! in_array($outcome, ['DONE', 'UNKNOWN'], true)) {
            throw new InvalidArgumentException('ack outcome');
        }

        return DB::transaction(function () use ($id, $workerId, $fence, $outcome): bool {
            $now = $this->clock->now();
            $row = DB::table('outbox_messages')->where('id', $id)->lockForUpdate()->first();
            if (! $row || $row->status !== 'leased' || $row->worker_id !== $workerId
                || (int) $row->fence !== $fence || CarbonImmutable::parse($row->lease_expires_at)->lte($now)) {
                return false;
            }
            $updated = DB::table('outbox_messages')->where('id', $id)->where('fence', $fence)
                ->where('worker_id', $workerId)->where('status', 'leased')->update([
                    'status' => $outcome === 'UNKNOWN' ? 'reconciling' : 'done',
                    'worker_id' => null,
                    'lease_expires_at' => null,
                    'finished_at' => $now->toISOString(),
                    'updated_at' => $now->toISOString(),
                ]);

            return $updated === 1;
        });
    }

    /** Release a failed owned lease for bounded retry with sanitized backoff. */
    public function fail(string $id, string $workerId, int $fence, string $errorCode = 'WORKER_ERROR'): bool
    {
        $errorCode = $this->errorCode($errorCode, 'WORKER_ERROR');

        return DB::transaction(function () use ($id, $workerId, $fence, $errorCode): bool {
            $now = $this->clock->now();
            $row = DB::table('outbox_messages')->where('id', $id)->lockForUpdate()->first();
            if (! $row || $row->status !== 'leased' || $row->worker_id !== $workerId
                || (int) $row->fence !== $fence || CarbonImmutable::parse($row->lease_expires_at)->lte($now)) {
                return false;
            }
            if ((int) $row->attempts >= (int) $row->max_attempts) {
                $values = [
                    'status' => 'failed', 'worker_id' => null, 'lease_expires_at' => null,
                    'last_error' => $errorCode, 'finished_at' => $now->toISOString(),
                ];
            } else {
                $delay = min(300, 2 ** min(10, (int) $row->attempts));
                $values = [
                    'status' => 'pending', 'worker_id' => null, 'lease_expires_at' => null,
                    'available_at' => $now->addSeconds($delay)->toISOString(), 'last_error' => $errorCode,
                ];
            }
            $values['updated_at'] = $now->toISOString();

            return DB::table('outbox_messages')->where('id', $id)->where('fence', $fence)
                ->where('worker_id', $workerId)->where('status', 'leased')->update($values) === 1;
        });
    }

    /** Terminal quarantine for unsupported/invalid result contracts; never retried or resent. */
    public function quarantine(string $id, string $workerId, int $fence, string $errorCode = 'INVALID_RESULT'): bool
    {
        $errorCode = $this->errorCode($errorCode, 'INVALID_RESULT');

        return DB::transaction(function () use ($id, $workerId, $fence, $errorCode): bool {
            $now = $this->clock->now();
            $row = DB::table('outbox_messages')->where('id', $id)->lockForUpdate()->first();
            if (! $row || $row->status !== 'leased' || $row->worker_id !== $workerId
                || (int) $row->fence !== $fence || CarbonImmutable::parse($row->lease_expires_at)->lte($now)) {
                return false;
            }

            return DB::table('outbox_messages')->where('id', $id)->where('fence', $fence)
                ->where('worker_id', $workerId)->where('status', 'leased')->update([
                    'status' => 'quarantined', 'worker_id' => null, 'lease_expires_at' => null,
                    'last_error' => $errorCode, 'finished_at' => $now->toISOString(),
                    'updated_at' => $now->toISOString(),
                ]) === 1;
        });
    }

    private function errorCode(string $value, string $fallback): string
    {
        return preg_match('/\A[A-Z0-9_.-]{1,64}\z/', $value) ? $value : $fallback;
    }

    /** @return array{requeued:int,failed:int} */
    public function reapExpired(): array
    {
        return DB::transaction(function (): array {
            $now = $this->clock->now();
            $rows = DB::table('outbox_messages')->where('status', 'leased')
                ->where('lease_expires_at', '<=', $now->toISOString())->lock('for update skip locked')->get();
            $requeued = 0;
            $failed = 0;
            foreach ($rows as $row) {
                if ((int) $row->attempts >= (int) $row->max_attempts) {
                    DB::table('outbox_messages')->where('id', $row->id)->update([
                        'status' => 'failed', 'worker_id' => null, 'lease_expires_at' => null,
                        'last_error' => 'LEASE_EXHAUSTED', 'finished_at' => $now->toISOString(),
                        'updated_at' => $now->toISOString(),
                    ]);
                    $failed++;
                } else {
                    $delay = min(300, 2 ** min(10, (int) $row->attempts));
                    DB::table('outbox_messages')->where('id', $row->id)->update([
                        'status' => 'pending', 'worker_id' => null, 'lease_expires_at' => null,
                        'available_at' => $now->addSeconds($delay)->toISOString(),
                        'last_error' => 'LEASE_EXPIRED', 'updated_at' => $now->toISOString(),
                    ]);
                    $requeued++;
                }
            }

            return ['requeued' => $requeued, 'failed' => $failed];
        });
    }

    /** @return array<string,mixed> */
    public function pressure(): array
    {
        $now = $this->clock->now();
        $counts = DB::table('outbox_messages')->selectRaw('status, count(*) as aggregate')
            ->groupBy('status')->pluck('aggregate', 'status')->map(fn ($v) => (int) $v)->all();
        $oldest = DB::table('outbox_messages')->where('status', 'pending')->min('available_at');
        $urgent = (int) DB::table('outbox_messages')->where('status', 'pending')
            ->where('priority', '<=', (int) config('outbox.urgent_priority_max', 20))->count();
        $stale = (int) DB::table('outbox_messages')->where('status', 'leased')
            ->where('lease_expires_at', '<=', $now->toISOString())->count();
        $oldestAge = $oldest ? max(0, (int) CarbonImmutable::parse($oldest)->diffInSeconds($now, false)) : 0;

        return [
            'pending' => $counts['pending'] ?? 0,
            'leased' => $counts['leased'] ?? 0,
            'done' => $counts['done'] ?? 0,
            'failed' => $counts['failed'] ?? 0,
            'reconciling' => $counts['reconciling'] ?? 0,
            'quarantined' => $counts['quarantined'] ?? 0,
            'urgent_pending' => $urgent,
            'stale_leases' => $stale,
            'oldest_pending_age_seconds' => $oldestAge,
            'pressure' => (($counts['pending'] ?? 0) + ($counts['leased'] ?? 0)) >= max(1, (int) config('outbox.worker_capacity', 16)),
        ];
    }

    /** @return array<string,mixed>|null */
    public function find(string $id): ?object
    {
        if (! Str::isUuid($id) || ! RedisWakeup::isUuid($id)) {
            return null;
        }

        return DB::table('outbox_messages')->where('id', $id)->first();
    }
}
