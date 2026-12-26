<?php

namespace App\Http\Controllers;

use App\Modules\Accounts\LoginChallenges;
use App\Modules\Accounts\Mobile;
use App\Modules\Accounts\OtpChallenges;
use App\Modules\Accounts\PanelAccess;
use App\Modules\Accounts\PanelIdentity;
use App\Modules\Providers\QmSms;
use App\Modules\SmsEngine\Contracts\ResultOutbox;
use App\Modules\SmsEngine\Contracts\WakeupSignal;
use App\Support\SecretFile;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\RateLimiter;

final class PanelController
{
    public function __construct(private PanelAccess $access, private PanelIdentity $identity, private QmSms $sms) {}

    public function csrf(Request $request)
    {
        $setupPath = config('zeenet.files.ZN_SETUP_FILE');
        $setup = is_string($setupPath) && $setupPath !== '' && ! $this->sms->owner();
        $defaults = [
            'from' => '500010', 'mode' => 'pattern', 'pattern_id' => 1891,
            'variable' => 'verification-code', 'format' => 'string',
            'template' => 'کد ورود شما: {code}',
        ];
        $defaultsPath = config('zeenet.files.ZN_DEFAULTS_FILE');
        if ($setup && is_string($defaultsPath) && $defaultsPath !== '') {
            try {
                $custom = json_decode(SecretFile::read('ZN_DEFAULTS_FILE'), true, 512, JSON_THROW_ON_ERROR);
                if (is_array($custom)) {
                    $defaults = array_replace($defaults, array_intersect_key(
                        $custom, array_flip(['from', 'mode', 'pattern_id', 'variable', 'format', 'template'])
                    ));
                }
            } catch (\Throwable) {
                // Missing or malformed local defaults never block setup; public defaults stay in effect.
            }
        }

        return response()->json([
            'csrf' => $request->session()->token(), 'setup' => $setup,
            'defaults' => $setup
                ? (object) array_intersect_key($defaults, array_flip(['from', 'mode', 'pattern_id', 'variable', 'format', 'template']))
                : (object) [],
        ]);
    }

    public function login(Request $request, LoginChallenges $challenges, OtpChallenges $otp)
    {
        foreach (['source:'.$request->ip() => 30, 'session:'.$request->session()->getId() => 10] as $key => $limit) {
            abort_if(RateLimiter::hit('panel:'.hash('sha256', $key), 60) > $limit, 429);
        }
        $values = $request->validate([
            'mobile' => ['required', 'string', 'max:25'], 'password' => ['required', 'string', 'max:72'],
        ]);
        $mobile = Mobile::normalize($values['mobile']);
        abort_unless($mobile && strlen($values['password']) <= 72, 422);
        abort_if(RateLimiter::hit('credentials:'.Mobile::key($mobile), 300) > 10, 429);
        $actor = $this->identity->authenticate($mobile, $values['password']);
        abort_unless($actor && $this->access->eligible($actor), 401);
        if ($this->sms->configured()) {
            $sent = false;
            $id = $challenges->issue($actor->id, function ($principal, $id, $code) use ($mobile, &$sent) {
                $sent = $this->sms->send($principal, $id, $mobile, $code);
            }, $actor->session_version);
            abort_unless($id, 429);
            abort_unless($sent, 503);
        } else {
            abort_unless(app()->environment('local', 'testing'), 503);
            $challenge = $otp->issue('login', $mobile, null, $actor->id, $actor->session_version);
            abort_unless($challenge, 429);
            $otp->recordSimulatedDelivery(
                $challenge['id'], $actor->id, $challenge['mobile_key'], 'login', $challenge['code']
            );
            $id = $challenge['id'];
        }
        $request->session()->put('pending_login', $id);

        return response()->json(['expires_in' => 120, 'resend_after' => 60], 202);
    }

    public function verify(Request $request, LoginChallenges $challenges, OtpChallenges $otp)
    {
        $data = $request->validate(['code' => ['required', 'string', 'max:6']]);
        $code = Mobile::digits($data['code']);
        abort_unless(preg_match('/\A[0-9]{6}\z/', $code), 422);
        $id = $request->session()->get('pending_login');
        abort_unless($id, 401);
        if (DB::table('login_challenges')->where('id', $id)->exists()) {
            $actor = $challenges->consume($id, $code);
        } else {
            $actor = $otp->consume($id, 'login', $code, function ($row) {
                if ($row->principal_id === null) {
                    return null;
                }
                $actor = DB::table('panel_principals')->where('id', $row->principal_id)->lockForUpdate()->first();
                if (! $actor || $actor->disabled_at !== null
                    || (int) $actor->session_version !== (int) $row->session_version
                    || ! hash_equals((string) ($actor->mobile_key ?? ''), (string) $row->mobile_key)
                    || ! $this->access->eligible($actor)) {
                    return null;
                }

                return $actor;
            });
        }
        abort_unless($actor && $this->access->eligible($actor), 401);
        $this->identity->verified($actor->id);
        $this->access->close($request);
        $request->session()->invalidate();
        $request->session()->regenerateToken();
        $request->session()->put([
            'actor' => $actor->id, 'role' => $actor->role,
            'scope' => $actor->account_id, 'version' => $actor->session_version,
        ]);

        return $this->current($request);
    }

    public function current(Request $request)
    {
        $actor = $this->access->actor($request);
        $support = $this->access->support($request, $actor);
        $canConfigure = ! $support && $actor->role === 'admin' && $actor->id === $this->sms->owner();
        $navigation = $this->access->navigation($actor, $support, $canConfigure);
        $permissions = $this->access->adminPermissions($actor);
        $generation = substr(hash('sha256', implode('|', [
            $actor->id, $actor->role, (string) ($support?->account_id ?? $actor->account_id ?? ''),
            (string) ($support?->id ?? ''), $canConfigure ? '1' : '0',
            implode(',', $permissions), 'navigation-v1',
        ])), 0, 16);

        return response()->json([
            'actor_id' => $actor->id, 'role' => $actor->role,
            'mobile_verified' => $this->access->mobileVerified($actor),
            'identity_status' => $this->access->identityStatus($actor),
            'admin_permissions' => $permissions,
            'diagnostics' => app()->environment('local', 'testing'),
            'can_configure' => $canConfigure,
            'account_id' => $support->account_id ?? $actor->account_id,
            'support_id' => $support?->id, 'csrf' => $request->session()->token(),
            'navigation' => $navigation, 'navigation_generation' => $generation,
        ]);
    }

    public function logout(Request $request)
    {
        $actor = $this->access->actor($request);
        $this->access->support($request, $actor);
        $this->access->close($request);
        $request->session()->invalidate();
        $request->session()->regenerateToken();

        return response()->noContent();
    }

    public function account(Request $request, string $account)
    {
        return response()->json($this->access->projection($request, $this->access->actor($request), $account));
    }

    public function supportTargets(Request $request)
    {
        $actor = $this->access->actor($request);

        return response()->json($this->access->supportTargets($request, $actor));
    }

    public function open(Request $request, string $account)
    {
        $actor = $this->access->actor($request);
        $data = $request->validate(['reason' => ['required', 'string', 'max:160']]);
        $reason = trim($data['reason']);
        if ($reason === '') {
            $this->access->denied($actor->id, $account, 'support.open');
            abort(422);
        }
        $this->access->open($request, $actor, $account, $reason);

        return $this->current($request);
    }

    public function close(Request $request)
    {
        $actor = $this->access->actor($request);
        $support = $this->access->support($request, $actor);
        $header = (string) $request->header('X-Support-Id');
        if (! $support || ! hash_equals($support->id, $header)) {
            $this->access->denied($actor->id, $support?->account_id, 'support.close');
            abort(404);
        }
        $this->access->close($request);

        return $this->current($request);
    }

    public function queue(Request $request, ResultOutbox $outbox, WakeupSignal $wakeup)
    {
        $actor = $this->access->actor($request);
        $support = $this->access->support($request, $actor);
        abort_unless($actor->role === 'admin' && ! $support, 403);

        return response()->json([
            'transport' => 'postgresql-outbox',
            'horizon' => false,
            'wakeup_pending' => $wakeup->pending(),
        ] + $outbox->pressure());
    }
}
