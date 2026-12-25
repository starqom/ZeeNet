export type AuthErrorContext =
  | 'register'
  | 'register-resend'
  | 'register-verify'
  | 'recovery'
  | 'recovery-verify'

const EXPIRED_SESSION =
  'نشست منقضی شده است. صفحه را تازه کنید و دوباره تلاش کنید.'
const RATE_LIMIT =
  'تعداد درخواست‌ها زیاد است. کمی بعد دوباره تلاش کنید.'
const SMS_UNAVAILABLE =
  'سرویس پیامک در دسترس نیست. کمی بعد دوباره تلاش کنید.'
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

export function remainingSeconds(
  deadlineMs: number,
  nowMs: number
): number {
  if (!Number.isFinite(deadlineMs) || !Number.isFinite(nowMs)) return 0
  return Math.max(0, Math.ceil((deadlineMs - nowMs) / 1000))
}

export function formatCountdown(seconds: number): string {
  const safe = Math.max(0, Math.floor(seconds))
  const minutes = Math.floor(safe / 60)
  const rest = safe % 60
  return `${minutes}:${String(rest).padStart(2, '0')}`
}
