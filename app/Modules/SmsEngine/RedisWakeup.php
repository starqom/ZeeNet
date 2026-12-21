<?php

namespace App\Modules\SmsEngine;

use App\Modules\SmsEngine\Contracts\WakeupSignal;
use Illuminate\Support\Facades\Redis;
use Throwable;

/**
 * Redis is a wakeup hint only. The list carries event IDs and never payloads,
 * account data, mobile numbers or secrets. A Redis outage never loses outbox rows.
 */
final class RedisWakeup implements WakeupSignal
{
    public const KEY = 'outbox:wakeup';

    public function notify(string $eventId): bool
    {
        if (! self::isUuid($eventId)) {
            return false;
        }
        try {
            Redis::connection()->rpush(self::KEY, $eventId);

            return true;
        } catch (Throwable) {
            return false;
        }
    }

    public function pop(): ?string
    {
        try {
            $value = Redis::connection()->lpop(self::KEY);
        } catch (Throwable) {
            return null;
        }
        if (is_array($value)) {
            $value = $value[0] ?? null;
        }

        return is_string($value) && self::isUuid($value) ? $value : null;
    }

    public function pending(): int
    {
        try {
            return max(0, (int) Redis::connection()->llen(self::KEY));
        } catch (Throwable) {
            return 0;
        }
    }

    public static function isUuid(string $value): bool
    {
        return (bool) preg_match('/\A[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}\z/', $value);
    }
}
