<?php

namespace App\Support;

use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Redis;
use Throwable;

final class Readiness
{
    /** @return array{postgres:bool,redis:bool} */
    public function check(): array
    {
        try {
            $postgres = (int) DB::scalar('select 1') === 1;
        } catch (Throwable) {
            $postgres = false;
        }

        try {
            $redis = in_array(Redis::connection()->ping(), [true, 'PONG', '+PONG'], true);
        } catch (Throwable) {
            $redis = false;
        }

        return compact('postgres', 'redis');
    }
}
