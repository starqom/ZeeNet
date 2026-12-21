<?php

namespace App\Console\Commands;

use App\Modules\SmsEngine\Contracts\ResultCodec;
use App\Modules\SmsEngine\Contracts\ResultInbox;
use App\Modules\SmsEngine\Contracts\ResultOutbox;
use App\Modules\SmsEngine\Contracts\WakeupSignal;
use App\Modules\SmsEngine\SmsContractException;
use Illuminate\Console\Command;
use Illuminate\Support\Facades\Cache;
use Throwable;

final class OutboxWork extends Command
{
    protected $signature = 'outbox:work
        {--once : Process at most one due message}
        {--max-jobs=100 : Maximum messages before a graceful exit}
        {--lease=60 : Lease duration in seconds}
        {--worker= : Worker identity (defaults to a random local id)}
        {--stop-when-empty : Exit when no due message is available}';

    protected $description = 'Claim and process durable PostgreSQL outbox messages with fenced leases';

    public function handle(ResultOutbox $outbox, ResultInbox $inbox, WakeupSignal $wakeup, ResultCodec $codec): int
    {
        $once = (bool) $this->option('once');
        $maxJobs = max(1, (int) $this->option('max-jobs'));
        $lease = max(1, (int) $this->option('lease'));
        $worker = (string) ($this->option('worker') ?: 'worker-'.bin2hex(random_bytes(4)));
        if (! preg_match('/\A[a-zA-Z0-9_.:-]{1,64}\z/', $worker)) {
            $this->error('Invalid worker identity.');

            return self::FAILURE;
        }
        $stop = false;
        if (function_exists('pcntl_async_signals') && function_exists('pcntl_signal')) {
            pcntl_async_signals(true);
            $handler = function () use (&$stop): void {
                $stop = true;
            };
            pcntl_signal(SIGTERM, $handler);
            pcntl_signal(SIGINT, $handler);
        }

        $processed = 0;
        while (! $stop) {
            if ($this->stopRequested()) {
                break;
            }
            $row = null;
            try {
                $row = $outbox->claim($worker, $lease);
            } catch (Throwable) {
                $this->error('Outbox claim failed.');

                return self::FAILURE;
            }
            if (! $row) {
                if ($once || $this->option('stop-when-empty')) {
                    $this->info('No due message.');

                    return self::SUCCESS;
                }
                $wakeup->pop();
                usleep((int) max(0.05, (float) config('outbox.poll_seconds', 1.0) * 1_000_000));
                continue;
            }

            $fence = (int) $row->fence;
            try {
                $event = $codec->fromJson((string) $row->payload);
                $verify = static function (array $event) use ($row, $fence): bool {
                    return $event['account_id'] === (string) $row->account_id
                        && $event['id'] === (string) $row->id
                        && $event['type'] === (string) $row->topic
                        && $event['correlation_id'] === (string) $row->correlation_id
                        && $event['payload']['occurrence_id'] === (string) $row->occurrence_id
                        && $event['payload']['attempt_id'] === (string) $row->attempt_id
                        && $event['payload']['idempotency_key'] === (string) $row->idempotency_key
                        && (int) $event['payload']['fence'] >= 1
                        && (int) $event['payload']['fence'] <= $fence;
                };
                $inbox->apply((string) $row->account_id, $event, static function (array $event): void {
                    // The inbox row is the durable consumer effect for sms.result.v1.
                    // Business projections attach here in future bounded phases.
                }, $verify);
                $outcome = $event['payload']['outcome'] === 'UNKNOWN' ? 'UNKNOWN' : 'DONE';
                $acknowledged = $outbox->ack((string) $row->id, $worker, $fence, $outcome);
                if (! $acknowledged) {
                    $this->warn('Lease was superseded before acknowledgement.');
                }
            } catch (SmsContractException) {
                // Contract/schema/state mismatch is terminal quarantine; never
                // retried or auto-resent because the event is not trustworthy.
                $outbox->quarantine((string) $row->id, $worker, $fence, 'INVALID_RESULT');
            } catch (Throwable) {
                $outbox->fail((string) $row->id, $worker, $fence, 'WORKER_ERROR');
            }
            $processed++;
            if ($once || $processed >= $maxJobs) {
                break;
            }
        }
        $this->info('Worker exited after '.$processed.' message(s).');

        return self::SUCCESS;
    }

    private function stopRequested(): bool
    {
        try {
            return Cache::has('outbox:stop');
        } catch (Throwable) {
            return false;
        }
    }
}
