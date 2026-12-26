<?php

namespace App\Modules\Providers;

use App\Modules\Accounts\Contracts\AdminDirectory;
use Illuminate\Support\Facades\Crypt;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Http;
use Throwable;

final class QmSms
{
    private const API = 'https://api-payamak.com/api/v3/rest/';
    private const DEFAULT_TEMPLATE = 'کد ورود شما: {code}';
    private const DEFAULTS = [
        'from' => '500010',
        'enabled' => true,
        'provider' => 'qmsms',
        'mode' => 'pattern',
        'variable' => 'verification-code',
        'pattern_id' => 1891,
        'format' => 'string',
        'template' => self::DEFAULT_TEMPLATE,
    ];
    private const PUBLIC_FIELDS = ['enabled', 'provider', 'from', 'mode', 'pattern_id', 'variable', 'format', 'template'];

    public function owner(): ?string
    {
        $owner = DB::table('otp_settings')->where('id', 1)->value('owner_id');
        if (is_string($owner) && $owner !== '') {
            return $owner;
        }

        return app(AdminDirectory::class)->adminId();
    }

    public function configured(): bool
    {
        return DB::table('otp_settings')->where('id', 1)->whereNotNull('configuration')->exists();
    }

    private function settings(): array
    {
        $encrypted = DB::table('otp_settings')->where('id', 1)->value('configuration');
        if (! $encrypted) {
            return [];
        }
        $values = json_decode(Crypt::decryptString($encrypted), true, flags: JSON_THROW_ON_ERROR);
        if (! is_array($values) || $values === []) {
            return [];
        }
        $values = array_merge(self::DEFAULTS, $values);
        if (! is_string($values['from'] ?? null) || preg_match('/\A\+?[0-9]{3,20}\z/', $values['from']) !== 1) {
            $values['from'] = self::DEFAULTS['from'];
        }
        if (! in_array($values['mode'] ?? null, ['pattern', 'text'], true)) {
            $values['mode'] = self::DEFAULTS['mode'];
        }
        if (! is_string($values['variable'] ?? null)
            || preg_match('/\A[a-zA-Z_][a-zA-Z0-9_-]{0,63}\z/', $values['variable']) !== 1) {
            $values['variable'] = self::DEFAULTS['variable'];
        }
        $patternId = filter_var($values['pattern_id'] ?? null, FILTER_VALIDATE_INT, [
            'options' => ['min_range' => 1, 'max_range' => 2147483647],
        ]);
        $values['pattern_id'] = $patternId === false ? self::DEFAULTS['pattern_id'] : $patternId;
        if (! in_array($values['format'] ?? null, ['string', 'object'], true)) {
            $values['format'] = self::DEFAULTS['format'];
        }
        if (! $this->validTemplate($values['template'] ?? null)) {
            $values['template'] = self::DEFAULT_TEMPLATE;
        }
        if (! is_string($values['token'] ?? null)) {
            $values['token'] = '';
        }

        return $values;
    }

    private function validTemplate(mixed $template, bool $requirePlaceholder = false, string $variable = 'code'): bool
    {
        return is_string($template) && $template !== '' && mb_strlen($template) <= 500
            && preg_match('/[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]/', $template) !== 1
            && (! $requirePlaceholder || self::renderText($template, $variable, '123456') !== null);
    }

    public static function renderText(string $template, string $variable, string $code): ?string
    {
        $message = str_replace(['{'.$variable.'}', '{code}'], $code, $template, $count);

        return $count > 0 && ! strpbrk($message, '{}') ? $message : null;
    }

    public function publicSettings(): array
    {
        $values = $this->settings();
        if ($values === []) {
            $values = self::DEFAULTS;
        }

        return array_intersect_key($values, array_flip(self::PUBLIC_FIELDS));
    }

    private function post(string $path, #[\SensitiveParameter] string $key, #[\SensitiveParameter] array $body): ?array
    {
        try {
            $response = Http::acceptJson()->asJson()->withHeaders(['Authorization' => $key])
                ->withoutRedirecting()->connectTimeout(2)->timeout(5)->post(self::API.$path, $body);
            if ($response->successful() && is_array($response->json())) {
                return $response->json();
            }
        } catch (Throwable) {
            // Provider errors can contain the message body or headers. Never log the exception.
        }

        return null;
    }

    public function save(string $owner, #[\SensitiveParameter] array $fields): void
    {
        $input = array_intersect_key($fields, array_flip([
            'enabled', 'provider', 'token', 'from', 'mode', 'pattern_id', 'variable', 'format', 'template',
        ]));
        $prior = $this->settings();
        $mode = array_key_exists('mode', $input) ? $input['mode'] : 'pattern';
        abort_unless(in_array($mode, ['pattern', 'text'], true), 422);
        $values = array_merge(self::DEFAULTS, $prior);
        $values['mode'] = $mode;
        if (array_key_exists('enabled', $input)) {
            abort_unless(is_bool($input['enabled']), 422);
            $values['enabled'] = $input['enabled'];
        }
        abort_unless(($input['provider'] ?? 'qmsms') === 'qmsms', 422);

        foreach (['from', 'variable'] as $key) {
            if (array_key_exists($key, $input)) {
                abort_if($input[$key] === null, 422);
                $values[$key] = $input[$key];
            }
        }
        abort_unless(is_string($values['from'] ?? null)
            && preg_match('/\A\+?[0-9]{3,20}\z/', $values['from']) === 1, 422);
        abort_unless(is_string($values['variable'] ?? null)
            && preg_match('/\A[a-zA-Z_][a-zA-Z0-9_-]{0,63}\z/', $values['variable']) === 1, 422);

        if ($mode === 'text') {
            if (array_key_exists('template', $input)) {
                abort_if($input['template'] === null, 422);
                $values['template'] = $input['template'];
            }
            abort_unless($this->validTemplate($values['template'] ?? null, true, $values['variable']), 422);
        } else {
            if (array_key_exists('pattern_id', $input)) {
                abort_if($input['pattern_id'] === null, 422);
                $values['pattern_id'] = $input['pattern_id'];
            }
            if (array_key_exists('format', $input)) {
                abort_if($input['format'] === null, 422);
                $values['format'] = $input['format'];
            }
        }
        $patternId = filter_var($values['pattern_id'] ?? null, FILTER_VALIDATE_INT, [
            'options' => ['min_range' => 1, 'max_range' => 2147483647],
        ]);
        abort_if($patternId === false, 422);
        abort_unless(in_array($values['format'] ?? null, ['string', 'object'], true), 422);
        abort_unless($this->validTemplate($values['template'] ?? null, $mode === 'text', $values['variable']), 422);
        $token = $input['token'] ?? null;
        if (! is_string($token) || $token === '') {
            $token = $prior['token'] ?? '';
        }
        abort_if($token === '', 422);
        $check = $this->post('my/credit', $token, []);
        abort_unless(in_array($check['return']['status'] ?? null, [200, '200'], true)
            && is_numeric($check['data']['credit'] ?? null), 503);
        $values = [
            'enabled' => $values['enabled'],
            'provider' => 'qmsms',
            'from' => $values['from'],
            'mode' => $mode,
            'pattern_id' => $patternId,
            'variable' => $values['variable'],
            'format' => $values['format'],
            'template' => $values['template'],
            'token' => $token,
        ];
        $stored = [
            'configuration' => Crypt::encryptString(json_encode($values, JSON_THROW_ON_ERROR)),
            'updated_at' => now(),
        ];
        if (! DB::table('otp_settings')->where('id', 1)->exists()) {
            DB::table('otp_settings')->insert(['id' => 1, 'owner_id' => $owner] + $stored);
        } else {
            abort_unless(DB::table('otp_settings')->where('id', 1)->where('owner_id', $owner)->update($stored), 403);
        }
    }

    public function send(string $actor, string $id, #[\SensitiveParameter] string $mobile, #[\SensitiveParameter] string $code): bool
    {
        $config = $this->settings();
        if (! $config || $config['enabled'] !== true || ! DB::table('otp_dispatches')->insertOrIgnore([
            'id' => $id, 'actor_id' => $actor, 'state' => 'UNKNOWN', 'started_at' => now(),
        ])) {
            return false;
        }
        $recipient = '0'.substr($mobile, 3);
        if ($config['mode'] === 'text') {
            $message = self::renderText($config['template'], $config['variable'], $code);
            if ($message === null) {
                DB::table('otp_dispatches')->where('id', $id)->update([
                    'state' => 'UNKNOWN', 'finished_at' => now(),
                ]);

                return false;
            }
            $result = $this->post('sms/send', $config['token'], [
                'from' => $config['from'], 'recipients' => [$recipient],
                'message' => $message, 'type' => 0,
            ]);
        } else {
            $params = [$config['variable'] => $code];
            $result = $this->post('sms/pattern-send', $config['token'], [
                'from' => $config['from'], 'recipients' => [$recipient],
                'pattern_id' => (int) $config['pattern_id'], 'type' => 0,
                'message' => $config['format'] === 'string' ? json_encode($params, JSON_THROW_ON_ERROR) : $params,
            ]);
        }
        $accepted = in_array($result['return']['status'] ?? null, [200, '200'], true)
            && is_numeric($result['data']['messageid'] ?? null) && $result['data']['messageid'] > 0;
        DB::table('otp_dispatches')->where('id', $id)->update([
            'state' => $accepted ? 'ACCEPTED' : 'UNKNOWN', 'finished_at' => now(),
        ]);

        return $accepted;
    }
}
