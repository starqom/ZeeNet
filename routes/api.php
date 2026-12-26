<?php

use App\Http\Controllers\AccountLifecycleController;
use App\Http\Controllers\AdminIdentityController;
use App\Http\Controllers\ContactController;
use App\Http\Controllers\IdentityController;
use App\Http\Controllers\OtpSettingsController;
use App\Http\Controllers\PanelController;
use App\Http\Controllers\RecipientController;
use App\Http\Controllers\SystemController;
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
        Route::post('register', [AccountLifecycleController::class, 'register']);
        Route::post('register/resend', [AccountLifecycleController::class, 'resendRegistration']);
        Route::post('register/verify', [AccountLifecycleController::class, 'verifyRegistration']);
        Route::post('recovery/request', [AccountLifecycleController::class, 'recoveryRequest']);
        Route::post('recovery/verify', [AccountLifecycleController::class, 'recoveryVerify']);
        Route::post('setup', [OtpSettingsController::class, 'setup']);
        Route::post('settings/otp/test', [OtpSettingsController::class, 'probe']);
        Route::get('settings/otp', [OtpSettingsController::class, 'show']);
        Route::put('settings/otp', [OtpSettingsController::class, 'update']);
        Route::get('session', 'current');
        Route::post('logout', 'logout');
        Route::get('admin/support-targets', 'supportTargets');
        Route::get('admin/queue', 'queue');
        Route::get('accounts/{account}', 'account')->whereUuid('account');
        Route::post('accounts/{account}/support', 'open')->whereUuid('account');
        Route::delete('support', 'close');

        Route::get('identity', [IdentityController::class, 'show']);
        Route::put('identity', [IdentityController::class, 'update']);
        Route::post('identity/documents', [IdentityController::class, 'uploadDocument']);
        Route::get('identity/documents/{document}', [IdentityController::class, 'document']);
        Route::post('identity/submit', [IdentityController::class, 'submit']);

        Route::get('admin/identity/reviews', [AdminIdentityController::class, 'reviews']);
        Route::get('admin/identity/documents/{document}', [AdminIdentityController::class, 'document']);
        Route::post('admin/identity/reviews/{account}/decision', [AdminIdentityController::class, 'decision']);
        Route::get('admin/permissions/{principal}', [AdminIdentityController::class, 'permissions']);
        Route::put('admin/permissions/{principal}', [AdminIdentityController::class, 'replacePermissions']);
        Route::post('admin/contacts/{contact}/restore', [ContactController::class, 'adminRestoreContact']);

        Route::get('notebooks', [ContactController::class, 'notebooks']);
        Route::post('notebooks', [ContactController::class, 'createNotebook']);
        Route::patch('notebooks/{notebook}', [ContactController::class, 'renameNotebook']);
        Route::delete('notebooks/{notebook}', [ContactController::class, 'deleteNotebook']);
        Route::post('notebooks/{notebook}/restore', [ContactController::class, 'restoreNotebook']);
        Route::post('notebooks/{notebook}/fields', [ContactController::class, 'addField']);
        Route::delete('notebooks/{notebook}/fields/{field}', [ContactController::class, 'deleteField']);
        Route::delete('notebooks/{notebook}/contacts/{contact}', [ContactController::class, 'removeMembership']);
        Route::patch('notebooks/{notebook}/contacts/{contact}', [ContactController::class, 'updateMembership']);

        Route::get('contacts/imports/sample', [ContactController::class, 'importSample']);
        Route::post('contacts/imports', [ContactController::class, 'importPreview']);
        Route::get('contacts/imports/{import}', [ContactController::class, 'importReport']);
        Route::get('contacts/imports/{import}/errors.csv', [ContactController::class, 'importErrorsCsv']);
        Route::post('contacts/imports/{import}/commit', [ContactController::class, 'importCommit']);
        Route::get('contacts', [ContactController::class, 'contacts']);
        Route::post('contacts', [ContactController::class, 'createContact']);
        Route::get('contacts/{contact}', [ContactController::class, 'showContact']);
        Route::patch('contacts/{contact}', [ContactController::class, 'updateContact']);
        Route::delete('contacts/{contact}', [ContactController::class, 'deleteContact']);
        Route::post('contacts/{contact}/restore', [ContactController::class, 'restoreContact']);

        Route::get('recipients/snapshots', [RecipientController::class, 'index']);
        Route::post('recipients/snapshots', [RecipientController::class, 'create']);
        Route::get('recipients/snapshots/{snapshot}', [RecipientController::class, 'show']);
    });
