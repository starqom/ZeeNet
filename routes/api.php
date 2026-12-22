<?php

use App\Http\Controllers\SystemController;
use App\Http\Controllers\PanelController;
use App\Http\Controllers\OtpSettingsController;
use App\Http\Middleware\PanelCsrf;
use Illuminate\Cookie\Middleware\EncryptCookies;
use Illuminate\Session\Middleware\StartSession;
use Illuminate\Support\Facades\Route;

Route::prefix('v1')->controller(SystemController::class)->group(function (): void {
    Route::get('health', 'health');
    Route::get('ready', 'ready');
    Route::get('version', 'version');
    Route::get('dashboard', 'dashboard');
});

Route::prefix('v1')->middleware([EncryptCookies::class, StartSession::class, PanelCsrf::class])
    ->controller(PanelController::class)->group(function (): void {
        Route::get('csrf', 'csrf');
        Route::post('login', 'login');
        Route::post('login/verify', 'verify');
        Route::post('setup', [OtpSettingsController::class, 'setup']);
        Route::get('settings/otp', [OtpSettingsController::class, 'show']);
        Route::put('settings/otp', [OtpSettingsController::class, 'update']);
        Route::get('session', 'current');
        Route::post('logout', 'logout');
        Route::get('admin/support-targets', 'supportTargets');
        Route::get('admin/queue', 'queue');
        Route::get('accounts/{account}', 'account')->whereUuid('account');
        Route::post('accounts/{account}/support', 'open')->whereUuid('account');
        Route::delete('support', 'close');
    });
