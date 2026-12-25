<?php

namespace App\Modules\Accounts\Contracts;

interface IdentityDirectory
{
    public function isApproved(string $accountId): bool;

    public function status(string $accountId): ?string;
}
