import { normalizeDigits } from './digits.ts'

const BREAKS = [
  -61, 9, 38, 199, 426, 686, 756, 818, 1111, 1181, 1210, 1635, 2060, 2097,
  2192, 2262, 2324, 2394, 2456, 3178,
]

export type JalaliDateParts = { jy: number; jm: number; jd: number }
export type GregorianDateParts = { gy: number; gm: number; gd: number }
export type TehranParts = JalaliDateParts & {
  hour: number
  minute: number
  second: number
}

function mod(a: number, b: number): number {
  return a - Math.trunc(a / b) * b
}

function div(a: number, b: number): number {
  return Math.trunc(a / b)
}

function jalCal(jy: number) {
  const bl = BREAKS.length
  const gy = jy + 621
  let leapJ = -14
  let jp = BREAKS[0]
  let jump = 0
  if (jy < jp || jy >= BREAKS[bl - 1]) {
    throw new RangeError('Invalid Jalaali year ' + jy)
  }
  for (let i = 1; i < bl; i += 1) {
    const jm = BREAKS[i]
    jump = jm - jp
    if (jy < jm) break
    leapJ += div(jump, 33) * 8 + div(mod(jump, 33), 4)
    jp = jm
  }
  let n = jy - jp
  leapJ += div(n, 33) * 8 + div(mod(n, 33) + 3, 4)
  if (mod(jump, 33) === 4 && jump - n === 4) leapJ += 1
  const leapG = div(gy, 4) - div((div(gy, 100) + 1) * 3, 4) - 150
  const march = 20 + leapJ - leapG
  if (jump - n < 6) {
    n = n - jump + div(jump + 4, 33) * 33
  }
  let leap = mod(mod(n + 1, 33) - 1, 4)
  if (leap === -1) leap = 4
  return { leap, gy, march }
}

function g2d(gy: number, gm: number, gd: number): number {
  let d =
    div((gy + div(gm - 8, 6) + 100100) * 1461, 4) +
    div(153 * mod(gm + 9, 12) + 2, 5) +
    gd -
    34840408
  d = d - div(div(gy + 100100 + div(gm - 8, 6), 100) * 3, 4) + 752
  return d
}

function d2g(jdn: number): GregorianDateParts {
  let j = 4 * jdn + 139361631
  j = j + div(div(4 * jdn + 183187720, 146097) * 3, 4) * 4 - 3908
  const i = div(mod(j, 1461), 4) * 5 + 308
  const gd = div(mod(i, 153), 5) + 1
  const gm = mod(div(i, 153), 12) + 1
  const gy = div(j, 1461) - 100100 + div(8 - gm, 6)
  return { gy, gm, gd }
}

function j2d(jy: number, jm: number, jd: number): number {
  const r = jalCal(jy)
  return (
    g2d(r.gy, 3, r.march) +
    (jm - 1) * 31 -
    div(jm, 7) * (jm - 7) +
    jd -
    1
  )
}

function d2j(jdn: number): JalaliDateParts {
  const g = d2g(jdn)
  let jy = g.gy - 621
  const r = jalCal(jy)
  const jdn1f = g2d(g.gy, 3, r.march)
  let k = jdn - jdn1f
  if (k >= 0) {
    if (k <= 185) {
      return { jy, jm: 1 + div(k, 31), jd: mod(k, 31) + 1 }
    }
    k -= 186
  } else {
    jy -= 1
    k += 179
    if (r.leap === 1) k += 1
  }
  return { jy, jm: 7 + div(k, 30), jd: mod(k, 30) + 1 }
}

export function toJalali(gy: number, gm: number, gd: number): JalaliDateParts {
  return d2j(g2d(gy, gm, gd))
}

export function toGregorian(jy: number, jm: number, jd: number): GregorianDateParts {
  return d2g(j2d(jy, jm, jd))
}

export function isLeapJalaliYear(jy: number): boolean {
  if (jy < 1200 || jy > 1500) return false
  return jalCal(jy).leap === 0
}

export function jalaliMonthLength(jy: number, jm: number): number {
  if (jm <= 6) return 31
  if (jm <= 11) return 30
  return isLeapJalaliYear(jy) ? 30 : 29
}

export function isValidJalaliDate(jy: number, jm: number, jd: number): boolean {
  if (jy < 1200 || jy > 1500 || jm < 1 || jm > 12 || jd < 1) return false
  return jd <= jalaliMonthLength(jy, jm)
}

/** Parse `YYYY/MM/DD` (Tehran calendar) with Persian/Arabic/Latin digits. */
export function parseJalaliDate(input: string): JalaliDateParts | null {
  const value = normalizeDigits(input).trim()
  const match = /^(\d{4})[/\-.](\d{1,2})[/\-.](\d{1,2})$/.exec(value)
  if (!match) return null
  const jy = Number(match[1])
  const jm = Number(match[2])
  const jd = Number(match[3])
  if (!isValidJalaliDate(jy, jm, jd)) return null
  return { jy, jm, jd }
}

/** Format Jalali parts as `YYYY/MM/DD` with Latin digits. */
export function formatJalaliDate(parts: JalaliDateParts): string {
  return `${String(parts.jy).padStart(4, '0')}/${String(parts.jm).padStart(2, '0')}/${String(parts.jd).padStart(2, '0')}`
}

const TEHRAN_FORMATTER = new Intl.DateTimeFormat('en-US', {
  timeZone: 'Asia/Tehran',
  year: 'numeric',
  month: '2-digit',
  day: '2-digit',
  hour: '2-digit',
  minute: '2-digit',
  second: '2-digit',
  hourCycle: 'h23',
})

/** Wall-clock parts in Tehran from a UTC instant. */
export function tehranWallParts(instant: Date | string | number): {
  gy: number
  gm: number
  gd: number
  hour: number
  minute: number
  second: number
} {
  const date = instant instanceof Date ? instant : new Date(instant)
  if (Number.isNaN(date.getTime())) {
    throw new RangeError('Invalid instant')
  }
  const parts = TEHRAN_FORMATTER.formatToParts(date)
  const get = (type: Intl.DateTimeFormatPartTypes) =>
    Number(parts.find((part) => part.type === type)?.value ?? 0)
  return {
    gy: get('year'),
    gm: get('month'),
    gd: get('day'),
    hour: get('hour'),
    minute: get('minute'),
    second: get('second'),
  }
}

function tehranOffsetMinutes(date: Date): number {
  const wall = tehranWallParts(date)
  const wallAsUtc = Date.UTC(
    wall.gy,
    wall.gm - 1,
    wall.gd,
    wall.hour,
    wall.minute,
    wall.second
  )
  return Math.round((wallAsUtc - date.getTime()) / 60000)
}

/** Convert a Tehran local wall-clock date/time to a UTC Date. */
export function tehranWallTimeToUtc(
  gy: number,
  gm: number,
  gd: number,
  hour = 0,
  minute = 0,
  second = 0
): Date {
  const guess = new Date(Date.UTC(gy, gm - 1, gd, hour, minute, second))
  let offset = tehranOffsetMinutes(guess)
  let utc = new Date(guess.getTime() - offset * 60000)
  const secondOffset = tehranOffsetMinutes(utc)
  if (secondOffset !== offset) {
    offset = secondOffset
    utc = new Date(guess.getTime() - offset * 60000)
  }
  return utc
}

/** Tehran parts from a UTC instant. */
export function tehranJalaliParts(instant: Date | string | number): TehranParts {
  const wall = tehranWallParts(instant)
  const jalali = toJalali(wall.gy, wall.gm, wall.gd)
  return {
    ...jalali,
    hour: wall.hour,
    minute: wall.minute,
    second: wall.second,
  }
}

/** Format a UTC instant as Tehran Jalali date (`YYYY/MM/DD`). */
export function formatTehranDate(instant: Date | string | number): string {
  return formatJalaliDate(tehranJalaliParts(instant))
}

/** Format a UTC instant as Tehran Jalali date + time (`... HH:MM[:SS]`). */
export function formatTehranDateTime(
  instant: Date | string | number,
  seconds = true
): string {
  const parts = tehranJalaliParts(instant)
  const date = formatJalaliDate(parts)
  const time = `${String(parts.hour).padStart(2, '0')}:${String(parts.minute).padStart(2, '0')}${seconds ? ':' + String(parts.second).padStart(2, '0') : ''}`
  return `${date} ${time}`
}

/** UTC ISO instant for Tehran start of the given Jalali day. */
export function jalaliDayStartUtc(
  jy: number,
  jm: number,
  jd: number
): string | null {
  if (!isValidJalaliDate(jy, jm, jd)) return null
  const g = toGregorian(jy, jm, jd)
  return tehranWallTimeToUtc(g.gy, g.gm, g.gd, 0, 0, 0).toISOString()
}

/** UTC ISO instant for Tehran start of the next Jalali day. */
export function jalaliNextDayStartUtc(
  jy: number,
  jm: number,
  jd: number
): string | null {
  if (!isValidJalaliDate(jy, jm, jd)) return null
  const g = toGregorian(jy, jm, jd)
  const next = new Date(Date.UTC(g.gy, g.gm - 1, g.gd + 1))
  return tehranWallTimeToUtc(
    next.getUTCFullYear(),
    next.getUTCMonth() + 1,
    next.getUTCDate(),
    0,
    0,
    0
  ).toISOString()
}

/** Half-open UTC range [start, end) for a Jalali day in Tehran. */
export function jalaliDayRangeUtc(
  jy: number,
  jm: number,
  jd: number
): { start: string; end: string } | null {
  const start = jalaliDayStartUtc(jy, jm, jd)
  const end = jalaliNextDayStartUtc(jy, jm, jd)
  if (!start || !end) return null
  return { start, end }
}

export type JalaliDateTimeResult = {
  utc: string | null
  error: string | null
}

/** Parse `YYYY/MM/DD HH:MM[:SS]` in Tehran wall clock into a UTC ISO instant. */
export function parseJalaliDateTimeInput(input: string): JalaliDateTimeResult {
  const value = normalizeDigits(input).trim().replace(/\s+/g, ' ')
  if (value === '') {
    return { utc: null, error: null }
  }
  const match =
    /^(\d{4})[/\-.](\d{1,2})[/\-.](\d{1,2})[ T](\d{1,2}):(\d{2})(?::(\d{2}))?$/.exec(
      value
    )
  if (!match) {
    return {
      utc: null,
      error: 'تاریخ و ساعت را به شکل ۱۴۰۳/۰۱/۰۱ ۱۰:۳۰ وارد کنید.',
    }
  }
  const jy = Number(match[1])
  const jm = Number(match[2])
  const jd = Number(match[3])
  const hour = Number(match[4])
  const minute = Number(match[5])
  const second = match[6] === undefined ? 0 : Number(match[6])
  if (!isValidJalaliDate(jy, jm, jd)) {
    return { utc: null, error: 'تاریخ شمسی معتبر نیست.' }
  }
  if (
    hour < 0 ||
    hour > 23 ||
    minute < 0 ||
    minute > 59 ||
    second < 0 ||
    second > 59
  ) {
    return { utc: null, error: 'زمان واردشده در بازهٔ ۰۰:۰۰ تا ۲۳:۵۹:۵۹ نیست.' }
  }
  const g = toGregorian(jy, jm, jd)
  const utc = tehranWallTimeToUtc(
    g.gy,
    g.gm,
    g.gd,
    hour,
    minute,
    second
  ).toISOString()
  return { utc, error: null }
}

/** True when an UTC instant is strictly before another UTC instant. */
export function isBeforeUtc(a: string, b: string): boolean {
  return new Date(a).getTime() < new Date(b).getTime()
}
