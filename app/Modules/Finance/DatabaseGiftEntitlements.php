<?php

namespace App\Modules\Finance;

use App\Modules\Accounts\Contracts\AccountDirectory;
use App\Modules\Accounts\Contracts\IdentityDirectory;
use App\Modules\Finance\Contracts\GiftEntitlements;
use Carbon\CarbonImmutable;
use Illuminate\Database\QueryException;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Str;

final class DatabaseGiftEntitlements implements GiftEntitlements
{
    public function __construct(
        private AccountDirectory $accounts,
        private IdentityDirectory $identity,
        private GiftConfig $config,
    ) {}

    /**
     * @return array{status:string, entitlement_id:?string, credit_issued:bool}
     */
    private function result(string $status, ?string $entitlementId = null, bool $creditIssued = false): array
    {
        return [
            'status' => $status,
            'entitlement_id' => $entitlementId,
            'credit_issued' => $creditIssued,
        ];
    }

    /**
     * @return array{status:string, entitlement_id:?string, credit_issued:bool}
     */
    public function issueFreePlanGift(string $accountId): array
    {
        return DB::transaction(function () use ($accountId): array {
            if ($this->accounts->lockStatus($accountId) !== 'active') {
                return $this->result('disabled');
            }
            if (! $this->identity->isApproved($accountId)) {
                return $this->result('not_eligible');
            }
            $existing = DB::table('gift_entitlements')
                ->where('account_id', $accountId)
                ->where('kind', 'free_plan')
                ->where('panel_key', '')
                ->first();
            if ($existing) {
                return $this->result('already_issued', (string) $existing->id, false);
            }

            $id = (string) Str::uuid();
            $now = CarbonImmutable::now('UTC');
            $amount = $this->config->amount('free_plan');
            if ($amount === null) {
                DB::table('gift_entitlements')->insert([
                    'id' => $id,
                    'account_id' => $accountId,
                    'kind' => 'free_plan',
                    'panel_key' => '',
                    'purchase_ref' => null,
                    'status' => 'configuration_missing',
                    'issued_at' => $now,
                    'expires_at' => null,
                ]);

                return $this->result('configuration_missing', $id, false);
            }

            $expires = $now->addDays(7);
            DB::table('gift_entitlements')->insert([
                'id' => $id,
                'account_id' => $accountId,
                'kind' => 'free_plan',
                'panel_key' => '',
                'purchase_ref' => null,
                'status' => 'issued',
                'issued_at' => $now,
                'expires_at' => $expires,
            ]);
            DB::table('wallet_ledger')->insert([
                'account_id' => $accountId,
                'entry_type' => 'gift_credit',
                'source_kind' => 'free_plan',
                'source_ref' => $id,
                'amount_rials' => $amount,
                'expires_at' => $expires,
                'created_at' => $now,
            ]);

            return $this->result('issued', $id, true);
        });
    }

    /**
     * @return array{status:string, entitlement_id:?string, credit_issued:bool}
     */
    public function confirmPanelPurchaseGift(string $accountId, string $panelId, string $purchaseRef): array
    {
        $panelId = trim($panelId);
        $purchaseRef = trim($purchaseRef);
        if ($panelId === '' || mb_strlen($panelId) > 64
            || $purchaseRef === '' || mb_strlen($purchaseRef) > 128) {
            return $this->result('invalid');
        }

        try {
            return DB::transaction(function () use ($accountId, $panelId, $purchaseRef): array {
                if ($this->accounts->lockStatus($accountId) !== 'active') {
                    return $this->result('disabled');
                }
                if (! $this->identity->isApproved($accountId)) {
                    return $this->result('not_eligible');
                }
                $existing = DB::table('gift_entitlements')
                    ->where('account_id', $accountId)
                    ->where('kind', 'panel_purchase')
                    ->where('panel_key', $panelId)
                    ->first();
                if ($existing) {
                    return $this->result('already_issued', (string) $existing->id, false);
                }
                $usedRef = DB::table('gift_entitlements')
                    ->where('purchase_ref', $purchaseRef)
                    ->exists();
                if ($usedRef) {
                    return $this->result('conflict');
                }

                $id = (string) Str::uuid();
                $now = CarbonImmutable::now('UTC');
                $amount = $this->config->amount('panel_purchase');
                if ($amount === null) {
                    DB::table('gift_entitlements')->insert([
                        'id' => $id,
                        'account_id' => $accountId,
                        'kind' => 'panel_purchase',
                        'panel_key' => $panelId,
                        'purchase_ref' => $purchaseRef,
                        'status' => 'configuration_missing',
                        'issued_at' => $now,
                        'expires_at' => null,
                    ]);

                    return $this->result('configuration_missing', $id, false);
                }

                $expires = $now->addDays(7);
                DB::table('gift_entitlements')->insert([
                    'id' => $id,
                    'account_id' => $accountId,
                    'kind' => 'panel_purchase',
                    'panel_key' => $panelId,
                    'purchase_ref' => $purchaseRef,
                    'status' => 'issued',
                    'issued_at' => $now,
                    'expires_at' => $expires,
                ]);
                DB::table('wallet_ledger')->insert([
                    'account_id' => $accountId,
                    'entry_type' => 'gift_credit',
                    'source_kind' => 'panel_purchase',
                    'source_ref' => $id,
                    'amount_rials' => $amount,
                    'expires_at' => $expires,
                    'created_at' => $now,
                ]);

                return $this->result('issued', $id, true);
            });
        } catch (QueryException $exception) {
            if ((string) $exception->getCode() === '23505') {
                return $this->result('conflict');
            }
            throw $exception;
        }
    }
}
