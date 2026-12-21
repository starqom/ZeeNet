<?php

namespace App\Modules\SmsEngine;

use DateTimeImmutable;
use JsonException;

/**
 * Language-neutral sms.result.v1 validator. It accepts decoded JSON only and
 * never serializes PHP objects, so other runtimes can produce the same event.
 */
final class SmsResultV1
{
    private const UUID = '/\A[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}\z/';
    private const ROOT = ['schema_version', 'type', 'id', 'account_id', 'correlation_id', 'created_at', 'payload'];
    private const PAYLOAD = ['occurrence_id', 'attempt_id', 'idempotency_key', 'fence', 'outcome'];
    private const OUTCOMES = ['ACCEPTED', 'REJECTED', 'UNKNOWN'];

    /** @return array<string,mixed> the validated event */
    public static function validate(mixed $event): array
    {
        if (! is_array($event) || array_is_list($event) || ! self::exactKeys($event, self::ROOT)) {
            throw new SmsContractException('sms.result.v1 structure');
        }
        if (($event['schema_version'] ?? null) !== 1 || ($event['type'] ?? null) !== 'sms.result.v1') {
            throw new SmsContractException('sms.result.v1 version');
        }
        foreach (['id', 'account_id', 'correlation_id'] as $name) {
            if (! is_string($event[$name] ?? null) || ! preg_match(self::UUID, $event[$name])) {
                throw new SmsContractException('sms.result.v1 id');
            }
        }
        if (! is_string($event['created_at'] ?? null) || ! self::timestamp($event['created_at'])) {
            throw new SmsContractException('sms.result.v1 timestamp');
        }
        $payload = $event['payload'] ?? null;
        if (! is_array($payload) || array_is_list($payload) || ! self::exactKeys($payload, self::PAYLOAD)) {
            throw new SmsContractException('sms.result.v1 payload');
        }
        foreach (['occurrence_id', 'attempt_id', 'idempotency_key'] as $name) {
            if (! is_string($payload[$name] ?? null) || ! preg_match(self::UUID, $payload[$name])) {
                throw new SmsContractException('sms.result.v1 payload id');
            }
        }
        $fence = $payload['fence'] ?? null;
        if (! is_int($fence) || $fence < 1 || $fence > 9007199254740991) {
            throw new SmsContractException('sms.result.v1 fence');
        }
        if (! is_string($payload['outcome'] ?? null) || ! in_array($payload['outcome'], self::OUTCOMES, true)) {
            throw new SmsContractException('sms.result.v1 outcome');
        }

        return $event;
    }

    /** @return array<string,mixed> */
    public static function fromJson(string $json): array
    {
        try {
            $decoded = json_decode($json, true, 32, JSON_THROW_ON_ERROR);
        } catch (JsonException) {
            throw new SmsContractException('sms.result.v1 json');
        }

        return self::validate($decoded);
    }

    /** @param array<string,mixed> $event */
    public static function toJson(array $event): string
    {
        self::validate($event);

        return json_encode($event, JSON_THROW_ON_ERROR | JSON_UNESCAPED_SLASHES);
    }

    /** @param array<string,mixed> $value */
    private static function exactKeys(array $value, array $expected): bool
    {
        $keys = array_keys($value);
        sort($keys);
        sort($expected);

        return $keys === $expected;
    }

    private static function timestamp(string $value): bool
    {
        if (! preg_match('/\A(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})(?:\.\d{1,6})?Z\z/', $value, $m)) {
            return false;
        }
        if (! checkdate((int) $m[2], (int) $m[3], (int) $m[1]) || (int) $m[4] > 23 || (int) $m[5] > 59 || (int) $m[6] > 59) {
            return false;
        }
        try {
            return (new DateTimeImmutable($value))->format('Y') === $m[1];
        } catch (\Throwable) {
            return false;
        }
    }
}
