<?php

namespace App\Modules\Finance;

use App\Modules\Accounts\Contracts\AccountDirectory;
use App\Modules\Finance\Contracts\WalletBalance;
use Carbon\CarbonImmutable;
use Illuminate\Support\Facades\DB;

final class DatabaseWalletBalance implements WalletBalance
{
    public function __construct(private AccountDirectory $accounts) {}

    public function availableRials(string $accountId): int
    {
        if (! $this->accounts->isActive($accountId)) {
            return 0;
        }
        $now = CarbonImmutable::now('UTC');
        $sum = DB::table('wallet_ledger')
            ->where('account_id', $accountId)
            ->where(function ($query) use ($now): void {
                $query->whereNull('expires_at')->orWhere('expires_at', '>', $now);
            })
            ->sum('amount_rials');

        return (int) ($sum ?? 0);
    }
}
