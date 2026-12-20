<?php

namespace App\Providers;

use App\Modules\Accounts\Contracts\AccountDirectory;
use App\Modules\Accounts\DatabaseAccountDirectory;
use Illuminate\Support\ServiceProvider;

class AppServiceProvider extends ServiceProvider
{
    /**
     * Register any application services.
     */
    public function register(): void
    {
        $this->app->bind(AccountDirectory::class, DatabaseAccountDirectory::class);
    }

    /**
     * Bootstrap any application services.
     */
    public function boot(): void
    {
        foreach (glob(app_path('Modules/*/Migrations'), GLOB_ONLYDIR) ?: [] as $path) {
            $this->loadMigrationsFrom($path);
        }
    }
}
