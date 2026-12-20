<?php

namespace App\Http\Controllers;

use App\Support\Readiness;
use Illuminate\Http\JsonResponse;
use Illuminate\Support\Carbon;
use Illuminate\Support\Facades\DB;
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

    public function ready(Readiness $probe): JsonResponse
    {
        $checks = $probe->check();
        $ready = $checks['postgres'] && $checks['redis'];

        return response()->json([
            'status' => $ready ? 'ready' : 'unavailable',
            ...$checks,
        ], $ready ? 200 : 503, ['Cache-Control' => 'no-store']);
    }

    public function dashboard(Readiness $probe): JsonResponse
    {
        abort_unless(app()->environment('local', 'testing'), 404);
        $headers = ['Cache-Control' => 'no-store'];
        $checks = $probe->check();
        if (!$checks['postgres']) {
            return response()->json(['status' => 'unavailable'], 503, $headers);
        }

        try {
            $observations = DB::table('readiness_observations')
                ->where('minute', '>', intdiv(now()->timestamp, 60) - 1440)
                ->orderByDesc('minute')->limit(24)
                ->get(['observed_at', 'postgres', 'redis', 'latency_ms'])
                ->map(fn (object $row) => [
                    'observed_at' => Carbon::parse($row->observed_at)->toISOString(),
                    'postgres' => $row->postgres,
                    'redis' => $row->redis,
                    'latency_ms' => (int) $row->latency_ms,
                ]);
        } catch (Throwable) {
            return response()->json(['status' => 'unavailable'], 503, $headers);
        }

        return response()->json([
            'revision' => config('app.revision'),
            'observed_at' => now()->toISOString(),
            ...$checks,
            'observations' => $observations,
        ], 200, $headers);
    }
}
