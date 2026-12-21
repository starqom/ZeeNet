<?php

namespace App\Modules\Accounts;

final class Mobile
{
    public static function digits(string $value): string
    {
        return strtr($value, array_combine(
            preg_split('//u', '۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩', -1, PREG_SPLIT_NO_EMPTY),
            str_split('01234567890123456789')
        ));
    }

    public static function normalize(string $input): ?string
    {
        $value = str_replace([' ', '-'], '', self::digits(trim($input)));
        if (! preg_match('/\A(?:0|\+98|0098)?(9[0-9]{9})\z/', $value, $match)) {
            return null;
        }

        return '+98'.$match[1];
    }

    public static function key(string $canonical): string
    {
        return hash_hmac('sha256', 'panel-mobile:'.$canonical, config('app.key'));
    }
}
