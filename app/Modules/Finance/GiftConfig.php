<?php

namespace App\Modules\Finance;

use JsonException;

/**
 * Reads secret gift amounts from the owner-managed runtime file. Missing,
 * unreadable, malformed or non-positive values fail closed to null.
 */
final class GiftConfig
{
    public function amount(string $kind): ?int
    {
        if (! in_array($kind, ['free_plan', 'panel_purchase'], true)) {
            return null;
        }
        $path = config('zeenet.files.ZN_GIFT_FILE');
        if (! is_string($path) || $path === '' || ! is_file($path) || ! is_readable($path)) {
            return null;
        }
        $raw = @file_get_contents($path);
        if (! is_string($raw) || $raw === '') {
            return null;
        }
        try {
            $decoded = json_decode($raw, true, 16, JSON_THROW_ON_ERROR);
        } catch (JsonException) {
            return null;
        }
        if (! is_array($decoded)) {
            return null;
        }
        $value = $decoded[$kind] ?? null;
        if (! is_int($value) || $value <= 0) {
            return null;
        }

        return $value;
    }
}
