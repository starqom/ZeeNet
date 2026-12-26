export type AuthErrorContext =
  | 'register'
  | 'register-resend'
  | 'register-verify'
  | 'recovery'
  | 'recovery-verify'

const EXPIRED_SESSION =
  'نشست منقضی شده است. صفحه را تازه کنید و دوباره تلاش کنید.'
const RATE_LIMIT = 'تعداد درخواست‌ها زیاد است. کمی بعد دوباره تلاش کنید.'
const SMS_UNAVAILABLE = 'سرویس پیامک در دسترس نیست. کمی بعد دوباره تلاش کنید.'
const NETWORK_ERROR =
  'ارتباط با سرور برقرار نشد. اتصال خود را بررسی کنید و دوباره تلاش کنید.'

export function authErrorMessage(
  status: string,
  context: AuthErrorContext
): string {
  if (status === '419') return EXPIRED_SESSION
  if (status === '429') return RATE_LIMIT
  if (status === '503') return SMS_UNAVAILABLE
  if (status === '409') {
    return context === 'register' || context === 'register-resend'
      ? 'این شماره موبایل قبلاً ثبت شده است. وارد شوید یا رمز عبور را بازیابی کنید.'
      : 'این حساب در وضعیت فعلی قابل بازیابی نیست.'
  }
  if (status === '422') {
    return 'اطلاعات واردشده معتبر نیست. شماره موبایل، رمز عبور و کد را بررسی کنید.'
  }
  if (status === '401') {
    if (context === 'register-verify' || context === 'recovery-verify') {
      return 'کد نادرست یا منقضی است، یا درخواست تازه‌ای لازم است. کد جدید دریافت کنید.'
    }
    return 'درخواست ثبت‌نام یا بازیابی معتبر نیست. صفحه را تازه کنید و دوباره تلاش کنید.'
  }
  return NETWORK_ERROR
}

export function remainingSeconds(deadlineMs: number, nowMs: number): number {
  if (!Number.isFinite(deadlineMs) || !Number.isFinite(nowMs)) return 0
  return Math.max(0, Math.ceil((deadlineMs - nowMs) / 1000))
}

export function formatCountdown(seconds: number): string {
  const safe = Math.max(0, Math.floor(seconds))
  const minutes = Math.floor(safe / 60)
  const rest = safe % 60
  return `${minutes}:${String(rest).padStart(2, '0')}`
}

export type OtpSettingsMode = 'pattern' | 'text'
export type OtpSettingsInput = {
  mode?: unknown
  from?: unknown
  variable?: unknown
  pattern_id?: unknown
  format?: unknown
  template?: unknown
}

export function previewOtp(template: string, variable: string) {
  if (!/^[a-zA-Z_][a-zA-Z0-9_-]{0,63}$/.test(variable)) return ''
  const text = template
    .split('{' + variable + '}')
    .join('123456')
    .split('{code}')
    .join('123456')
  return text !== template && !/[{}]/.test(text) ? text : ''
}

export function otpSettingsPayload(values: OtpSettingsInput) {
  const mode = values.mode
  if (mode !== 'pattern' && mode !== 'text') throw new Error('422')
  const from = typeof values.from === 'string' ? values.from.trim() : ''
  const variable =
    typeof values.variable === 'string' ? values.variable.trim() : ''
  if (from === '' || variable === '') throw new Error('422')
  if (mode === 'text') {
    const template = typeof values.template === 'string' ? values.template : ''
    const preview = previewOtp(template, variable)
    if (!preview) throw new Error('422')
    return { mode, from, variable, template }
  }
  const patternId =
    typeof values.pattern_id === 'string'
      ? values.pattern_id.trim()
      : typeof values.pattern_id === 'number'
        ? String(values.pattern_id)
        : ''
  const format =
    values.format === 'string' || values.format === 'object'
      ? values.format
      : null
  if (patternId === '' || format === null) throw new Error('422')
  return { mode, from, variable, pattern_id: patternId, format }
}
