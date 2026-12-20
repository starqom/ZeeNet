<?php

namespace Tests\Feature;

use Illuminate\Support\Facades\Cache;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Redis;
use Illuminate\Support\Str;
use Tests\TestCase;

final class SystemApiTest extends TestCase
{
    public function test_live_endpoints_and_method_restrictions(): void
    {
        $this->getJson('/api/v1/health')->assertOk()->assertExactJson(['status' => 'ok']);
        $this->getJson('/api/v1/version')->assertOk()->assertExactJson([
            'api' => 'v1', 'revision' => config('app.revision'),
        ]);
        $this->postJson('/api/v1/health')->assertStatus(405);
        $this->getJson('/api/v1/missing')->assertNotFound();
    }

    public function test_real_connections_and_cache_round_trip(): void
    {
        $this->assertSame('pgsql', DB::connection()->getDriverName());
        $this->getJson('/api/v1/ready')->assertOk()->assertExactJson([
            'postgres' => true, 'redis' => true, 'status' => 'ready',
        ]);
        $key = 'test:'.Str::uuid();
        $this->assertTrue(Cache::put($key, 'verified', 30));
        $this->assertSame('verified', Cache::pull($key));
        $this->assertNull(Cache::get($key));
    }

    public function test_failed_postgres_connection_does_not_expose_errors_or_break_liveness(): void
    {
        config(['database.connections.pgsql.host' => '127.0.0.1', 'database.connections.pgsql.port' => 1]);
        DB::purge('pgsql');
        $this->getJson('/api/v1/dashboard')->assertStatus(503)->assertExactJson(['status' => 'unavailable']);
        $this->getJson('/api/v1/ready')->assertStatus(503)->assertExactJson([
            'postgres' => false, 'redis' => true, 'status' => 'unavailable',
        ]);
        $this->getJson('/api/v1/health')->assertOk();
    }

    public function test_failed_redis_connection_does_not_expose_errors_or_break_liveness(): void
    {
        config(['database.redis.default.host' => '127.0.0.1', 'database.redis.default.port' => 1]);
        Redis::clearResolvedInstance('redis');
        $this->app->forgetInstance('redis');
        $this->getJson('/api/v1/dashboard')->assertOk()->assertJsonPath('redis', false);
        $this->getJson('/api/v1/ready')->assertStatus(503)->assertExactJson([
            'postgres' => true, 'redis' => false, 'status' => 'unavailable',
        ]);
        $this->getJson('/api/v1/health')->assertOk();
    }
}
