<?php

namespace Tests\Feature;

use App\Modules\Finance\Contracts\GiftEntitlements;
use App\Modules\Finance\Contracts\WalletBalance;
use App\Modules\Finance\Contracts\WalletLedger;
use Carbon\CarbonImmutable;
use Illuminate\Foundation\Testing\DatabaseTransactions;
use Illuminate\Support\Facades\DB;
use Tests\TestCase;

final class GiftWalletTest extends TestCase
{
    use DatabaseTransactions;
    use P3TestHelpers;

    protected function setUp(): void
    {
        parent::setUp();
        config(['zeenet.files.ZN_GIFT_FILE' => null]);
    }

    private function amountFrom(string $path, string $key): int
    {
        $data = json_decode((string) file_get_contents($path), true, 512, JSON_THROW_ON_ERROR);

        return (int) $data[$key];
    }

    private function tempJson(string $raw): string
    {
        $path = tempnam(sys_get_temp_dir(), 'zngiftbad');
        $this->assertNotFalse($path);
        file_put_contents($path, $raw);
        $this->beforeApplicationDestroyed(function () use ($path): void {
            if (is_file($path)) {
                unlink($path);
            }
        });
        config(['zeenet.files.ZN_GIFT_FILE' => $path]);

        return $path;
    }

    public function test_free_plan_gift_requires_approval_missing_config_records_without_credit_and_expires_in_seven_days(): void
    {
        $gifts = app(GiftEntitlements::class);
        $wallet = app(WalletBalance::class);
        $ledger = app(WalletLedger::class);

        $incomplete = $this->createCustomerRecord('incomplete');
        $none = $gifts->issueFreePlanGift($incomplete['account']);
        $this->assertSame('not_eligible', $none['status']);
        $this->assertFalse($none['credit_issued']);
        $this->assertSame(0, DB::table('gift_entitlements')->count());
        $this->assertSame(0, DB::table('wallet_ledger')->count());

        $missing = $this->createCustomerRecord('approved');
        $recorded = $gifts->issueFreePlanGift($missing['account']);
        $this->assertSame('configuration_missing', $recorded['status']);
        $this->assertFalse($recorded['credit_issued']);
        $this->assertIsString($recorded['entitlement_id']);
        $this->assertDatabaseHas('gift_entitlements', [
            'id' => $recorded['entitlement_id'], 'account_id' => $missing['account'],
            'kind' => 'free_plan', 'panel_key' => '', 'status' => 'configuration_missing',
        ]);
        $this->assertSame(0, DB::table('wallet_ledger')->where('account_id', $missing['account'])->count());
        $againMissing = $gifts->issueFreePlanGift($missing['account']);
        $this->assertSame('already_issued', $againMissing['status']);
        $this->assertFalse($againMissing['credit_issued']);
        $this->assertSame(1, DB::table('gift_entitlements')->where('account_id', $missing['account'])->count());
        $this->assertSame(0, $wallet->availableRials($missing['account']));

        $path = $this->setGiftConfigFile();
        $freeAmount = $this->amountFrom($path, 'free_plan');
        $approved = $this->createCustomerRecord('approved');
        $issued = $gifts->issueFreePlanGift($approved['account']);
        $this->assertSame(['status', 'entitlement_id', 'credit_issued'], array_keys($issued));
        $this->assertSame('issued', $issued['status']);
        $this->assertTrue($issued['credit_issued']);
        $this->assertSame($freeAmount, $wallet->availableRials($approved['account']));
        $entry = DB::table('wallet_ledger')->where('account_id', $approved['account'])->first();
        $this->assertSame('gift_credit', $entry->entry_type);
        $this->assertSame($freeAmount, (int) $entry->amount_rials);
        $this->assertSame($issued['entitlement_id'], $entry->source_ref);
        $entitlement = DB::table('gift_entitlements')->where('id', $issued['entitlement_id'])->first();
        $this->assertSame('issued', $entitlement->status);
        $this->assertSame(
            CarbonImmutable::parse($entitlement->issued_at)->addDays(7)->getTimestamp(),
            CarbonImmutable::parse($entitlement->expires_at)->getTimestamp()
        );
        $this->assertSame(
            CarbonImmutable::parse($entry->created_at)->addDays(7)->getTimestamp(),
            CarbonImmutable::parse($entry->expires_at)->getTimestamp()
        );

        $repeat = $gifts->issueFreePlanGift($approved['account']);
        $this->assertSame('already_issued', $repeat['status']);
        $this->assertFalse($repeat['credit_issued']);
        $this->assertSame(1, DB::table('wallet_ledger')->where('account_id', $approved['account'])->count());
        $this->assertSame($freeAmount, $wallet->availableRials($approved['account']));

        $this->travelTo(CarbonImmutable::parse($entry->expires_at)->subSecond());
        $this->assertSame($freeAmount, $wallet->availableRials($approved['account']));
        $this->travelTo(CarbonImmutable::parse($entry->expires_at));
        $this->assertSame(0, $wallet->availableRials($approved['account']));
        $this->assertSame('issued', DB::table('gift_entitlements')->where('id', $issued['entitlement_id'])->value('status'));
        $this->assertSame(1, DB::table('wallet_ledger')->where('account_id', $approved['account'])->count());

        $this->travelBack();
        $deposit = $ledger->recordDeposit($approved['account'], 50000, 'dep-1');
        $this->assertSame('recorded', $deposit['status']);
        $this->assertSame('already_recorded', $ledger->recordDeposit($approved['account'], 50000, 'dep-1')['status']);
        $this->assertSame('invalid', $ledger->recordDeposit($approved['account'], 0, 'dep-2')['status']);
        $this->assertSame('invalid', $ledger->recordDeposit($approved['account'], -10, 'dep-3')['status']);
        $this->assertSame('invalid', $ledger->recordDeposit($approved['account'], 10, '')['status']);
        $this->assertNull(DB::table('wallet_ledger')->where('source_ref', 'dep-1')->value('expires_at'));
        $this->assertSame($freeAmount + 50000, $wallet->availableRials($approved['account']));
        $this->travel(8)->days();
        $this->assertSame(50000, $wallet->availableRials($approved['account']));
        $this->assertSame(0, $wallet->availableRials((string) \Illuminate\Support\Str::uuid()));
    }

    public function test_panel_purchase_gift_once_per_panel_and_purchase_ref_conflict(): void
    {
        $gifts = app(GiftEntitlements::class);
        $wallet = app(WalletBalance::class);
        $incomplete = $this->createCustomerRecord('incomplete');
        $this->assertSame('not_eligible', $gifts->confirmPanelPurchaseGift($incomplete['account'], 'panel-a', 'ref-a')['status']);
        $this->assertSame(0, DB::table('gift_entitlements')->count());

        $path = $this->setGiftConfigFile();
        $panelAmount = $this->amountFrom($path, 'panel_purchase');
        $customer = $this->createCustomerRecord('approved');
        $account = $customer['account'];

        $this->assertSame('invalid', $gifts->confirmPanelPurchaseGift($account, '', 'ref-x')['status']);
        $this->assertSame('invalid', $gifts->confirmPanelPurchaseGift($account, 'panel-a', '')['status']);

        $first = $gifts->confirmPanelPurchaseGift($account, 'panel-a', 'purchase-1');
        $this->assertSame('issued', $first['status']);
        $this->assertTrue($first['credit_issued']);
        $this->assertSame($panelAmount, $wallet->availableRials($account));

        $retry = $gifts->confirmPanelPurchaseGift($account, 'panel-a', 'purchase-1');
        $this->assertSame('already_issued', $retry['status']);
        $this->assertFalse($retry['credit_issued']);
        $repeatPurchase = $gifts->confirmPanelPurchaseGift($account, 'panel-a', 'purchase-2');
        $this->assertSame('already_issued', $repeatPurchase['status']);
        $this->assertFalse($repeatPurchase['credit_issued']);
        $this->assertSame(1, DB::table('gift_entitlements')->where('account_id', $account)->count());
        $this->assertSame(1, DB::table('wallet_ledger')->where('account_id', $account)->count());
        $this->assertSame($panelAmount, $wallet->availableRials($account));

        $secondPanel = $gifts->confirmPanelPurchaseGift($account, 'panel-b', 'purchase-3');
        $this->assertSame('issued', $secondPanel['status']);
        $this->assertSame(2 * $panelAmount, $wallet->availableRials($account));

        $conflict = $gifts->confirmPanelPurchaseGift($account, 'panel-c', 'purchase-1');
        $this->assertSame('conflict', $conflict['status']);
        $this->assertFalse($conflict['credit_issued']);
        $this->assertSame(2, DB::table('gift_entitlements')->where('account_id', $account)->count());
        $this->assertSame(2, DB::table('wallet_ledger')->where('account_id', $account)->count());

        config(['zeenet.files.ZN_GIFT_FILE' => null]);
        $noConfig = $this->createCustomerRecord('approved');
        $missing = $gifts->confirmPanelPurchaseGift($noConfig['account'], 'panel-a', 'purchase-9');
        $this->assertSame('configuration_missing', $missing['status']);
        $this->assertFalse($missing['credit_issued']);
        $this->assertSame(0, DB::table('wallet_ledger')->where('account_id', $noConfig['account'])->count());
        $this->assertSame('already_issued', $gifts->confirmPanelPurchaseGift($noConfig['account'], 'panel-a', 'purchase-9')['status']);
    }

    public function test_disabled_accounts_config_fail_closed_and_invalid_configuration(): void
    {
        $gifts = app(GiftEntitlements::class);
        $wallet = app(WalletBalance::class);
        $ledger = app(WalletLedger::class);
        $this->setGiftConfigFile();
        $customer = $this->createCustomerRecord('approved');
        $account = $customer['account'];
        $this->assertSame('recorded', $ledger->recordDeposit($account, 12345, 'dep-before-disable')['status']);
        DB::table('accounts')->where('id', $account)->update(['disabled_at' => now()]);
        $this->assertSame(0, $wallet->availableRials($account));
        $this->assertSame('disabled', $gifts->issueFreePlanGift($account)['status']);
        $this->assertSame('disabled', $gifts->confirmPanelPurchaseGift($account, 'panel-a', 'ref-disabled')['status']);
        $this->assertSame('disabled', $ledger->recordDeposit($account, 100, 'dep-disabled')['status']);
        $this->assertSame(0, DB::table('gift_entitlements')->where('account_id', $account)->count());
        $this->assertSame(0, DB::table('wallet_ledger')->where('account_id', $account)->where('source_ref', 'dep-disabled')->count());
        DB::table('accounts')->where('id', $account)->update(['disabled_at' => null]);
        $this->assertSame(12345, $wallet->availableRials($account));

        $this->tempJson('{not valid json');
        $badJson = $this->createCustomerRecord('approved');
        $this->assertSame('configuration_missing', $gifts->issueFreePlanGift($badJson['account'])['status']);
        $this->assertSame(0, DB::table('wallet_ledger')->where('account_id', $badJson['account'])->count());

        $this->tempJson(json_encode(['free_plan' => 0, 'panel_purchase' => -5], JSON_THROW_ON_ERROR));
        $badValues = $this->createCustomerRecord('approved');
        $this->assertSame('configuration_missing', $gifts->issueFreePlanGift($badValues['account'])['status']);
        $this->assertSame(0, DB::table('wallet_ledger')->where('account_id', $badValues['account'])->count());

        config(['zeenet.files.ZN_GIFT_FILE' => sys_get_temp_dir().DIRECTORY_SEPARATOR.'missing-gift-'.bin2hex(random_bytes(6)).'.json']);
        $missingFile = $this->createCustomerRecord('approved');
        $this->assertSame('configuration_missing', $gifts->confirmPanelPurchaseGift($missingFile['account'], 'panel-z', 'ref-z')['status']);
        $this->assertSame(0, DB::table('wallet_ledger')->where('account_id', $missingFile['account'])->count());
    }
}
