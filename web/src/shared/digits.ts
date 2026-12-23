const PERSIAN_DIGITS = '۰۱۲۳۴۵۶۷۸۹'
const ARABIC_DIGITS = '٠١٢٣٤٥٦٧٨٩'

/** Convert Persian and Arabic-Indic digits to Latin digits without dropping zeros. */
export function normalizeDigits(value: string): string {
  let result = ''
  for (const char of value) {
    const latin = char >= '0' && char <= '9' ? char.charCodeAt(0) - 48 : -1
    const persian = PERSIAN_DIGITS.indexOf(char)
    const arabic = ARABIC_DIGITS.indexOf(char)
    const digit = latin >= 0 ? latin : persian >= 0 ? persian : arabic
    result += digit >= 0 ? String(digit) : char
  }
  return result
}

/** Keep only normalized Latin digits, preserving leading zeros. */
export function digitsOnly(value: string): string {
  return normalizeDigits(value).replace(/[^0-9]/g, '')
}

/** Shared search normalization mirroring the server-side search rules. */
export function normalizeSearchText(value: string): string {
  return normalizeDigits(value)
    .replace(/[يكةۀى]/g, (char) => {
      if (char === 'ي' || char === 'ى') return 'ی'
      if (char === 'ك') return 'ک'
      return 'ه'
    })
    .replace(/\u200c/g, ' ')
    .toLowerCase()
    .replace(/\s+/g, ' ')
    .trim()
}

export type IntegerTextResult = {
  value: string | null
  display: string
  error: string | null
}

/**
 * Normalize an integer text input while preserving leading zeros exactly.
 * Spaces, underscores and thousands marks are ignored for readability; any
 * other character (including minus or decimal marks) is rejected as invalid.
 */
export function parseIntegerText(
  raw: string,
  options: { maxLength?: number; allowEmpty?: boolean } = {}
): IntegerTextResult {
  const { maxLength = 40, allowEmpty = true } = options
  const normalized = normalizeDigits(raw).replace(/[\s_,٬،]/g, '')
  if (normalized === '') {
    return {
      value: null,
      display: '',
      error: allowEmpty ? null : 'وارد کردن این مقدار الزامی است.',
    }
  }
  if (!/^[0-9]+$/.test(normalized)) {
    return {
      value: null,
      display: raw,
      error: 'فقط ارقام مجاز است؛ رقم اعشار یا نویسهٔ دیگر وارد نکنید.',
    }
  }
  if (normalized.length > maxLength) {
    return {
      value: null,
      display: raw,
      error: `حداکثر ${maxLength} رقم مجاز است.`,
    }
  }
  return { value: normalized, display: normalized, error: null }
}

/** Parse a digit-only identifier without stripping leading zeros. */
export function parseIdentifierDigits(
  raw: string,
  options: { maxLength?: number; exactLength?: number } = {}
): IntegerTextResult {
  const normalized = normalizeDigits(raw).replace(/[\s\-‐–—]/g, '')
  if (normalized === '') {
    return { value: '', display: '', error: null }
  }
  if (!/^[0-9]+$/.test(normalized)) {
    return {
      value: null,
      display: raw,
      error: 'شناسه فقط می‌تواند شامل ارقام باشد.',
    }
  }
  const { maxLength = 40, exactLength } = options
  if (normalized.length > maxLength) {
    return {
      value: null,
      display: raw,
      error: `حداکثر ${maxLength} رقم مجاز است.`,
    }
  }
  if (exactLength !== undefined && normalized.length !== exactLength) {
    return {
      value: null,
      display: normalized,
      error: `این شناسه باید دقیقاً ${exactLength} رقم داشته باشد.`,
    }
  }
  return { value: normalized, display: normalized, error: null }
}
