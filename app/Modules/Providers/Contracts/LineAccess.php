<?php

namespace App\Modules\Providers\Contracts;

interface LineAccess
{
    public function canSend(string $accountId, string $lineId): bool;
}
