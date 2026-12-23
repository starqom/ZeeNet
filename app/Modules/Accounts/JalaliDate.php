<?php

namespace App\Modules\Accounts;

use Carbon\CarbonImmutable;
use DateTimeInterface;

/**
 * Pure Jalali calendar and Tehran wall-clock helpers for the accounts module.
 * Backend storage and transport remain UTC; Tehran is the display/search zone.
 */
final class JalaliDate
{
    private const TEHRAN = 'Asia/Tehran';

    private const BREAKS = [-61, 9, 38, 199, 426, 686, 756, 818, 1111, 1181, 1210, 1635, 2060, 2097, 2192, 2262, 2324, 2394, 2456, 3178];

    public static function normalizeDigits(string $value): string
    {
        return strtr($value, [
            '۰' => '0', '۱' => '1', '۲' => '2', '۳' => '3', '۴' => '4',
            '۵' => '5', '۶' => '6', '۷' => '7', '۸' => '8', '۹' => '9',
            '٠' => '0', '١' => '1', '٢' => '2', '٣' => '3', '٤' => '4',
            '٥' => '5', '٦' => '6', '٧' => '7', '٨' => '8', '٩' => '9',
        ]);
    }

    public static function normalizeSearch(string $value): string
    {
        $value = str_replace(['ي', 'ك', 'ة', 'ۀ', 'ى', "\u{200c}"], ['ی', 'ک', 'ه', 'ه', 'ی', ' '], $value);
        $value = mb_strtolower(self::normalizeDigits($value), 'UTF-8');
        $value = preg_replace('/\s+/u', ' ', $value) ?? $value;

        return trim($value);
    }

    public static function isLeapJalaaliYear(int $jy): bool
    {
        return self::jalCal($jy)['leap'] === 0;
    }

    public static function isValidJalaaliDate(int $jy, int $jm, int $jd): bool
    {
        if ($jy < 1200 || $jy > 1500 || $jm < 1 || $jm > 12 || $jd < 1) {
            return false;
        }

        return $jd <= self::monthLength($jy, $jm);
    }

    public static function monthLength(int $jy, int $jm): int
    {
        if ($jm <= 6) {
            return 31;
        }
        if ($jm <= 11) {
            return 30;
        }

        return self::isLeapJalaaliYear($jy) ? 30 : 29;
    }

    /** @return array{jy:int,jm:int,jd:int} */
    public static function toJalaali(int $gy, int $gm, int $gd): array
    {
        return self::d2j(self::g2d($gy, $gm, $gd));
    }

    /** @return array{gy:int,gm:int,gd:int} */
    public static function toGregorian(int $jy, int $jm, int $jd): array
    {
        return self::d2g(self::j2d($jy, $jm, $jd));
    }

    /**
     * Parse a Jalali date input accepting Persian/Arabic/Latin digits and
     * '/', '-' or '.' separators. Leading zeros are accepted but never required.
     *
     * @return array{jy:int,jm:int,jd:int}|null
     */
    public static function parseDate(string $input): ?array
    {
        $value = trim(self::normalizeDigits($input));
        if (! preg_match('/\A(\d{4})[\/\-.](\d{1,2})[\/\-.](\d{1,2})\z/', $value, $m)) {
            return null;
        }
        $jy = (int) $m[1];
        $jm = (int) $m[2];
        $jd = (int) $m[3];
        if (! self::isValidJalaaliDate($jy, $jm, $jd)) {
            return null;
        }

        return ['jy' => $jy, 'jm' => $jm, 'jd' => $jd];
    }

    /** Parse Tehran wall-clock date + time into a UTC instant. */
    public static function parseDateTime(string $date, int $hour, int $minute, int $second = 0): ?CarbonImmutable
    {
        $parsed = self::parseDate($date);
        if (! $parsed || $hour < 0 || $hour > 23 || $minute < 0 || $minute > 59 || $second < 0 || $second > 59) {
            return null;
        }
        $g = self::toGregorian($parsed['jy'], $parsed['jm'], $parsed['jd']);

        return self::tehranInstant($g['gy'], $g['gm'], $g['gd'], $hour, $minute, $second);
    }

    /** Convert a Tehran wall-clock instant to UTC. */
    private static function tehranInstant(int $gy, int $gm, int $gd, int $hour = 0, int $minute = 0, int $second = 0): CarbonImmutable
    {
        return CarbonImmutable::create($gy, $gm, $gd, $hour, $minute, $second, self::TEHRAN)->utc();
    }

    /**
     * Tehran local day range for date-only semantics: [startUtc, endUtc).
     *
     * @return array{start:CarbonImmutable,end:CarbonImmutable}|null
     */
    public static function tehranDayRange(string $input): ?array
    {
        $parsed = self::parseDate($input);
        if (! $parsed) {
            return null;
        }
        $g = self::toGregorian($parsed['jy'], $parsed['jm'], $parsed['jd']);
        $start = self::tehranInstant($g['gy'], $g['gm'], $g['gd']);
        $n = self::toGregorian($parsed['jy'], $parsed['jm'], $parsed['jd'] + 1);
        $end = self::tehranInstant($n['gy'], $n['gm'], $n['gd']);

        return ['start' => $start, 'end' => $end];
    }

    /**
     * Search-friendly Jalali date/time prefix or range: YYYY, YYYY/MM,
     * YYYY/MM/DD, or YYYY/MM/DD HH:MM[:SS] in Tehran wall clock.
     *
     * @return array{start:CarbonImmutable,end:CarbonImmutable}|null
     */
    public static function searchDateRange(string $query): ?array
    {
        $value = trim(self::normalizeDigits($query));
        $pattern = '/\A(\d{4})(?:[\/\-.](\d{1,2})(?:[\/\-.](\d{1,2})(?:[ T](\d{1,2}):(\d{2})(?::(\d{2}))?)?)?)?\z/';
        if (! preg_match($pattern, $value, $m)) {
            return null;
        }
        $jy = (int) $m[1];
        $jm = isset($m[2]) && $m[2] !== '' ? (int) $m[2] : null;
        $jd = isset($m[3]) && $m[3] !== '' ? (int) $m[3] : null;
        $hour = isset($m[4]) && $m[4] !== '' ? (int) $m[4] : null;
        $minute = isset($m[5]) && $m[5] !== '' ? (int) $m[5] : null;
        $second = isset($m[6]) && $m[6] !== '' ? (int) $m[6] : null;
        if ($jy < 1200 || $jy > 1500) {
            return null;
        }
        if ($hour !== null && ($hour > 23 || $minute === null || $minute > 59 || ($second !== null && $second > 59))) {
            return null;
        }
        if ($jm === null) {
            if ($hour !== null) {
                return null;
            }
            $g = self::toGregorian($jy, 1, 1);
            $gn = self::toGregorian($jy + 1, 1, 1);
            $start = self::tehranInstant($g['gy'], $g['gm'], $g['gd']);
            $end = self::tehranInstant($gn['gy'], $gn['gm'], $gn['gd']);

            return ['start' => $start, 'end' => $end];
        }
        if ($jm < 1 || $jm > 12) {
            return null;
        }
        if ($jd === null) {
            if ($hour !== null) {
                return null;
            }
            if ($jm === 12) {
                $nextJm = 1;
                $nextJy = $jy + 1;
            } else {
                $nextJm = $jm + 1;
                $nextJy = $jy;
            }
            $g = self::toGregorian($jy, $jm, 1);
            $gn = self::toGregorian($nextJy, $nextJm, 1);
            $start = self::tehranInstant($g['gy'], $g['gm'], $g['gd']);
            $end = self::tehranInstant($gn['gy'], $gn['gm'], $gn['gd']);

            return ['start' => $start, 'end' => $end];
        }
        if (! self::isValidJalaaliDate($jy, $jm, $jd)) {
            return null;
        }
        $g = self::toGregorian($jy, $jm, $jd);
        if ($hour === null) {
            $n = self::toGregorian($jy, $jm, $jd + 1);
            $start = self::tehranInstant($g['gy'], $g['gm'], $g['gd']);
            $end = self::tehranInstant($n['gy'], $n['gm'], $n['gd']);

            return ['start' => $start, 'end' => $end];
        }
        $start = self::tehranInstant($g['gy'], $g['gm'], $g['gd'], $hour, $minute ?? 0, $second ?? 0);
        $end = $second === null ? $start->addMinute() : $start->addSecond();

        return ['start' => $start, 'end' => $end];
    }

    /** @return array{jy:int,jm:int,jd:int,hour:int,minute:int,second:int} */
    public static function tehranParts(DateTimeInterface $instant): array
    {
        $local = CarbonImmutable::instance($instant)->setTimezone(self::TEHRAN);
        $j = self::toJalaali($local->year, $local->month, $local->day);

        return [
            'jy' => $j['jy'], 'jm' => $j['jm'], 'jd' => $j['jd'],
            'hour' => $local->hour, 'minute' => $local->minute, 'second' => $local->second,
        ];
    }

    public static function formatDate(DateTimeInterface $instant): string
    {
        $p = self::tehranParts($instant);

        return sprintf('%04d/%02d/%02d', $p['jy'], $p['jm'], $p['jd']);
    }

    public static function formatDateTime(DateTimeInterface $instant): string
    {
        $p = self::tehranParts($instant);

        return sprintf('%04d/%02d/%02d %02d:%02d:%02d', $p['jy'], $p['jm'], $p['jd'], $p['hour'], $p['minute'], $p['second']);
    }

    /** @return array{leap:int,gy:int,march:int} */
    private static function jalCal(int $jy): array
    {
        $breaks = self::BREAKS;
        $bl = count($breaks);
        $gy = $jy + 621;
        $leapJ = -14;
        $jp = $breaks[0];
        $jm = $jp;
        $jump = 0;
        if ($jy < $jp || $jy >= $breaks[$bl - 1]) {
            throw new \InvalidArgumentException('Invalid Jalaali year '.$jy);
        }
        for ($i = 1; $i < $bl; $i++) {
            $jm = $breaks[$i];
            $jump = $jm - $jp;
            if ($jy < $jm) {
                break;
            }
            $leapJ += intdiv($jump, 33) * 8 + intdiv(self::mod($jump, 33), 4);
            $jp = $jm;
        }
        $n = $jy - $jp;
        $leapJ += intdiv($n, 33) * 8 + intdiv(self::mod($n, 33) + 3, 4);
        if (self::mod($jump, 33) === 4 && $jump - $n === 4) {
            $leapJ++;
        }
        $leapG = intdiv($gy, 4) - intdiv((intdiv($gy, 100) + 1) * 3, 4) - 150;
        $march = 20 + $leapJ - $leapG;
        if ($jump - $n < 6) {
            $n = $n - $jump + intdiv($jump + 4, 33) * 33;
        }
        $leap = self::mod(self::mod($n + 1, 33) - 1, 4);
        if ($leap === -1) {
            $leap = 4;
        }

        return ['leap' => $leap, 'gy' => $gy, 'march' => $march];
    }

    private static function j2d(int $jy, int $jm, int $jd): int
    {
        $r = self::jalCal($jy);

        return self::g2d($r['gy'], 3, $r['march']) + ($jm - 1) * 31 - intdiv($jm, 7) * ($jm - 7) + $jd - 1;
    }

    /** @return array{jy:int,jm:int,jd:int} */
    private static function d2j(int $jdn): array
    {
        $g = self::d2g($jdn);
        $jy = $g['gy'] - 621;
        $r = self::jalCal($jy);
        $jdn1f = self::g2d($g['gy'], 3, $r['march']);
        $k = $jdn - $jdn1f;
        if ($k >= 0) {
            if ($k <= 185) {
                return ['jy' => $jy, 'jm' => 1 + intdiv($k, 31), 'jd' => self::mod($k, 31) + 1];
            }
            $k -= 186;
        } else {
            $jy -= 1;
            $k += 179;
            if ($r['leap'] === 1) {
                $k++;
            }
        }

        return ['jy' => $jy, 'jm' => 7 + intdiv($k, 30), 'jd' => self::mod($k, 30) + 1];
    }

    private static function g2d(int $gy, int $gm, int $gd): int
    {
        $d = intdiv(($gy + intdiv($gm - 8, 6) + 100100) * 1461, 4)
            + intdiv(153 * self::mod($gm + 9, 12) + 2, 5) + $gd - 34840408;

        return $d - intdiv(intdiv($gy + 100100 + intdiv($gm - 8, 6), 100) * 3, 4) + 752;
    }

    /** @return array{gy:int,gm:int,gd:int} */
    private static function d2g(int $jdn): array
    {
        $j = 4 * $jdn + 139361631;
        $j = $j + intdiv(intdiv(4 * $jdn + 183187720, 146097) * 3, 4) * 4 - 3908;
        $i = intdiv(self::mod($j, 1461), 4) * 5 + 308;
        $gd = intdiv(self::mod($i, 153), 5) + 1;
        $gm = self::mod(intdiv($i, 153), 12) + 1;
        $gy = intdiv($j, 1461) - 100100 + intdiv(8 - $gm, 6);

        return ['gy' => $gy, 'gm' => $gm, 'gd' => $gd];
    }

    private static function mod(int $a, int $b): int
    {
        return $a - intdiv($a, $b) * $b;
    }
}
