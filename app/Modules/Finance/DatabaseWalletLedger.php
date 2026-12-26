<?php

namespace App\Modules\Finance;

use App\Modules\Accounts\Contracts\AccountDirectory;
use App\Modules\Finance\Contracts\WalletLedger;
use Carbon\CarbonImmutable;
use Illuminate\Support\Facades\DB;

final class DatabaseWalletLedger implements WalletLedger
{
    public function __construct(private AccountDirectory $accounts) {}

    /**
     * @return array{status:string, ledger_id:?string}
     */
    public function recordDeposit(string $accountId, int $amountRials, string $reference): array
    {
        $reference = trim($reference);
        if ($amountRials <= 0 || $reference === '' || mb_strlen($reference) > 128) {
            return ['status' => 'invalid', 'ledger_id' => null];
        }

        return DB::transaction(function () use ($accountId, $amountRials, $reference): array {
            if ($this->accounts->lockStatus($accountId) !== 'active') {
                return ['status' => 'disabled', 'ledger_id' => null];
            }
            $existing = DB::table('wallet_ledger')
                ->where('account_id', $accountId)
                ->where('entry_type', 'deposit')
                ->where('source_ref', $reference)
                ->first();
            if ($existing) {
                return ['status' => 'already_recorded', 'ledger_id' => (string) $existing->id];
            }
            $id = DB::table('wallet_ledger')->insertGetId([
                'account_id' => $accountId,
                'entry_type' => 'deposit',
                'source_kind' => null,
                'source_ref' => $reference,
                'amount_rials' => $amountRials,
                'expires_at' => null,
                'created_at' => CarbonImmutable::now('UTC'),
            ]);

            return ['status' => 'recorded', 'ledger_id' => (string) $id];
        });
    }
}
