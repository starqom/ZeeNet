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
        return $request->validate([
            'token' => [$first ? 'required' : 'nullable', 'string', 'max:1024', 'regex:/\A[!-~]+\z/'],
            'from' => ['required', 'string', 'regex:/\A\+?[0-9]{3,20}\z/'],
            'pattern_id' => ['required', 'integer', 'min:1', 'max:2147483647'],
            'variable' => ['required', 'string', 'regex:/\A[a-zA-Z_][a-zA-Z0-9_-]{0,63}\z/'],
            'format' => ['required', 'in:string,object'],
        ]);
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
