<?php

namespace App\Modules\Finance\Contracts;

interface WalletBalance
{
    public function availableRials(string $accountId): int;
}
