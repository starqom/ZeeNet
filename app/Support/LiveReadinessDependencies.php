<?php

namespace App\Support;

use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Redis;
use Throwable;

final class LiveReadinessDependencies implements ReadinessDependencies
{
    public function postgres(): bool
    {
        try {
            return (int) DB::scalar('select 1') === 1;
        } catch (Throwable) {
            return false;
        }
    }

    public function redis(): bool
    {
        try {
            return in_array(Redis::connection()->ping(), [true, 'PONG', '+PONG'], true);
        } catch (Throwable) {
            return false;
        }
    }
}
