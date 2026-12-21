<?php

namespace App\Http\Controllers;

use App\Modules\Accounts\LoginChallenges;
use App\Modules\Accounts\PanelAccess;
use App\Modules\Accounts\Mobile;
use App\Modules\Accounts\PanelIdentity;
use App\Modules\Providers\QmSms;
use App\Modules\SmsEngine\Contracts\ResultOutbox;
use App\Modules\SmsEngine\Contracts\WakeupSignal;
use App\Support\SecretFile;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\RateLimiter;

final class PanelController
{
    public function __construct(private PanelAccess $access, private PanelIdentity $identity, private QmSms $sms) {}

    public function csrf(Request $request)
    {
        $setup = env('ZN_SETUP_FILE') && ! $this->sms->owner();
        $defaults = $setup && env('ZN_DEFAULTS_FILE')
            ? json_decode(SecretFile::read('ZN_DEFAULTS_FILE'), true) : [];

        return response()->json([
            'csrf' => $request->session()->token(), 'setup' => $setup,
            'defaults' => (object) array_intersect_key($defaults, array_flip(['from', 'pattern_id', 'variable', 'format'])),
        ]);
    }

    public function login(Request $request, LoginChallenges $challenges)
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
        $sent = false;
        $id = $challenges->issue($actor->id, function ($principal, $id, $code) use ($mobile, &$sent) {
            $sent = $this->sms->send($principal, $id, $mobile, $code);
        }, $actor->session_version);
        abort_unless($id, 429);
        abort_unless($sent, 503);
        $request->session()->put('pending_login', $id);

        return response()->json(['expires_in' => 120, 'resend_after' => 60], 202);
    }

    public function verify(Request $request, LoginChallenges $challenges)
    {
        $data = $request->validate(['code' => ['required', 'string', 'max:6']]);
        $code = Mobile::digits($data['code']);
        abort_unless(preg_match('/\A[0-9]{6}\z/', $code), 422);
        $id = $request->session()->get('pending_login');
        abort_unless($id, 401);
        $actor = $challenges->consume($id, $code);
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

        return response()->json([
            'actor_id' => $actor->id, 'role' => $actor->role,
            'diagnostics' => app()->environment('local', 'testing'),
            'can_configure' => ! $support && $actor->role === 'admin' && $actor->id === $this->sms->owner(),
            'account_id' => $support->account_id ?? $actor->account_id,
            'support_id' => $support?->id, 'csrf' => $request->session()->token(),
        ]);
    }

    public function logout(Request $request)
    {
        $this->access->actor($request);
        $this->access->close($request);
        $request->session()->invalidate();
        $request->session()->regenerateToken();

        return response()->noContent();
    }

    public function account(Request $request, string $account)
    {
        return response()->json($this->access->projection($request, $this->access->actor($request), $account));
    }

    public function open(Request $request, string $account)
    {
        $actor = $this->access->actor($request);
        $data = $request->validate(['reason' => ['required', 'string', 'max:160']]);
        $this->access->open($request, $actor, $account, $data['reason']);

        return $this->current($request);
    }

    public function close(Request $request)
    {
        $actor = $this->access->actor($request);
        $support = $this->access->support($request, $actor);
        abort_unless($support && $support->id === $request->header('X-Support-Id'), 404);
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
