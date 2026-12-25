<?php

namespace App\Modules\Providers;

use Illuminate\Support\Facades\Crypt;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Http;
use Throwable;

final class QmSms
{
    private const API = 'https://api-payamak.com/api/v3/rest/';

    public function owner(): ?string
    {
        return DB::table('otp_settings')->where('id', 1)->value('owner_id');
    }

    public function configured(): bool
    {
        return DB::table('otp_settings')->where('id', 1)->whereNotNull('configuration')->exists();
    }

    private function settings(): array
    {
        $encrypted = DB::table('otp_settings')->where('id', 1)->value('configuration');

        return $encrypted ? json_decode(Crypt::decryptString($encrypted), true, flags: JSON_THROW_ON_ERROR) : [];
    }

    public function publicSettings(): array
    {
        $values = $this->settings();
        unset($values['token']);

        return $values;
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
        $fields = array_intersect_key($fields, array_flip(['token', 'from', 'pattern_id', 'variable', 'format']));
        $prior = $this->settings();
        if (! array_key_exists('token', $fields) || $fields['token'] === null || $fields['token'] === '') {
            $fields['token'] = $prior['token'] ?? '';
        }
        abort_if($fields['token'] === '', 422);
        $check = $this->post('my/credit', $fields['token'], []);
        abort_unless(in_array($check['return']['status'] ?? null, [200, '200'], true)
            && is_numeric($check['data']['credit'] ?? null), 503);
        $values = [
            'configuration' => Crypt::encryptString(json_encode($fields, JSON_THROW_ON_ERROR)),
            'updated_at' => now(),
        ];
        if (! $prior) {
            DB::table('otp_settings')->insert(['id' => 1, 'owner_id' => $owner] + $values);
        } else {
            abort_unless(DB::table('otp_settings')->where('id', 1)->where('owner_id', $owner)->update($values), 403);
        }
    }

    public function send(string $actor, string $id, #[\SensitiveParameter] string $mobile, #[\SensitiveParameter] string $code): bool
    {
        $config = $this->settings();
        if (! $config || ! DB::table('otp_dispatches')->insertOrIgnore([
            'id' => $id, 'actor_id' => $actor, 'state' => 'UNKNOWN', 'started_at' => now(),
        ])) {
            return false;
        }
        $params = [$config['variable'] => $code];
        $result = $this->post('sms/pattern-send', $config['token'], [
            'from' => $config['from'], 'recipients' => ['0'.substr($mobile, 3)],
            'pattern_id' => (int) $config['pattern_id'], 'type' => 0,
            'message' => $config['format'] === 'string' ? json_encode($params, JSON_THROW_ON_ERROR) : $params,
        ]);
        $accepted = in_array($result['return']['status'] ?? null, [200, '200'], true)
            && is_numeric($result['data']['messageid'] ?? null) && $result['data']['messageid'] > 0;
        DB::table('otp_dispatches')->where('id', $id)->update([
            'state' => $accepted ? 'ACCEPTED' : 'UNKNOWN', 'finished_at' => now(),
        ]);

        return $accepted;
    }
}
