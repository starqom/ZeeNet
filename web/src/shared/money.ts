import { normalizeDigits } from './digits.ts'

export const MONEY_MAX_DIGITS = 30

export type MoneyParseResult = {
  /** Canonical integer string for API transport (no grouping, no float). */
  value: string | null
  /** Grouped Latin-digit display text without the rial suffix. */
  display: string
  error: string | null
}

/** Insert three-digit Latin thousands grouping into an integer digit string. */
export function groupThousands(digits: string): string {
  if (!/^[0-9]+$/.test(digits)) return digits
  return digits.replace(/\B(?=(\d{3})+(?!\d))/g, ',')
}

/** Strip leading zeros from an integer string while keeping a single zero. */
export function canonicalInteger(digits: string): string {
  const trimmed = digits.replace(/^0+(?=\d)/, '')
  return trimmed
}

/**
 * Parse an amount input in integer rial. Accepts Persian/Arabic/Latin digits
 * and thousands separators; rejects decimals, negatives and other characters.
 * All arithmetic stays in strings so large values never pass through Number.
 */
export function parseMoneyInput(raw: string): MoneyParseResult {
  const compact = normalizeDigits(raw).replace(/[\s,٬،_]/g, '')
  if (compact === '') {
    return { value: null, display: '', error: null }
  }
  if (!/^[0-9]+$/.test(compact)) {
    return {
      value: null,
      display: raw,
      error: 'مبلغ باید عدد صحیح ریالی بدون اعشار یا علامت باشد.',
    }
  }
  const canonical = canonicalInteger(compact)
  if (canonical.length > MONEY_MAX_DIGITS) {
    return {
      value: null,
      display: raw,
      error: `حداکثر ${MONEY_MAX_DIGITS} رقم برای مبلغ مجاز است.`,
    }
  }
  return { value: canonical, display: groupThousands(canonical), error: null }
}

/** Format an exact integer rial string for display with grouping and suffix. */
export function formatMoneyDisplay(value: string): string {
  const compact = normalizeDigits(value).trim()
  if (!/^[0-9]+$/.test(compact)) return '—'
  const canonical = canonicalInteger(compact)
  if (canonical.length > MONEY_MAX_DIGITS) return '—'
  return `${groupThousands(canonical)} ریال`
}

/** True when the value is a canonical non-negative integer rial string. */
export function isValidMoneyValue(value: string): boolean {
  return /^[0-9]+$/.test(value) && value.length <= MONEY_MAX_DIGITS
}
