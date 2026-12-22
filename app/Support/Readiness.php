<?php

namespace App\Support;

use Throwable;

final class Readiness
{
    public function __construct(private ReadinessDependencies $dependencies) {}

    /** @return array{postgres:bool,redis:bool} */
    public function check(): array
    {
        $attempts = max(1, min(3, (int) config('zeenet.readiness.attempts', 2)));
        $delayMicros = max(0, min(500, (int) config('zeenet.readiness.retry_delay_ms', 50))) * 1000;

        return [
            'postgres' => $this->attempt(fn (): bool => $this->dependencies->postgres(), $attempts, $delayMicros),
            'redis' => $this->attempt(fn (): bool => $this->dependencies->redis(), $attempts, $delayMicros),
        ];
    }

    private function attempt(callable $probe, int $attempts, int $delayMicros): bool
    {
        for ($attempt = 1; $attempt <= $attempts; $attempt++) {
            try {
                if ($probe() === true) {
                    return true;
                }
            } catch (Throwable) {
                // A dependency failure stays bounded and never leaks exception details.
            }
            if ($attempt < $attempts && $delayMicros > 0) {
                usleep($delayMicros);
            }
        }

        return false;
    }
}
