<?php

namespace App\Modules\Finance\Contracts;

interface GiftEntitlements
{
    /**
     * @return array{status:string, entitlement_id:?string, credit_issued:bool}
     */
    public function issueFreePlanGift(string $accountId): array;

    /**
     * @return array{status:string, entitlement_id:?string, credit_issued:bool}
     */
    public function confirmPanelPurchaseGift(string $accountId, string $panelId, string $purchaseRef): array;
}
