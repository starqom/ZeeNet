<?php

namespace Tests\Feature;

use App\Support\ReadinessDependencies;
use Tests\TestCase;

final class ReadinessPolicyTest extends TestCase
{
    public function test_readiness_retries_transient_failure_within_bounded_attempts(): void
    {
        config(['zeenet.readiness.attempts' => 2, 'zeenet.readiness.retry_delay_ms' => 0]);
        $dependencies = new class implements ReadinessDependencies
        {
            public int $postgres = 0;
            public int $redis = 0;

            public function postgres(): bool
            {
                return ++$this->postgres >= 2;
            }

            public function redis(): bool
            {
                $this->redis++;

                return true;
            }
        };
        $this->app->instance(ReadinessDependencies::class, $dependencies);

        $this->getJson('/api/v1/ready')->assertOk()->assertExactJson([
            'postgres' => true, 'redis' => true, 'status' => 'ready',
        ]);
        $this->assertSame(2, $dependencies->postgres);
        $this->assertSame(1, $dependencies->redis);
    }

    public function test_readiness_fails_closed_after_clamped_bounded_attempts(): void
    {
        config(['zeenet.readiness.attempts' => 99, 'zeenet.readiness.retry_delay_ms' => 0]);
        $dependencies = new class implements ReadinessDependencies
        {
            public int $postgres = 0;
            public int $redis = 0;

            public function postgres(): bool
            {
                $this->postgres++;
                throw new \RuntimeException('dependency detail must not leak');
            }

            public function redis(): bool
            {
                $this->redis++;

                return false;
            }
        };
        $this->app->instance(ReadinessDependencies::class, $dependencies);

        $this->getJson('/api/v1/ready')->assertStatus(503)->assertExactJson([
            'postgres' => false, 'redis' => false, 'status' => 'unavailable',
        ]);
        $this->getJson('/api/v1/health')->assertOk()->assertExactJson(['status' => 'ok']);
        $this->assertSame(3, $dependencies->postgres);
        $this->assertSame(3, $dependencies->redis);
    }

    public function test_database_and_redis_timeout_bounds_are_configured(): void
    {
        $pgsql = config('database.connections.pgsql');
        $this->assertSame(2000, $pgsql['server_options']['statement_timeout']);
        $this->assertSame(1000, $pgsql['server_options']['lock_timeout']);
        $this->assertSame(2.0, config('database.redis.default.timeout'));
        $this->assertSame(2.0, config('database.redis.default.read_timeout'));
        $this->assertSame(0, config('database.redis.default.max_retries'));
    }
}
