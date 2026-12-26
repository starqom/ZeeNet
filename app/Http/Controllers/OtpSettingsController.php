<?php

namespace App\Http\Controllers;

use App\Modules\Accounts\Mobile;
use App\Modules\Accounts\PanelAccess;
use App\Modules\Accounts\PanelIdentity;
use App\Modules\Providers\QmSms;
use App\Support\SecretFile;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Hash;
use Illuminate\Support\Facades\RateLimiter;

final class OtpSettingsController
{
    public function __construct(private PanelAccess $access, private PanelIdentity $identity, private QmSms $sms) {}

    private function fields(Request $request, bool $first): array
    {
        $mode = $request->input('mode', 'pattern');
        $isPattern = $mode === 'pattern';

        $data = $request->validate([
            'provider' => ['sometimes', 'required', 'in:qmsms'],
            'enabled' => ['sometimes', 'boolean'],
            'token' => [$first ? 'required' : 'nullable', 'string', 'max:1024', 'regex:/\A[!-~]+\z/'],
            'from' => ['required', 'string', 'regex:/\A\+?[0-9]{3,20}\z/'],
            'mode' => ['sometimes', 'required', 'in:pattern,text'],
            'pattern_id' => [$isPattern ? 'required' : 'nullable', 'integer', 'min:1', 'max:2147483647'],
            'variable' => ['required', 'string', 'regex:/\A[a-zA-Z_][a-zA-Z0-9_-]{0,63}\z/'],
            'format' => [$isPattern ? 'required' : 'nullable', 'in:string,object'],
            'template' => [
                $mode === 'text' ? 'required' : 'nullable', 'string', 'max:500',
                function (string $attribute, mixed $value, \Closure $fail) use ($mode, $request): void {
                    if (! is_string($value)) {
                        return;
                    }
                    if (preg_match('/[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]/', $value) === 1) {
                        $fail('متن پیامک شامل نویسه‌های کنترلی غیرمجاز است.');
                    }
                    if ($mode === 'text' && (! is_string($request->input('variable')) || QmSms::renderText($value, $request->input('variable'), '123456') === null)) {
                        $fail('متن پیامک باید شامل جای‌نگهدار {code} باشد.');
                    }
                },
            ],
        ]);
        if (isset($data['enabled'])) {
            $data['enabled'] = $request->boolean('enabled');
            abort_if($first && ! $data['enabled'], 422);
        }
        $data['mode'] = $isPattern ? 'pattern' : 'text';
        if ($isPattern) {
            unset($data['template']);
        } else {
            unset($data['pattern_id'], $data['format']);
        }

        return $data;
    }

    public function setup(Request $request)
    {
        $setupPath = config('zeenet.files.ZN_SETUP_FILE');
        abort_unless(is_string($setupPath) && $setupPath !== '' && ! $this->sms->owner(), 404);
        abort_if(RateLimiter::hit('setup:'.$request->ip(), 60) > 5, 429);
        $data = $request->validate([
            'setup_key' => ['required', 'string'], 'mobile' => ['required', 'string', 'max:25'],
            'password' => ['required', 'string', 'min:12', 'confirmed'],
        ]);
        abort_unless(hash_equals(SecretFile::read('ZN_SETUP_FILE'), $data['setup_key']), 403);
        $mobile = Mobile::normalize($data['mobile']);
        abort_unless($mobile && strlen($data['password']) <= 72, 422);
        $fields = $this->fields($request, true);
        DB::transaction(function () use ($data, $mobile, $fields) {
            $id = $this->identity->createOwner($mobile, $data['password']);
            $this->sms->save($id, $fields);
            $this->identity->recordSettings($id, true);
        });
        $request->session()->invalidate();

        return response()->noContent();
    }

    private function owner(Request $request): object
    {
        $actor = $this->access->actor($request);
        $support = $this->access->support($request, $actor);
        abort_unless($actor->role === 'admin' && $support === null
            && $actor->id === $this->sms->owner(), 403);

        return $actor;
    }

    public function show(Request $request)
    {
        $this->owner($request);

        return response()->json($this->sms->publicSettings());
    }

    public function probe(Request $request)
    {
        $actor = $this->owner($request);
        abort_if(array_diff(array_keys($request->all()), ['password']) !== [], 422);
        $data = $request->validate(['password' => ['required', 'string', 'max:72']]);
        abort_if(RateLimiter::hit('settings:'.$actor->id, 300) > 5, 429);
        abort_unless(Hash::check($data['password'], $actor->password_hash), 403);
        abort_if(RateLimiter::hit('otp-probe:'.$actor->id, 300) > 1, 429);
        $mobile = \Illuminate\Support\Facades\Crypt::decryptString($actor->mobile_encrypted);
        // Probe codes never enter the authentication challenge store.
        $accepted = $this->sms->send($actor->id, (string) \Illuminate\Support\Str::uuid(), $mobile,
            str_pad((string) random_int(0, 999999), 6, '0', STR_PAD_LEFT));
        abort_unless($accepted, 503);

        return response()->json(['accepted' => true], 202);
    }

    public function update(Request $request)
    {
        $actor = $this->owner($request);
        abort_if(RateLimiter::hit('settings:'.$actor->id, 300) > 5, 429);
        $data = $request->validate(['password' => ['required', 'string']]);
        $verified = strlen($data['password']) <= 72 && Hash::check($data['password'], $actor->password_hash);
        if (! $verified) {
            $this->identity->recordSettings($actor->id, false);
            abort(403);
        }
        try {
            $this->sms->save($actor->id, $this->fields($request, false));
        } catch (\Throwable $failure) {
            $this->identity->recordSettings($actor->id, false);
            throw $failure;
        }
        $this->identity->recordSettings($actor->id, true);

        return response()->json($this->sms->publicSettings());
    }
}
