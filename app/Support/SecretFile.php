<?php

namespace App\Support;

use RuntimeException;

final class SecretFile
{
    public static function readPath(string $path, string $setting): string
    {
        if ($path === '' || ! is_file($path) || ! is_readable($path)) {
            throw new RuntimeException("Missing secret for {$setting}");
        }

        $value = rtrim((string) file_get_contents($path), "\r\n");
        if ($value === '') {
            throw new RuntimeException("Empty secret for {$setting}");
        }

        return $value;
    }

    public static function read(string $setting): string
    {
        $path = config('zeenet.files.'.$setting);
        if (! is_string($path) || $path === '') {
            throw new RuntimeException("Missing secret for {$setting}");
        }

        return self::readPath($path, $setting);
    }

    public static function applicationKey(string $path): string
    {
        $value = self::readPath($path, 'APP_KEY_FILE');
        $encoded = str_starts_with($value, 'base64:') ? substr($value, 7) : $value;
        if (strlen((string) base64_decode($encoded, true)) !== 32) {
            throw new RuntimeException('Invalid application key');
        }

        return 'base64:'.$encoded;
    }
}
