<?php

namespace Tests\Feature;

use App\Modules\SmsEngine\Inbox;
use App\Modules\SmsEngine\Outbox;
use App\Modules\SmsEngine\RedisWakeup;
use App\Modules\SmsEngine\SchedulerLease;
use App\Modules\SmsEngine\SmsResultV1;
use Carbon\CarbonImmutable;
use Illuminate\Support\Facades\Cache;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Redis;
use Illuminate\Support\Str;
use InvalidArgumentException;
use RuntimeException;
use Symfony\Component\Process\Process;
use Tests\TestCase;

final class OutboxQueueTest extends TestCase
{
    /** @param array<string,mixed> $overrides */
    private function event(string $account, array $overrides = []): array
    {
        $event = [
            'schema_version' => 1,
            'type' => 'sms.result.v1',
            'id' => (string) Str::uuid(),
            'account_id' => $account,
            'correlation_id' => (string) Str::uuid(),
            'created_at' => '2026-12-21T12:00:00Z',
            'payload' => [
                'occurrence_id' => (string) Str::uuid(),
                'attempt_id' => (string) Str::uuid(),
                'idempotency_key' => (string) Str::uuid(),
                'fence' => 1,
                'outcome' => 'ACCEPTED',
            ],
        ];
        foreach ($overrides as $path => $value) {
            $parts = explode('.', $path);
            if (count($parts) === 1) {
                $event[$parts[0]] = $value;
            } else {
                $event[$parts[0]][$parts[1]] = $value;
            }
        }

        return $event;
    }

    private function clearAccount(string $account): void
    {
        DB::table('outbox_messages')->where('account_id', $account)->delete();
        DB::table('outbox_inbox')->where('account_id', $account)->delete();
    }

    private function dbNow(): CarbonImmutable
    {
        return CarbonImmutable::parse((string) DB::selectOne('SELECT clock_timestamp() AS now')->now);
    }

    public function test_outbox_validates_json_contract_and_dedupes_within_account_only(): void
    {
        $account = (string) Str::uuid();
        $other = (string) Str::uuid();
        $outbox = app(Outbox::class);
        $event = $this->event($account);
        $key = (string) Str::uuid();
        try {
            $first = $outbox->enqueue($account, $key, $event);
            $again = $outbox->enqueue($account, $key, $event);
            $this->assertFalse($first['duplicate']);
            $this->assertTrue($again['duplicate']);
            $this->assertSame($first['id'], $again['id']);

            $conflict = $this->event($account, ['payload.idempotency_key' => (string) Str::uuid()]);
            $mismatch = false;
            try {
                $outbox->enqueue($account, $key, $conflict);
            } catch (InvalidArgumentException) {
                $mismatch = true;
            }
            $this->assertTrue($mismatch, 'same unique key with different payload must fail closed');
            $this->assertSame(1, DB::table('outbox_messages')->where('account_id', $account)->where('unique_key', $key)->count());

            $otherEvent = $this->event($other);
            $across = $outbox->enqueue($other, $key, $otherEvent);
            $this->assertFalse($across['duplicate']);
            $this->assertSame(2, DB::table('outbox_messages')->where('unique_key', $key)->count());

            $row = DB::table('outbox_messages')->where('id', $event['id'])->first();
            $stored = json_decode($row->payload, true, 32, JSON_THROW_ON_ERROR);
            $this->assertSame(1, $stored['schema_version']);
            $this->assertSame($event['id'], $stored['id']);
            $this->assertStringNotContainsString('O:', $row->payload);
            $this->assertSame('pending', $row->status);
            $this->assertSame(0, (int) $row->fence);

            foreach ([
                ['schema_version' => 2],
                ['type' => 'sms.result.v2'],
                ['tenant_id' => $account],
                ['created_at' => '2026-02-31T00:00:00Z'],
                ['payload.outcome' => 'RETRY'],
                ['payload.fence' => 0],
            ] as $bad) {
                $invalid = $this->event($account, $bad);
                $thrown = false;
                try {
                    SmsResultV1::validate($invalid);
                } catch (InvalidArgumentException) {
                    $thrown = true;
                }
                $this->assertTrue($thrown, json_encode($bad));
            }
            $fixture = SmsResultV1::fromJson((string) file_get_contents(base_path('tests/Fixtures/result-v1.json')));
            $this->assertSame('sms.result.v1', $fixture['type']);
        } finally {
            $this->clearAccount($account);
            $this->clearAccount($other);
        }
    }

    public function test_claim_renew_expiry_and_stale_fence_cannot_commit(): void
    {
        $account = (string) Str::uuid();
        $outbox = app(Outbox::class);
        $event = $this->event($account);
        try {
            $outbox->enqueue($account, (string) Str::uuid(), $event);
            $claimed = $outbox->claim('worker-a', 60, 16, 1);
            $this->assertNotNull($claimed);
            $this->assertSame(1, (int) $claimed->fence);
            $this->assertSame(1, (int) $claimed->attempts);
            $this->assertSame('leased', $claimed->status);
            $this->assertTrue($outbox->renew($claimed->id, 'worker-a', 1, 120));
            $this->assertFalse($outbox->renew($claimed->id, 'worker-b', 1, 60));
            $this->assertFalse($outbox->ack($claimed->id, 'worker-a', 99, 'DONE'));

            DB::table('outbox_messages')->where('id', $claimed->id)
                ->update(['lease_expires_at' => DB::raw("clock_timestamp() - interval '1 second'")]);
            $this->assertFalse($outbox->renew($claimed->id, 'worker-a', 1, 60));
            $this->assertFalse($outbox->ack($claimed->id, 'worker-a', 1, 'DONE'));
            $takeover = $outbox->claim('worker-b', 60, 16, 1);
            $this->assertNotNull($takeover);
            $this->assertSame(2, (int) $takeover->fence);
            $this->assertSame(2, (int) $takeover->attempts);
            $this->assertFalse($outbox->ack($claimed->id, 'worker-a', 1, 'DONE'));
            $this->assertTrue($outbox->ack($takeover->id, 'worker-b', 2, 'DONE'));
            $this->assertSame('done', DB::table('outbox_messages')->where('id', $event['id'])->value('status'));
            $this->assertFalse($outbox->ack($takeover->id, 'worker-b', 2, 'DONE'));
        } finally {
            $this->clearAccount($account);
        }
    }

    public function test_retry_backoff_max_attempts_and_unknown_never_auto_resends(): void
    {
        $account = (string) Str::uuid();
        $outbox = app(Outbox::class);
        $event = $this->event($account);
        $unknown = $this->event($account, ['payload.outcome' => 'UNKNOWN']);
        try {
            $outbox->enqueue($account, (string) Str::uuid(), $event, 100, 2);
            $first = $outbox->claim('worker-a', 60, 16, 1);
            $this->assertNotNull($first, 'rows='.json_encode(DB::table('outbox_messages')->where('account_id', $account)->get()));
            $this->assertTrue($outbox->fail($first->id, 'worker-a', $first->fence, 'PROVIDER_5XX'));
            $this->assertNull($outbox->claim('worker-b', 60, 16, 1), 'backoff must defer retry');
            $pending = DB::table('outbox_messages')->where('id', $event['id'])->first();
            $this->assertSame('pending', $pending->status);
            $this->assertSame('PROVIDER_5XX', $pending->last_error);
            $this->assertTrue(CarbonImmutable::parse($pending->available_at)->gt($this->dbNow()));
            DB::table('outbox_messages')->where('id', $event['id'])
                ->update(['available_at' => DB::raw("clock_timestamp() - interval '1 second'")]);
            $second = $outbox->claim('worker-b', 60, 16, 1);
            $this->assertNotNull($second);
            $this->assertSame(2, (int) $second->attempts);
            $this->assertTrue($outbox->fail($second->id, 'worker-b', $second->fence, 'PROVIDER_5XX'));
            $this->assertSame('failed', DB::table('outbox_messages')->where('id', $event['id'])->value('status'));
            $terminal = DB::table('outbox_messages')->where('id', $event['id'])->first();
            $this->assertNull($terminal->worker_id);
            $this->assertNull($terminal->lease_expires_at);
            $this->assertNotNull($terminal->finished_at);
            $this->assertSame('PROVIDER_5XX', $terminal->last_error);
            $this->assertNull($outbox->claim('worker-c', 60, 16, 1));

            $outbox->enqueue($account, (string) Str::uuid(), $unknown, 100, 5);
            $claimed = $outbox->claim('worker-c', 60, 16, 1);
            $this->assertSame($unknown['id'], $claimed->id);
            $this->assertTrue($outbox->ack($claimed->id, 'worker-c', $claimed->fence, 'UNKNOWN'));
            $this->assertNull($outbox->claim('worker-d', 60, 16, 1));
            $row = DB::table('outbox_messages')->where('id', $unknown['id'])->first();
            $this->assertSame('reconciling', $row->status);
            $this->assertNotNull($row->finished_at);
        } finally {
            $this->clearAccount($account);
        }
    }

    public function test_invalid_result_is_quarantined_without_effect(): void
    {
        $account = (string) Str::uuid();
        $id = (string) Str::uuid();
        $now = now()->subMinute();
        try {
            DB::table('outbox_messages')->insert([
                'id' => $id, 'account_id' => $account, 'topic' => 'sms.result.v1',
                'unique_key' => (string) Str::uuid(), 'payload' => json_encode(['invalid' => true]),
                'priority' => 0, 'status' => 'pending', 'attempts' => 0, 'max_attempts' => 1,
                'available_at' => $now->subYear()->toISOString(), 'fence' => 0,
                'created_at' => $now->toISOString(), 'updated_at' => $now->toISOString(),
            ]);
            $this->artisan('outbox:work', ['--once' => true, '--worker' => 'test-worker-fail'])->assertSuccessful();
            $row = DB::table('outbox_messages')->where('id', $id)->first();
            $this->assertSame('quarantined', $row->status);
            $this->assertSame('INVALID_RESULT', $row->last_error);
            $this->assertNull($row->worker_id);
            $this->assertNull($row->lease_expires_at);
            $this->assertNotNull($row->finished_at);
            $this->assertSame(1, (int) $row->attempts);
            $this->assertStringNotContainsString('invalid', (string) $row->last_error);
            $this->assertFalse(DB::table('outbox_inbox')->where('event_id', $id)->exists());
            $this->assertNull(app(Outbox::class)->claim('worker-after-quarantine', 60, 16, 0));
        } finally {
            DB::table('outbox_messages')->where('id', $id)->delete();
        }
    }

    public function test_worker_verifies_fence_against_claimed_durable_row(): void
    {
        $account = (string) Str::uuid();
        $id = (string) Str::uuid();
        $now = now()->subMinute();
        try {
            $event = $this->event($account, ['id' => $id, 'payload.fence' => 2]);
            DB::table('outbox_messages')->insert([
                'id' => $id, 'account_id' => $account, 'topic' => 'sms.result.v1',
                'unique_key' => (string) Str::uuid(), 'payload' => SmsResultV1::toJson($event),
                'correlation_id' => $event['correlation_id'],
                'occurrence_id' => $event['payload']['occurrence_id'],
                'attempt_id' => $event['payload']['attempt_id'],
                'idempotency_key' => $event['payload']['idempotency_key'],
                'priority' => 0, 'status' => 'pending', 'attempts' => 0, 'max_attempts' => 3,
                'available_at' => $now->subYear()->toISOString(), 'fence' => 0,
                'created_at' => $now->toISOString(), 'updated_at' => $now->toISOString(),
            ]);
            $this->artisan('outbox:work', ['--once' => true, '--worker' => 'test-worker-verify'])->assertSuccessful();
            $row = DB::table('outbox_messages')->where('id', $id)->first();
            $this->assertSame('quarantined', $row->status);
            $this->assertSame('INVALID_RESULT', $row->last_error);
            $this->assertSame(1, (int) $row->fence);
            $this->assertSame(1, (int) $row->attempts);
            $this->assertFalse(DB::table('outbox_inbox')->where('event_id', $id)->exists());
        } finally {
            DB::table('outbox_messages')->where('id', $id)->delete();
        }
    }

    public function test_worker_quarantines_mismatched_durable_event_fields(): void
    {
        $account = (string) Str::uuid();
        $now = now()->subMinute();
        $columns = [
            'correlation_id' => 'correlation_id',
            'occurrence_id' => 'payload.occurrence_id',
            'attempt_id' => 'payload.attempt_id',
            'idempotency_key' => 'payload.idempotency_key',
        ];
        try {
            foreach ($columns as $column => $path) {
                $event = $this->event($account);
                DB::table('outbox_messages')->insert([
                    'id' => $event['id'], 'account_id' => $account, 'topic' => 'sms.result.v1',
                    'unique_key' => (string) Str::uuid(), 'payload' => SmsResultV1::toJson($event),
                    'correlation_id' => $event['correlation_id'],
                    'occurrence_id' => $event['payload']['occurrence_id'],
                    'attempt_id' => $event['payload']['attempt_id'],
                    'idempotency_key' => $event['payload']['idempotency_key'],
                    'priority' => 0, 'status' => 'pending', 'attempts' => 0, 'max_attempts' => 3,
                    'available_at' => $now->subYear()->toISOString(), 'fence' => 0,
                    'created_at' => $now->toISOString(), 'updated_at' => $now->toISOString(),
                ]);
                DB::table('outbox_messages')->where('id', $event['id'])
                    ->update([$column => (string) Str::uuid()]);
                $this->artisan('outbox:work', ['--once' => true, '--worker' => 'test-worker-field-'.$column])
                    ->assertSuccessful();
                $row = DB::table('outbox_messages')->where('id', $event['id'])->first();
                $this->assertSame('quarantined', $row->status, $column);
                $this->assertSame('INVALID_RESULT', $row->last_error, $column);
                $this->assertFalse(DB::table('outbox_inbox')->where('event_id', $event['id'])->exists(), $column);
                DB::table('outbox_messages')->where('id', $event['id'])->delete();
            }
        } finally {
            DB::table('outbox_messages')->where('account_id', $account)->delete();
        }
    }

    public function test_priority_and_reserved_urgent_capacity(): void
    {
        $account = (string) Str::uuid();
        $outbox = app(Outbox::class);
        $normal1 = $this->event($account);
        $normal2 = $this->event($account);
        $urgent = $this->event($account);
        try {
            $outbox->enqueue($account, (string) Str::uuid(), $normal1, 100, 5);
            $outbox->enqueue($account, (string) Str::uuid(), $normal2, 100, 5);
            $first = $outbox->claim('worker-1', 60, 2, 1);
            $this->assertNotNull($first);
            $this->assertSame($normal1['id'], $first->id);
            // One slot is reserved for urgent work; normal backlog cannot consume it.
            $this->assertNull($outbox->claim('worker-2', 60, 2, 1));
            $outbox->enqueue($account, (string) Str::uuid(), $urgent, 10, 5);
            $second = $outbox->claim('worker-2', 60, 2, 1);
            $this->assertNotNull($second);
            $this->assertSame($urgent['id'], $second->id);
            $this->assertSame(10, (int) $second->priority);
            $this->assertNull($outbox->claim('worker-3', 60, 2, 1));
        } finally {
            $this->clearAccount($account);
        }
    }

    public function test_inbox_dedupe_and_effect_commit_atomically(): void
    {
        $account = (string) Str::uuid();
        $inbox = app(Inbox::class);
        $event = $this->event($account);
        $sameEffect = $this->event($account, ['payload.idempotency_key' => $event['payload']['idempotency_key']]);
        $failed = $this->event($account);
        $calls = 0;
        try {
            $effectName = 'test-effect-'.substr($account, 0, 8);
            $first = $inbox->apply($account, $event, function () use (&$calls, $effectName): void {
                $calls++;
                DB::table('outbox_leases')->insert([
                    'name' => $effectName, 'owner_id' => 'effect-test', 'fence' => 1,
                    'expires_at' => now()->addMinute()->toISOString(), 'updated_at' => now()->toISOString(),
                ]);
            });
            $this->assertTrue(DB::table('outbox_leases')->where('name', $effectName)->exists());
            $this->assertSame('processed', $first['status']);
            $this->assertSame(1, $calls);
            $duplicate = $inbox->apply($account, $event, function () use (&$calls): void {
                $calls++;
            });
            $this->assertSame('duplicate', $duplicate['status']);
            $this->assertSame(1, $calls);
            $verifyRejected = false;
            try {
                $inbox->apply($account, $event, function () use (&$calls): void {
                    $calls++;
                }, static fn (): bool => false);
            } catch (InvalidArgumentException) {
                $verifyRejected = true;
            }
            $this->assertTrue($verifyRejected, 'verification must run before duplicate return');
            $this->assertSame(1, $calls);
            $sameKey = $inbox->apply($account, $sameEffect, function () use (&$calls): void {
                $calls++;
            });
            $this->assertSame('duplicate', $sameKey['status']);
            $this->assertSame(1, $calls);

            $thrown = false;
            try {
                $inbox->apply($account, $failed, function () use (&$calls, $account): void {
                    $calls++;
                    DB::table('outbox_leases')->insert([
                        'name' => 'test-rollback-'.substr($account, 0, 8), 'owner_id' => 'effect-test', 'fence' => 1,
                        'expires_at' => now()->addMinute()->toISOString(), 'updated_at' => now()->toISOString(),
                    ]);
                    throw new RuntimeException('effect failed');
                });
            } catch (InvalidArgumentException) {
                $thrown = true;
            }
            $this->assertTrue($thrown);
            $this->assertSame(2, $calls);
            $this->assertFalse(DB::table('outbox_inbox')->where('event_id', $failed['id'])->exists());
            $this->assertFalse(DB::table('outbox_leases')->where('name', 'test-rollback-'.substr($account, 0, 8))->exists());

            $verifyThrown = false;
            try {
                $inbox->apply($account, $failed, function () use (&$calls): void {
                    $calls++;
                }, static fn (): bool => false);
            } catch (InvalidArgumentException) {
                $verifyThrown = true;
            }
            $this->assertTrue($verifyThrown);
            $this->assertSame(2, $calls);
            $this->assertFalse(DB::table('outbox_inbox')->where('event_id', $failed['id'])->exists());

            $mismatch = false;
            try {
                $inbox->apply((string) Str::uuid(), $failed, function (): void {});
            } catch (InvalidArgumentException) {
                $mismatch = true;
            }
            $this->assertTrue($mismatch);
        } finally {
            $this->clearAccount($account);
            DB::table('outbox_leases')->whereIn('name', ['test-effect-'.substr($account, 0, 8), 'test-rollback-'.substr($account, 0, 8)])->delete();
        }
    }

    public function test_two_database_clients_claim_once_and_inbox_dedupes_concurrently(): void
    {
        $this->assertSame('testing', config('app.env'));
        $account = (string) Str::uuid();
        $outbox = app(Outbox::class);
        $event = $this->event($account);
        $clients = [];
        try {
            $outbox->enqueue($account, (string) Str::uuid(), $event);
            $worker = <<<'PHP'
                require 'vendor/autoload.php';
                $app = require 'bootstrap/app.php';
                $app->make(Illuminate\Contracts\Console\Kernel::class)->bootstrap();
                [$mode, $id] = json_decode(stream_get_contents(STDIN), true);
                echo "ready\n";
                if ($mode === 'claim') {
                    $row = app(App\Modules\SmsEngine\Outbox::class)->claim($id, 60, 16, 1);
                    echo json_encode($row ? ['id' => $row->id, 'fence' => (int) $row->fence] : null);
                } else {
                    $event = App\Modules\SmsEngine\SmsResultV1::fromJson(json_encode([
                        'schema_version' => 1, 'type' => 'sms.result.v1', 'id' => $id['id'],
                        'account_id' => $id['account_id'], 'correlation_id' => $id['correlation_id'],
                        'created_at' => $id['created_at'], 'payload' => $id['payload'],
                    ], JSON_THROW_ON_ERROR));
                    $result = app(App\Modules\SmsEngine\Inbox::class)->apply($id['account_id'], $event, static function (): void {});
                    echo $result['status'];
                }
                PHP;
            foreach (['worker-a', 'worker-b'] as $name) {
                $client = new Process([PHP_BINARY, '-r', $worker], base_path(), null, json_encode(['claim', $name]), 60);
                $clients[] = $client;
                $client->start();
            }
            foreach ($clients as $client) {
                $this->assertTrue($client->waitUntil(fn ($type, $buffer) => str_contains($buffer, 'ready')));
            }
            $results = [];
            foreach ($clients as $client) {
                $this->assertSame(0, $client->wait(), $client->getErrorOutput());
                $results[] = json_decode(trim(substr($client->getOutput(), 6)), true);
            }
            $nonNull = array_values(array_filter($results));
            $this->assertCount(1, $nonNull);
            $this->assertSame($event['id'], $nonNull[0]['id']);
            $this->assertSame(1, $nonNull[0]['fence']);
            $this->assertSame(1, (int) DB::table('outbox_messages')->where('id', $event['id'])->value('attempts'));

            $clients = [];
            foreach (['inbox-a', 'inbox-b'] as $_) {
                $client = new Process([PHP_BINARY, '-r', $worker], base_path(), null, json_encode(['inbox', $event]), 60);
                $clients[] = $client;
                $client->start();
            }
            foreach ($clients as $client) {
                $this->assertTrue($client->waitUntil(fn ($type, $buffer) => str_contains($buffer, 'ready')));
            }
            $statuses = [];
            foreach ($clients as $client) {
                $this->assertSame(0, $client->wait(), $client->getErrorOutput());
                $statuses[] = trim(substr($client->getOutput(), 6));
            }
            $this->assertEqualsCanonicalizing(['processed', 'duplicate'], $statuses);
            $this->assertSame(1, DB::table('outbox_inbox')->where('account_id', $account)->count());
        } finally {
            foreach ($clients as $client) {
                $client->stop();
            }
            $this->clearAccount($account);
        }
    }

    public function test_redis_wakeup_is_id_only_and_redis_outage_keeps_outbox_durable(): void
    {
        $account = (string) Str::uuid();
        $outbox = app(Outbox::class);
        $event = $this->event($account);
        $second = $this->event($account);
        try {
            Redis::connection()->del(RedisWakeup::KEY);
            config(['database.redis.default.host' => '127.0.0.1', 'database.redis.default.port' => 1]);
            Redis::clearResolvedInstance('redis');
            $this->app->forgetInstance('redis');
            $queued = $outbox->enqueue($account, (string) Str::uuid(), $event);
            $this->assertFalse($queued['duplicate']);
            $this->assertSame('pending', DB::table('outbox_messages')->where('id', $event['id'])->value('status'));
            $this->assertSame($event['id'], $outbox->claim('worker-outage', 60, 16, 1)?->id);

            config(['database.redis.default.host' => 'redis', 'database.redis.default.port' => 6379]);
            Redis::clearResolvedInstance('redis');
            $this->app->forgetInstance('redis');
            Redis::connection()->del(RedisWakeup::KEY);
            $outbox->enqueue($account, (string) Str::uuid(), $second);
            $list = Redis::connection()->lrange(RedisWakeup::KEY, 0, -1);
            $this->assertSame([$second['id']], $list);
            $this->assertStringNotContainsString('payload', implode('', $list));
            $this->assertStringNotContainsString($account, implode('', $list));
            $this->assertSame($second['id'], app(RedisWakeup::class)->pop());
        } finally {
            config(['database.redis.default.host' => 'redis', 'database.redis.default.port' => 6379]);
            Redis::clearResolvedInstance('redis');
            $this->app->forgetInstance('redis');
            try {
                Redis::connection()->del(RedisWakeup::KEY);
            } catch (\Throwable) {
            }
            $this->clearAccount($account);
        }
    }

    public function test_scheduler_reaps_expired_leases_for_recovery_and_exhaustion(): void
    {
        $account = (string) Str::uuid();
        $outbox = app(Outbox::class);
        $recoverable = $this->event($account);
        $exhausted = $this->event($account);
        $now = $this->dbNow();
        try {
            foreach ([
                [$recoverable, 1, 3, 60],
                [$exhausted, 2, 2, 60],
            ] as [$event, $attempts, $maxAttempts, $leaseSeconds]) {
                DB::table('outbox_messages')->insert([
                    'id' => $event['id'], 'account_id' => $account, 'topic' => 'sms.result.v1',
                    'unique_key' => (string) Str::uuid(), 'payload' => SmsResultV1::toJson($event),
                    'priority' => 100, 'status' => 'leased', 'attempts' => $attempts,
                    'max_attempts' => $maxAttempts, 'available_at' => $now->toISOString(),
                    'worker_id' => 'crashed-worker', 'lease_expires_at' => $now->subSeconds($leaseSeconds)->toISOString(),
                    'fence' => 1, 'created_at' => $now->toISOString(), 'updated_at' => $now->toISOString(),
                ]);
            }
            $this->artisan('outbox:schedule', ['--once' => true, '--owner' => 'scheduler-recovery'])
                ->assertSuccessful();
            $requeued = DB::table('outbox_messages')->where('id', $recoverable['id'])->first();
            $this->assertSame('pending', $requeued->status);
            $this->assertSame('LEASE_EXPIRED', $requeued->last_error);
            $this->assertNull($requeued->worker_id);
            $this->assertNull($requeued->lease_expires_at);
            $this->assertSame(1, (int) $requeued->fence);
            $this->assertFalse(CarbonImmutable::parse($requeued->available_at)->lte($now));
            $terminal = DB::table('outbox_messages')->where('id', $exhausted['id'])->first();
            $this->assertSame('failed', $terminal->status);
            $this->assertSame('LEASE_EXHAUSTED', $terminal->last_error);
            $this->assertNull($terminal->worker_id);
            $this->assertNull($terminal->lease_expires_at);
            $this->assertNotNull($terminal->finished_at);
            DB::table('outbox_messages')->where('id', $recoverable['id'])
                ->update(['available_at' => DB::raw("clock_timestamp() - interval '1 second'")]);
            $claimed = $outbox->claim('recovery-worker', 60, 16, 0);
            $this->assertNotNull($claimed);
            $this->assertSame($recoverable['id'], $claimed->id);
            $this->assertSame(2, (int) $claimed->fence);
            $this->assertSame(2, (int) $claimed->attempts);
            $this->assertTrue($outbox->ack($claimed->id, 'recovery-worker', 2, 'DONE'));
        } finally {
            DB::table('outbox_leases')->where('name', 'scheduler')->delete();
            $this->clearAccount($account);
        }
    }

    public function test_single_scheduler_lease_expiry_and_worker_graceful_stop(): void
    {
        $account = (string) Str::uuid();
        $outbox = app(Outbox::class);
        $leases = app(SchedulerLease::class);
        $event = $this->event($account);
        try {
            DB::table('outbox_leases')->whereIn('name', ['scheduler', 'test-lease'])->delete();
            $this->assertSame(1, $leases->acquire('scheduler', 'scheduler-a', 30));
            $this->assertNull($leases->acquire('scheduler', 'scheduler-b', 30));
            $this->assertTrue($leases->renew('scheduler', 'scheduler-a', 1, 30));
            DB::table('outbox_leases')->where('name', 'scheduler')
                ->update(['expires_at' => DB::raw("clock_timestamp() - interval '1 second'")]);
            $this->assertFalse($leases->renew('scheduler', 'scheduler-a', 1, 30));
            $this->assertSame(2, $leases->acquire('scheduler', 'scheduler-b', 30));
            $this->assertFalse($leases->renew('scheduler', 'scheduler-a', 1, 30));
            $this->assertFalse($leases->release('scheduler', 'scheduler-a', 1));
            $this->assertTrue($leases->release('scheduler', 'scheduler-b', 2));

            $outbox->enqueue($account, (string) Str::uuid(), $event);
            Cache::put('outbox:stop', true, 60);
            $this->artisan('outbox:work', ['--once' => true])->assertSuccessful();
            $this->assertSame('pending', DB::table('outbox_messages')->where('id', $event['id'])->value('status'));
            Cache::forget('outbox:stop');
            $this->artisan('outbox:work', ['--once' => true, '--worker' => 'test-worker'])->assertSuccessful();
            $this->assertSame('done', DB::table('outbox_messages')->where('id', $event['id'])->value('status'));
            $this->assertSame(1, DB::table('outbox_inbox')->where('event_id', $event['id'])->count());
            $this->artisan('outbox:schedule', ['--once' => true, '--owner' => 'scheduler-test'])->assertSuccessful();
        } finally {
            Cache::forget('outbox:stop');
            DB::table('outbox_leases')->whereIn('name', ['scheduler', 'test-lease'])->delete();
            $this->clearAccount($account);
        }
    }
}
