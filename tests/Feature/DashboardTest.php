<?php

namespace Tests\Feature;

use Illuminate\Foundation\Testing\DatabaseTransactions;
use Illuminate\Support\Facades\DB;
use Tests\TestCase;

final class DashboardTest extends TestCase
{
    use DatabaseTransactions;

    public function test_empty_read_does_not_create_samples_and_concurrent_minute_is_unique(): void
    {
        $this->assertTrue(app()->environment('testing'));
        $this->freezeTime();
        $observations = DB::table('readiness_observations');
        $observations->delete();
        $this->getJson('/api/v1/dashboard')->assertOk()->assertExactJson([
            'revision' => config('app.revision'),
            'observed_at' => now()->toISOString(),
            'postgres' => true,
            'redis' => true,
            'observations' => [],
        ]);
        $this->assertSame(0, $observations->count());
        $this->artisan('dashboard:observe')->assertSuccessful();
        $this->artisan('dashboard:observe')->assertSuccessful();
        $this->assertSame(1, $observations->count());
        $this->travel(1)->minute();
        $this->artisan('dashboard:observe')->assertSuccessful();
        $this->getJson('/api/v1/dashboard')->assertOk()
            ->assertJsonCount(2, 'observations')
            ->assertJsonPath('observations.0.observed_at', now()->toISOString())
            ->assertJsonPath('observations.0.postgres', true)
            ->assertJsonPath('observations.0.redis', true)
            ->assertJsonPath('observations.0.latency_ms', fn ($value) => is_int($value) && $value >= 0);
        $this->travel(1)->day();
        $this->artisan('dashboard:observe')->assertSuccessful();
        $this->assertSame(1, $observations->count());
    }

    public function test_dashboard_and_collection_are_unavailable_outside_development(): void
    {
        $this->app->detectEnvironment(fn () => 'production');
        $this->getJson('/api/v1/dashboard')->assertNotFound();
        $this->artisan('dashboard:observe')->assertFailed();
    }
}
