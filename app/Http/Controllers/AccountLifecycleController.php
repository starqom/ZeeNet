<?php

namespace App\Http\Controllers;

use App\Modules\Accounts\Mobile;
use App\Modules\Accounts\OtpChallenges;
use App\Modules\Accounts\PanelAccess;
use App\Modules\Accounts\PanelIdentity;
use App\Modules\Providers\QmSms;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Hash;
use Illuminate\Support\Facades\RateLimiter;

final class AccountLifecycleController
{
    public function __construct(
        private PanelAccess $access,
        private PanelIdentity $identity,
        private OtpChallenges $otp,
        private QmSms $sms,
    ) {}

    private function throttle(Request $request, string $scope): void
    {
        foreach (["{$scope}:source:".$request->ip() => 30, "{$scope}:session:".$request->session()->getId() => 10] as $key => $limit) {
            abort_if(RateLimiter::hit('panel:'.hash('sha256', $key), 60) > $limit, 429);
        }
    }

    private function deliver(array $challenge, string $purpose, string $canonicalMobile, ?string $actorId = null): void
    {
        if ($this->sms->configured()) {
            $deliveryActor = $actorId ?? $this->sms->owner();
            abort_unless(
                is_string($deliveryActor) && $deliveryActor !== ''
                && $this->sms->send($deliveryActor, $challenge['id'], $canonicalMobile, $challenge['code']),
                503
            );

            return;
        }
        abort_unless(app()->environment('local', 'testing'), 503);
        $this->otp->recordSimulatedDelivery(
            $challenge['id'],
            $actorId,
            $challenge['mobile_key'],
            $purpose,
            $challenge['code'],
        );
    }

    private function existingMobile(string $mobileKey): bool
    {
        return DB::table('panel_principals')->where('mobile_key', $mobileKey)->exists();
    }

    public function register(Request $request)
    {
        $this->throttle($request, 'register');
        $values = $request->validate([
            'mobile' => ['required', 'string', 'max:25'],
            'password' => ['required', 'string', 'min:8', 'max:72'],
        ]);
        $canonical = Mobile::normalize($values['mobile']);
        abort_unless($canonical !== null, 422);
        $mobileKey = Mobile::key($canonical);
        abort_if($this->existingMobile($mobileKey), 409);

        $payload = json_encode(
            ['password_hash' => Hash::make($values['password'])],
            JSON_THROW_ON_ERROR
        );
        $challenge = $this->otp->issue('register', $canonical, $payload);
        abort_unless($challenge !== null, 429);
        $this->deliver($challenge, 'register', $canonical);
        $request->session()->put('pending_registration', [
            'mobile' => $canonical,
            'challenge' => $challenge['id'],
        ]);

        return response()->json(['expires_in' => 120, 'resend_after' => 60], 202);
    }

    public function resendRegistration(Request $request)
    {
        $pending = $request->session()->get('pending_registration');
        abort_unless(is_array($pending) && is_string($pending['mobile'] ?? null)
            && is_string($pending['challenge'] ?? null), 401);
        $values = $request->validate(['mobile' => ['required', 'string', 'max:25']]);
        $canonical = Mobile::normalize($values['mobile']);
        abort_unless($canonical !== null && hash_equals($pending['mobile'], $canonical), 422);
        $mobileKey = Mobile::key($canonical);
        abort_if($this->existingMobile($mobileKey), 409);

        $existing = DB::table('panel_otp_challenges')
            ->where('mobile_key', $mobileKey)->where('purpose', 'register')->first();
        abort_unless($existing !== null, 401);
        $challenge = $this->otp->issue('register', $canonical);
        abort_unless($challenge !== null, 429);
        $this->deliver($challenge, 'register', $canonical);
        $request->session()->put('pending_registration', [
            'mobile' => $canonical,
            'challenge' => $challenge['id'],
        ]);

        return response()->json(['expires_in' => 120, 'resend_after' => 60], 202);
    }

    public function verifyRegistration(Request $request, PanelController $panel)
    {
        $pending = $request->session()->get('pending_registration');
        abort_unless(is_array($pending) && is_string($pending['challenge'] ?? null)
            && is_string($pending['mobile'] ?? null), 401);
        $data = $request->validate(['code' => ['required', 'string', 'max:6']]);
        $code = Mobile::digits($data['code']);
        abort_unless(preg_match('/\A[0-9]{6}\z/', $code), 422);

        $principal = $this->otp->consume(
            $pending['challenge'],
            'register',
            $code,
            function (object $row): ?object {
                if ($row->principal_id !== null
                    || ! is_string($row->payload_encrypted)
                    || DB::table('panel_principals')->where('mobile_key', $row->mobile_key)->exists()) {
                    return null;
                }
                try {
                    $payload = json_decode(
                        \Illuminate\Support\Facades\Crypt::decryptString($row->payload_encrypted),
                        true,
                        8,
                        JSON_THROW_ON_ERROR
                    );
                } catch (\Throwable) {
                    return null;
                }
                if (! is_array($payload) || ! is_string($payload['password_hash'] ?? null)) {
                    return null;
                }

                return $this->identity->createCustomer(
                    (string) $row->mobile_key,
                    (string) $row->mobile_encrypted,
                    $payload['password_hash'],
                );
            }
        );
        abort_unless($principal !== null, 401);

        $request->session()->forget('pending_registration');
        $this->access->close($request);
        $request->session()->invalidate();
        $request->session()->regenerateToken();
        $request->session()->put([
            'actor' => $principal->id,
            'role' => $principal->role,
            'scope' => $principal->account_id,
            'version' => $principal->session_version,
        ]);

        return $panel->current($request);
    }

    public function recoveryRequest(Request $request)
    {
        $this->throttle($request, 'recovery');
        $values = $request->validate(['mobile' => ['required', 'string', 'max:25']]);
        $canonical = Mobile::normalize($values['mobile']);
        abort_unless($canonical !== null, 422);
        $mobileKey = Mobile::key($canonical);
        $principal = DB::table('panel_principals')->where('mobile_key', $mobileKey)->first();
        if (! $principal || ! $this->access->eligible($principal)) {
            $request->session()->forget('pending_recovery');

            return response()->json(['expires_in' => 120, 'resend_after' => 60], 202);
        }
        $challenge = $this->otp->issue(
            'recovery',
            $canonical,
            null,
            $principal->id,
            (int) $principal->session_version,
        );
        abort_unless($challenge !== null, 429);
        $this->deliver($challenge, 'recovery', $canonical, (string) $principal->id);
        $request->session()->put('pending_recovery', [
            'mobile' => $canonical,
            'challenge' => $challenge['id'],
        ]);

        return response()->json(['expires_in' => 120, 'resend_after' => 60], 202);
    }

    public function recoveryVerify(Request $request)
    {
        $pending = $request->session()->get('pending_recovery');
        abort_unless(is_array($pending) && is_string($pending['challenge'] ?? null), 401);
        $data = $request->validate([
            'code' => ['required', 'string', 'max:6'],
            'password' => ['required', 'string', 'min:8', 'max:72'],
        ]);
        $code = Mobile::digits($data['code']);
        abort_unless(preg_match('/\A[0-9]{6}\z/', $code), 422);

        $updated = $this->otp->consume(
            $pending['challenge'],
            'recovery',
            $code,
            function (object $row) use ($data): bool {
                if (! is_string($row->principal_id)) {
                    return false;
                }
                $principal = DB::table('panel_principals')->where('id', $row->principal_id)
                    ->lockForUpdate()->first();
                if (! $principal || ! $this->access->eligible($principal)
                    || (int) $principal->session_version !== (int) $row->session_version) {
                    return false;
                }

                return $this->identity->resetPassword($principal->id, $data['password']);
            }
        );
        abort_unless($updated === true, 401);
        $request->session()->forget('pending_recovery');

        return response()->noContent();
    }
}
