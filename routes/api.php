<?php

use App\Http\Controllers\SystemController;
use Illuminate\Support\Facades\Route;

Route::prefix('v1')->controller(SystemController::class)->group(function (): void {
    Route::get('health', 'health');
    Route::get('ready', 'ready');
    Route::get('version', 'version');
    Route::get('dashboard', 'dashboard');
});
