<?php

namespace App\Modules\SmsEngine\Contracts;

interface SchedulerLeaseStore
{
    public function acquire(string $name, string $ownerId, int $seconds = 30): ?int;

    public function renew(string $name, string $ownerId, int $fence, int $seconds = 30): bool;

    public function release(string $name, string $ownerId, int $fence): bool;
}
