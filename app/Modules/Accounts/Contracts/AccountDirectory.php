<?php

namespace App\Modules\Accounts\Contracts;

interface AccountDirectory
{
    public function isActive(string $accountId): bool;
}
