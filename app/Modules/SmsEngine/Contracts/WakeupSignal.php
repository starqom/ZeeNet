<?php

namespace App\Modules\SmsEngine\Contracts;

interface WakeupSignal
{
    public function notify(string $eventId): bool;

    public function pop(): ?string;

    public function pending(): int;
}
