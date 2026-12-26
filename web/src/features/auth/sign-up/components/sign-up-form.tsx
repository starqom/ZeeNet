import { useState } from 'react'
import { Link } from '@tanstack/react-router'
import { panelRequest, sessionSchema } from '@/stores/auth-store'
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

type Step = 'details' | 'verify'

export function SignUpForm() {
  const [step, setStep] = useState<Step>('details')
  const [mobile, setMobile] = useState('')
  const [pendingMobile, setPendingMobile] = useState('')
  const [password, setPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [code, setCode] = useState('')
  const [expiresAt, setExpiresAt] = useState(0)
  const [resendAt, setResendAt] = useState(0)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const now = useNow(step === 'verify')

  const expiresRemaining = remainingSeconds(expiresAt, now)
  const resendRemaining = remainingSeconds(resendAt, now)

  async function submitDetails(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy) return
    setError('')
    setNotice('')
    const trimmedMobile = mobile.trim()
    if (!trimmedMobile) {
      setError('شماره موبایل را وارد کنید.')
      return
    }
    if (password.length < 8 || password.length > 72) {
      setError('رمز عبور باید بین ۸ تا ۷۲ نویسه باشد.')
      return
    }
    if (password !== confirmPassword) {
      setError('تکرار رمز عبور با رمز عبور یکسان نیست.')
      return
    }
    setBusy(true)
    try {
      const csrf = await freshCsrf()
      const challenge = lifecycleChallengeSchema.parse(
        await panelRequest('register', 'POST', csrf, {
          mobile: trimmedMobile,
          password,
        })
      )
      const createdAt = Date.now()
      setPendingMobile(trimmedMobile)
      setExpiresAt(createdAt + challenge.expires_in * 1000)
      setResendAt(createdAt + challenge.resend_after * 1000)
      setCode('')
      setPassword('')
      setConfirmPassword('')
      setStep('verify')
    } catch (err) {
      setError(authErrorMessage(statusFromError(err), 'register'))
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
        await panelRequest('register/resend', 'POST', csrf, {
          mobile: pendingMobile,
        })
      )
      const createdAt = Date.now()
      setExpiresAt(createdAt + challenge.expires_in * 1000)
      setResendAt(createdAt + challenge.resend_after * 1000)
      setCode('')
      setNotice('کد تأیید تازه ارسال شد.')
    } catch (err) {
      setError(authErrorMessage(statusFromError(err), 'register-resend'))
    } finally {
      setBusy(false)
    }
  }

  async function verifyCode(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy) return
    setError('')
    setNotice('')
    const normalizedCode = digitsOnly(code)
    if (!/^[0-9]{6}$/.test(normalizedCode)) {
      setError('کد تأیید باید شش رقم باشد.')
      return
    }
    if (expiresRemaining <= 0) {
      setError('اعتبار کد تمام شده است. کد تازه دریافت کنید.')
      return
    }
    setBusy(true)
    try {
      const csrf = await freshCsrf()
      sessionSchema.parse(
        await panelRequest('register/verify', 'POST', csrf, {
          code: normalizedCode,
        })
      )
      window.location.replace('/')
    } catch (err) {
      setError(authErrorMessage(statusFromError(err), 'register-verify'))
      setBusy(false)
    }
  }

  if (step === 'verify') {
    return (
      <div className='grid gap-4' data-testid='sign-up-verify-step'>
        <p className='text-muted-foreground text-sm leading-6' role='status'>
          کد شش‌رقمی به <bdi dir='ltr'>{pendingMobile}</bdi> پیامک شد.
          {expiresRemaining > 0
            ? ` اعتبار کد: ${formatCountdown(expiresRemaining)}`
            : ' اعتبار کد تمام شده است.'}
        </p>
        <form className='grid gap-4' onSubmit={verifyCode} noValidate>
          <label className='grid gap-2 text-sm'>
            کد تأیید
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
          {error && (
            <p role='alert' className='text-destructive text-sm leading-6'>
              {error}
            </p>
          )}
          {notice && (
            <p role='status' className='text-sm leading-6 text-emerald-700 dark:text-emerald-400'>
              {notice}
            </p>
          )}
          <Button type='submit' disabled={busy || expiresRemaining <= 0}>
            {busy ? 'در حال بررسی…' : 'تأیید کد و ساخت حساب'}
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
                setStep('details')
                setError('')
                setNotice('')
                setCode('')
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
    <form className='grid gap-4' onSubmit={submitDetails} noValidate>
      <label className='grid gap-2 text-sm'>
        شماره موبایل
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
      <label className='grid gap-2 text-sm'>
        رمز عبور (حداقل ۸ نویسه)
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
        تکرار رمز عبور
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
      <Button type='submit' disabled={busy}>
        {busy ? 'در حال ارسال کد…' : 'دریافت کد تأیید'}
      </Button>
      <p className='text-muted-foreground text-center text-sm'>
        قبلاً ثبت‌نام کرده‌اید؟{' '}
        <Link
          to='/sign-in'
          className='hover:text-primary underline underline-offset-4'
        >
          ورود به حساب
        </Link>
      </p>
    </form>
  )
}
