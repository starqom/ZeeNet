<?php

namespace App\Modules\SmsEngine\Contracts;

interface ResultOutbox
{
    /** @param array<string,mixed> $event */
    public function enqueue(string $accountId, string $uniqueKey, array $event, int $priority = 100, int $maxAttempts = 5, ?\Carbon\CarbonImmutable $availableAt = null): array;

    public function claim(string $workerId, int $leaseSeconds = 60, ?int $capacity = null, ?int $reservedUrgent = null): ?object;

    public function renew(string $id, string $workerId, int $fence, int $leaseSeconds = 60): bool;

    public function ack(string $id, string $workerId, int $fence, string $outcome = 'DONE'): bool;

    public function fail(string $id, string $workerId, int $fence, string $errorCode = 'WORKER_ERROR'): bool;

    public function quarantine(string $id, string $workerId, int $fence, string $errorCode = 'INVALID_RESULT'): bool;

    public function reapExpired(): array;

    public function pressure(): array;

    public function find(string $id): ?object;
}
