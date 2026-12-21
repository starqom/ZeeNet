<?php

namespace App\Modules\SmsEngine\Contracts;

use Closure;

interface ResultInbox
{
    /** @param array<string,mixed> $event */
    public function apply(string $accountId, array $event, Closure $effect, ?Closure $verify = null): array;
}
