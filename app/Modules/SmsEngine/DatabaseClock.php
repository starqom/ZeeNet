<?php

namespace App\Modules\SmsEngine;

use Carbon\CarbonImmutable;
use Illuminate\Support\Facades\DB;

/** Authoritative time for engine leases, fences and backoff is PostgreSQL. */
final class DatabaseClock
{
    public function now(): CarbonImmutable
    {
        $row = DB::selectOne('SELECT clock_timestamp() AS now');

        return CarbonImmutable::parse((string) $row->now)->utc();
    }
}
