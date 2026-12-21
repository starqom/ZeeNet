<?php

namespace App\Console\Commands;

use App\Modules\SmsEngine\Contracts\ResultOutbox;
use App\Modules\SmsEngine\Contracts\SchedulerLeaseStore;
use Illuminate\Console\Command;
use Illuminate\Support\Facades\Cache;
use Throwable;

final class OutboxSchedule extends Command
{
    protected $signature = 'outbox:schedule
        {--once : Run one recovery tick}
        {--loop : Keep running maintenance ticks until stopped}
        {--owner= : Scheduler owner identity}
        {--lease=30 : Scheduler lease seconds}';

    protected $description = 'Run single-lease outbox timeout recovery and maintenance';

    public function handle(ResultOutbox $outbox, SchedulerLeaseStore $leases): int
    {
        $once = (bool) $this->option('once');
        $loop = (bool) $this->option('loop') && ! $once;
        $owner = (string) ($this->option('owner') ?: 'scheduler-'.bin2hex(random_bytes(4)));
        if (! preg_match('/\A[a-zA-Z0-9_.:-]{1,64}\z/', $owner)) {
            $this->error('Invalid scheduler identity.');

            return self::FAILURE;
        }
        $seconds = max(1, (int) $this->option('lease'));
        $stop = false;
        if (function_exists('pcntl_async_signals') && function_exists('pcntl_signal')) {
            pcntl_async_signals(true);
            $handler = function () use (&$stop): void {
                $stop = true;
            };
            pcntl_signal(SIGTERM, $handler);
            pcntl_signal(SIGINT, $handler);
        }
        $fence = null;
        try {
            do {
                if ($stop || $this->stopRequested()) {
                    break;
                }
                $fence = $leases->acquire('scheduler', $owner, $seconds);
                if ($fence === null) {
                    if (! $loop) {
                        $this->info('Scheduler lease held by another owner.');

                        return self::SUCCESS;
                    }
                    usleep(1_000_000);
                    continue;
                }
                try {
                    $result = $outbox->reapExpired();
                    $this->info('ScheduledTick requeued='.$result['requeued'].' failed='.$result['failed']);
                } catch (Throwable) {
                    $this->error('Scheduler tick failed.');

                    return self::FAILURE;
                }
                if (! $loop) {
                    return self::SUCCESS;
                }
                if (! $leases->renew('scheduler', $owner, $fence, $seconds)) {
                    $fence = null;
                    $this->warn('Scheduler lease lost.');

                    return self::SUCCESS;
                }
                usleep(1_000_000);
            } while (true);
        } finally {
            if ($fence !== null) {
                $leases->release('scheduler', $owner, $fence);
            }
        }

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
