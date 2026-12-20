<?php

namespace App\Console\Commands;

use App\Support\Readiness;
use Illuminate\Console\Command;
use Illuminate\Support\Facades\DB;
use Throwable;

final class ObserveDashboard extends Command
{
    protected $signature = 'dashboard:observe';
    protected $description = 'Record at most one local readiness observation per UTC minute';

    public function handle(Readiness $probe): int
    {
        if (!app()->environment('local', 'testing')) {
            return self::FAILURE;
        }

        $start = hrtime(true);
        $checks = $probe->check();
        $latency = (int) ceil((hrtime(true) - $start) / 1_000_000);
        if (!$checks['postgres']) {
            $this->error('Observation storage unavailable.');

            return self::FAILURE;
        }

        $time = now();
        $minute = intdiv($time->timestamp, 60);
        try {
            // The minute primary key prevents duplicate writes from overlapping collectors.
            $written = DB::table('readiness_observations')->insertOrIgnore([
                'minute' => $minute,
                'observed_at' => $time->toISOString(),
                'latency_ms' => $latency,
                ...$checks,
            ]);
            if ($written) {
                DB::table('readiness_observations')->where('minute', '<=', $minute - 1440)->delete();
            }
        } catch (Throwable) {
            $this->error('Cannot record observation.');

            return self::FAILURE;
        }

        $this->info($written ? 'Observation recorded.' : 'Minute already recorded.');

        return self::SUCCESS;
    }
}
