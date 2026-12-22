<?php

namespace App\Providers;

use App\Modules\Accounts\Contracts\AccountDirectory;
use App\Modules\Accounts\DatabaseAccountDirectory;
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
