import { useState } from 'react'
import { Link } from '@tanstack/react-router'
import { panelRequest } from '@/stores/auth-store'
import { authErrorMessage, formatCountdown, remainingSeconds } from '@/shared/auth'
import { digitsOnly } from '@/shared/digits'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { PasswordInput } from '@/components/password-input'
import {
  freshCsrf,
  lifecycleChallengeSchema,
  statusFromError,
} from '../../lifecycle'
import { useNow } from '../../use-now'

type Step = 'request' | 'verify' | 'done'

export function ForgotPasswordForm() {
  const [step, setStep] = useState<Step>('request')
  const [mobile, setMobile] = useState('')
  const [pendingMobile, setPendingMobile] = useState('')
  const [code, setCode] = useState('')
  const [password, setPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [expiresAt, setExpiresAt] = useState(0)
  const [resendAt, setResendAt] = useState(0)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const now = useNow(step === 'verify')

  const expiresRemaining = remainingSeconds(expiresAt, now)
  const resendRemaining = remainingSeconds(resendAt, now)

  async function requestCode(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy) return
    setError('')
    setNotice('')
    const trimmed = mobile.trim()
    if (!trimmed) {
      setError('شماره موبایل را وارد کنید.')
      return
    }
    setBusy(true)
    try {
      const csrf = await freshCsrf()
      const challenge = lifecycleChallengeSchema.parse(
        await panelRequest('recovery/request', 'POST', csrf, {
          mobile: trimmed,
        })
      )
      const createdAt = Date.now()
      setPendingMobile(trimmed)
      setExpiresAt(createdAt + challenge.expires_in * 1000)
      setResendAt(createdAt + challenge.resend_after * 1000)
      setCode('')
      setPassword('')
      setConfirmPassword('')
      setStep('verify')
      setNotice(
        'اگر حسابی با این شماره وجود داشته باشد، کد بازیابی برایش پیامک می‌شود.'
      )
    } catch (err) {
      setError(authErrorMessage(statusFromError(err), 'recovery'))
    } finally {
      setBusy(false)
    }
  }

  async function resendCode() {
    if (busy || resendRemaining > 0) return
    setBusy(true)
    setError('')
    setNotice('')
    try {
      const csrf = await freshCsrf()
      const challenge = lifecycleChallengeSchema.parse(
        await panelRequest('recovery/request', 'POST', csrf, {
          mobile: pendingMobile,
        })
      )
      const createdAt = Date.now()
      setExpiresAt(createdAt + challenge.expires_in * 1000)
      setResendAt(createdAt + challenge.resend_after * 1000)
      setCode('')
      setNotice(
        'اگر حسابی با این شماره وجود داشته باشد، کد بازیابی تازه پیامک می‌شود.'
      )
    } catch (err) {
      setError(authErrorMessage(statusFromError(err), 'recovery'))
    } finally {
      setBusy(false)
    }
  }

  async function resetPassword(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy) return
    setError('')
    setNotice('')
    const normalizedCode = digitsOnly(code)
    if (!/^[0-9]{6}$/.test(normalizedCode)) {
      setError('کد بازیابی باید شش رقم باشد.')
      return
    }
    if (password.length < 8 || password.length > 72) {
      setError('رمز عبور جدید باید بین ۸ تا ۷۲ نویسه باشد.')
      return
    }
    if (password !== confirmPassword) {
      setError('تکرار رمز عبور با رمز عبور جدید یکسان نیست.')
      return
    }
    if (expiresRemaining <= 0) {
      setError('اعتبار کد تمام شده است. کد تازه دریافت کنید.')
      return
    }
    setBusy(true)
    try {
      const csrf = await freshCsrf()
      await panelRequest('recovery/verify', 'POST', csrf, {
        code: normalizedCode,
        password,
      })
      setPassword('')
      setConfirmPassword('')
      setCode('')
      setStep('done')
    } catch (err) {
      setError(authErrorMessage(statusFromError(err), 'recovery-verify'))
    } finally {
      setBusy(false)
    }
  }

  if (step === 'done') {
    return (
      <div className='grid gap-4' data-testid='forgot-password-done'>
        <p
          role='status'
          className='rounded-md border border-emerald-300 bg-emerald-50 px-3 py-2 text-sm leading-6 text-emerald-900 dark:border-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-100'
        >
          رمز عبور با موفقیت تغییر کرد. همهٔ نشست‌های قبلی این حساب خارج شده‌اند؛
          اکنون با رمز جدید وارد شوید.
        </p>
        <Button asChild>
          <Link to='/sign-in'>رفتن به صفحهٔ ورود</Link>
        </Button>
      </div>
    )
  }

  if (step === 'verify') {
    return (
      <div className='grid gap-4' data-testid='forgot-password-verify-step'>
        <p className='text-muted-foreground text-sm leading-6' role='status'>
          {notice || 'کد بازیابی پیامک‌شده را وارد کنید.'}
          {expiresAt > 0 && (
            <>
              {' '}
              {expiresRemaining > 0
                ? `اعتبار کد: ${formatCountdown(expiresRemaining)}`
                : 'اعتبار کد تمام شده است.'}
            </>
          )}
        </p>
        <form className='grid gap-4' onSubmit={resetPassword} noValidate>
          <label className='grid gap-2 text-sm'>
            کد بازیابی
            <Input
              dir='ltr'
              name='code'
              inputMode='numeric'
              autoComplete='one-time-code'
              required
              maxLength={6}
              value={code}
              onChange={(event) => setCode(event.target.value)}
              className='text-center tracking-widest'
            />
          </label>
          <label className='grid gap-2 text-sm'>
            رمز عبور جدید (حداقل ۸ نویسه)
            <PasswordInput
              name='password'
              autoComplete='new-password'
              required
              minLength={8}
              maxLength={72}
              value={password}
              onChange={(event) => setPassword(event.target.value)}
            />
          </label>
          <label className='grid gap-2 text-sm'>
            تکرار رمز عبور جدید
            <PasswordInput
              name='confirm_password'
              autoComplete='new-password'
              required
              maxLength={72}
              value={confirmPassword}
              onChange={(event) => setConfirmPassword(event.target.value)}
            />
          </label>
          {error && (
            <p role='alert' className='text-destructive text-sm leading-6'>
              {error}
            </p>
          )}
          <Button type='submit' disabled={busy || expiresRemaining <= 0}>
            {busy ? 'در حال ثبت رمز جدید…' : 'ثبت رمز عبور جدید'}
          </Button>
          <div className='flex flex-wrap gap-2'>
            <Button
              type='button'
              variant='outline'
              disabled={busy || resendRemaining > 0}
              onClick={() => void resendCode()}
            >
              {resendRemaining > 0
                ? `ارسال دوباره کد تا ${formatCountdown(resendRemaining)}`
                : 'ارسال دوباره کد'}
            </Button>
            <Button
              type='button'
              variant='ghost'
              disabled={busy}
              onClick={() => {
                setStep('request')
                setError('')
                setNotice('')
                setCode('')
                setPassword('')
                setConfirmPassword('')
              }}
            >
              تغییر شماره موبایل
            </Button>
          </div>
        </form>
      </div>
    )
  }

  return (
    <form className='grid gap-4' onSubmit={requestCode} noValidate>
      <label className='grid gap-2 text-sm'>
        شماره موبایل حساب
        <Input
          dir='ltr'
          name='mobile'
          inputMode='tel'
          autoComplete='tel'
          required
          maxLength={25}
          value={mobile}
          onChange={(event) => setMobile(event.target.value)}
        />
      </label>
      <p className='text-muted-foreground text-xs leading-5'>
        کد بازیابی شش‌رقمی تا دو دقیقه اعتبار دارد و برای هر شماره حداکثر چند
        بار در بازهٔ محدود ارسال می‌شود.
      </p>
      {error && (
        <p role='alert' className='text-destructive text-sm leading-6'>
          {error}
        </p>
      )}
      <Button type='submit' disabled={busy}>
        {busy ? 'در حال ارسال کد…' : 'دریافت کد بازیابی'}
      </Button>
      <p className='text-muted-foreground text-center text-sm'>
        حساب ندارید؟{' '}
        <Link
          to='/sign-up'
          className='hover:text-primary underline underline-offset-4'
        >
          ثبت‌نام کنید
        </Link>
      </p>
    </form>
  )
}
