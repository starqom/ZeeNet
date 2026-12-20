<?php

namespace App\Http\Controllers;

use Illuminate\Http\JsonResponse;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Redis;
use Throwable;

final class SystemController
{
    public function health(): JsonResponse
    {
        return response()->json(['status' => 'ok'], 200, ['Cache-Control' => 'no-store']);
    }

    public function version(): JsonResponse
    {
        return response()->json([
            'api' => 'v1',
            'revision' => config('app.revision'),
        ], 200, ['Cache-Control' => 'no-store']);
    }

    public function ready(): JsonResponse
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

        $ready = $postgres && $redis;

        return response()->json([
            'status' => $ready ? 'ready' : 'unavailable',
            'postgres' => $postgres,
            'redis' => $redis,
        ], $ready ? 200 : 503, ['Cache-Control' => 'no-store']);
    }
}
