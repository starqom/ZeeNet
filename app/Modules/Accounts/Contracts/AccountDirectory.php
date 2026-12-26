<?php

namespace App\Modules\Accounts\Contracts;

interface AccountDirectory
{
    public function isActive(string $accountId): bool;

    /**
     * Lock the account row for the current transaction and report its state.
     * Returns null when the account does not exist.
     *
     * @return 'active'|'disabled'|null
     */
    public function lockStatus(string $accountId): ?string;
}
