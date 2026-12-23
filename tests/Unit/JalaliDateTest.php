<?php

namespace Tests\Unit;

use App\Modules\Accounts\JalaliDate;
use Carbon\CarbonImmutable;
use PHPUnit\Framework\TestCase;

final class JalaliDateTest extends TestCase
{
    public function test_leap_year_and_noruoz_boundaries(): void
    {
        self::assertTrue(JalaliDate::isLeapJalaaliYear(1403));
        self::assertFalse(JalaliDate::isLeapJalaaliYear(1402));
        self::assertTrue(JalaliDate::isValidJalaaliDate(1403, 12, 30));
        self::assertFalse(JalaliDate::isValidJalaaliDate(1402, 12, 30));
        self::assertTrue(JalaliDate::isValidJalaaliDate(1403, 6, 31));
        self::assertFalse(JalaliDate::isValidJalaaliDate(1403, 7, 31));
        self::assertFalse(JalaliDate::isValidJalaaliDate(1199, 1, 1));
        self::assertFalse(JalaliDate::isValidJalaaliDate(1403, 13, 1));

        self::assertSame(['gy' => 2024, 'gm' => 3, 'gd' => 20], JalaliDate::toGregorian(1403, 1, 1));
        self::assertSame(['gy' => 2025, 'gm' => 3, 'gd' => 20], JalaliDate::toGregorian(1403, 12, 30));
        self::assertSame(['gy' => 2025, 'gm' => 3, 'gd' => 21], JalaliDate::toGregorian(1404, 1, 1));
        self::assertSame(['jy' => 1403, 'jm' => 12, 'jd' => 30], JalaliDate::toJalaali(2025, 3, 20));
    }

    public function test_leap_cycle_boundaries_are_consistent_across_supported_range(): void
    {
        // 1209 is the cycle-end year before the 1210 break; the 33-year drag
        // adjustment makes it non-leap, while 1210 starts the next cycle as leap.
        self::assertFalse(JalaliDate::isLeapJalaaliYear(1209));
        self::assertTrue(JalaliDate::isLeapJalaaliYear(1210));
        self::assertFalse(JalaliDate::isValidJalaaliDate(1209, 12, 30));
        self::assertTrue(JalaliDate::isValidJalaaliDate(1210, 12, 30));

        for ($jy = 1200; $jy <= 1500; $jy++) {
            $leap = JalaliDate::isLeapJalaaliYear($jy);
            self::assertSame($leap, JalaliDate::isValidJalaaliDate($jy, 12, 30), "leap day validity for $jy");
            $last = $leap ? 30 : 29;
            $g = JalaliDate::toGregorian($jy, 12, $last);
            self::assertSame(
                ['jy' => $jy, 'jm' => 12, 'jd' => $last],
                JalaliDate::toJalaali($g['gy'], $g['gm'], $g['gd']),
                "Esfand round-trip for $jy"
            );
            $next = CarbonImmutable::create($g['gy'], $g['gm'], $g['gd'], 0, 0, 0, 'UTC')->addDay();
            self::assertSame(
                ['jy' => $jy + 1, 'jm' => 1, 'jd' => 1],
                JalaliDate::toJalaali($next->year, $next->month, $next->day),
                "next Nowruz for $jy"
            );
        }
    }

    public function test_digit_normalization_and_date_parsing(): void
    {
        self::assertSame('012345678901234567890123456789', JalaliDate::normalizeDigits('۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩0123456789'));
        self::assertSame('حساب کاربری 1405', JalaliDate::normalizeSearch('  حساب   كاربرى  ۱۴۰۵ '));
        self::assertSame(['jy' => 1403, 'jm' => 1, 'jd' => 1], JalaliDate::parseDate('۱۴۰۳/۰۱/۰۱'));
        self::assertSame(['jy' => 1403, 'jm' => 12, 'jd' => 30], JalaliDate::parseDate('١٤٠٣-١٢-٣٠'));
        self::assertSame(['jy' => 1403, 'jm' => 6, 'jd' => 31], JalaliDate::parseDate('1403.6.31'));
        self::assertNull(JalaliDate::parseDate('1402/12/30'));
        self::assertNull(JalaliDate::parseDate('1403/13/01'));
        self::assertNull(JalaliDate::parseDate('1403/01'));
    }

    public function test_tehran_midnight_and_date_only_ranges_are_utc(): void
    {
        $midnight = JalaliDate::parseDateTime('1403/01/01', 0, 0, 0);
        self::assertNotNull($midnight);
        self::assertSame('2024-03-19T20:30:00+00:00', $midnight->format('c'));
        self::assertSame('UTC', $midnight->timezoneName);
        self::assertNull(JalaliDate::parseDateTime('1403/01/01', 24, 0));
        self::assertNull(JalaliDate::parseDateTime('1402/12/30', 0, 0));

        $day = JalaliDate::tehranDayRange('۱۴۰۳/۱۲/۳۰');
        self::assertNotNull($day);
        self::assertSame('2025-03-19T20:30:00+00:00', $day['start']->format('c'));
        self::assertSame('2025-03-20T20:30:00+00:00', $day['end']->format('c'));
        self::assertSame('UTC', $day['start']->timezoneName);
        self::assertSame('UTC', $day['end']->timezoneName);

        $next = JalaliDate::tehranDayRange('1404/01/01');
        self::assertNotNull($next);
        self::assertSame($day['end']->format('c'), $next['start']->format('c'));
        self::assertSame('2025-03-21T20:30:00+00:00', $next['end']->format('c'));
    }

    public function test_search_ranges_support_date_time_and_digits(): void
    {
        $day = JalaliDate::searchDateRange('1405/09/30');
        self::assertNotNull($day);
        self::assertSame('2026-12-20T20:30:00+00:00', $day['start']->format('c'));
        self::assertSame('2026-12-21T20:30:00+00:00', $day['end']->format('c'));

        $minute = JalaliDate::searchDateRange('١٤٠٥/٠٩/٣٠ ١٣:٣٠');
        self::assertNotNull($minute);
        self::assertSame('2026-12-21T10:00:00+00:00', $minute['start']->format('c'));
        self::assertSame('2026-12-21T10:01:00+00:00', $minute['end']->format('c'));

        $second = JalaliDate::searchDateRange('1405/09/30 13:30:45');
        self::assertNotNull($second);
        self::assertSame('2026-12-21T10:00:45+00:00', $second['start']->format('c'));
        self::assertSame('2026-12-21T10:00:46+00:00', $second['end']->format('c'));

        $year = JalaliDate::searchDateRange('۱۴۰۳');
        self::assertNotNull($year);
        self::assertSame('2024-03-19T20:30:00+00:00', $year['start']->format('c'));
        self::assertSame('2025-03-20T20:30:00+00:00', $year['end']->format('c'));

        $month = JalaliDate::searchDateRange('1403/12');
        self::assertNotNull($month);
        self::assertSame('2025-02-18T20:30:00+00:00', $month['start']->format('c'));
        self::assertSame('2025-03-20T20:30:00+00:00', $month['end']->format('c'));

        self::assertNull(JalaliDate::searchDateRange('1402/12/30'));
        self::assertNull(JalaliDate::searchDateRange('1403/01/01 24:00'));
        self::assertNull(JalaliDate::searchDateRange('1403/01/01 10:60'));
        self::assertNull(JalaliDate::searchDateRange('1403/13'));
        self::assertNull(JalaliDate::searchDateRange('1403/01/01 10:30:60'));
    }

    public function test_tehran_formatting_uses_jalali_wall_clock(): void
    {
        $instant = CarbonImmutable::parse('2026-12-23T12:34:56Z');
        self::assertSame('1405/10/02', JalaliDate::formatDate($instant));
        self::assertSame('1405/10/02 16:04:56', JalaliDate::formatDateTime($instant));
        $boundary = CarbonImmutable::parse('2026-12-21T20:29:59Z');
        self::assertSame('1405/09/30 23:59:59', JalaliDate::formatDateTime($boundary));
        self::assertSame('1405/10/01 00:00:00', JalaliDate::formatDateTime($boundary->addSecond()));
    }
}
