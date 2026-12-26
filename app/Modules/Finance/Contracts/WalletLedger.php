<?php

namespace App\Modules\Finance\Contracts;

interface WalletLedger
{
    /**
     * @return array{status:string, ledger_id:?string}
     */
    public function recordDeposit(string $accountId, int $amountRials, string $reference): array;
}
