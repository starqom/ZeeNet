<?php

namespace App\Providers;

use App\Modules\Accounts\Contracts\AccountDirectory;
use App\Modules\Accounts\Contracts\AdminDirectory;
use App\Modules\Accounts\Contracts\IdentityDirectory;
use App\Modules\Accounts\Contracts\MobileNumber;
use App\Modules\Accounts\DatabaseAccountDirectory;
use App\Modules\Accounts\DatabaseAdminDirectory;
use App\Modules\Accounts\DatabaseIdentityDirectory;
use App\Modules\Accounts\MobileNumbers;
use App\Modules\Contacts\ContactBook;
use App\Modules\Contacts\Contracts\RecipientSource;
use App\Modules\Finance\Contracts\GiftEntitlements;
use App\Modules\Finance\Contracts\WalletBalance;
use App\Modules\Finance\Contracts\WalletLedger;
use App\Modules\Finance\DatabaseGiftEntitlements;
use App\Modules\Finance\DatabaseWalletBalance;
use App\Modules\Finance\DatabaseWalletLedger;
use App\Modules\SmsEngine\Contracts\ResultCodec;
use App\Modules\SmsEngine\Contracts\ResultInbox;
use App\Modules\SmsEngine\Contracts\ResultOutbox;
use App\Modules\SmsEngine\Contracts\SchedulerLeaseStore;
use App\Modules\SmsEngine\Contracts\WakeupSignal;
use App\Modules\SmsEngine\Inbox;
use App\Modules\SmsEngine\Outbox;
use App\Modules\SmsEngine\RedisWakeup;
use App\Modules\SmsEngine\SchedulerLease;
use App\Modules\SmsEngine\SmsResultCodec;
use App\Support\LiveReadinessDependencies;
use App\Support\ReadinessDependencies;
use Illuminate\Support\ServiceProvider;

class AppServiceProvider extends ServiceProvider
{
    /**
     * Register any application services.
     */
    public function register(): void
    {
        $this->app->bind(AccountDirectory::class, DatabaseAccountDirectory::class);
        $this->app->bind(AdminDirectory::class, DatabaseAdminDirectory::class);
        $this->app->bind(IdentityDirectory::class, DatabaseIdentityDirectory::class);
        $this->app->bind(MobileNumber::class, MobileNumbers::class);
        $this->app->bind(RecipientSource::class, ContactBook::class);
        $this->app->bind(GiftEntitlements::class, DatabaseGiftEntitlements::class);
        $this->app->bind(WalletBalance::class, DatabaseWalletBalance::class);
        $this->app->bind(WalletLedger::class, DatabaseWalletLedger::class);
        $this->app->bind(ResultOutbox::class, Outbox::class);
        $this->app->bind(ResultInbox::class, Inbox::class);
        $this->app->bind(WakeupSignal::class, RedisWakeup::class);
        $this->app->bind(SchedulerLeaseStore::class, SchedulerLease::class);
        $this->app->bind(ResultCodec::class, SmsResultCodec::class);
        $this->app->bind(ReadinessDependencies::class, LiveReadinessDependencies::class);
    }

    /**
     * Bootstrap any application services.
     */
    public function boot(): void
    {
        if ($this->app->runningInConsole()) {
            foreach (glob(app_path('Modules/*/Migrations'), GLOB_ONLYDIR) ?: [] as $path) {
                $this->loadMigrationsFrom($path);
            }
        }
    }
}
