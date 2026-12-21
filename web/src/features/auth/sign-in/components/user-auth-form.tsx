import { useState } from 'react'
import { panelRequest, sessionSchema } from '@/stores/auth-store'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { PasswordInput } from '@/components/password-input'

export function UserAuthForm() {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [verify, setVerify] = useState(false)
  const [mobile, setMobile] = useState('')
  return (
    <form
      className='grid gap-5'
      onSubmit={async (e) => {
        e.preventDefault()
        const form = e.currentTarget
        const data = Object.fromEntries(new FormData(form))
        setBusy(true)
        setError('')
        try {
          const { csrf } = await panelRequest('csrf')
          if (verify) {
            sessionSchema.parse(
              await panelRequest('login/verify', 'POST', csrf, data)
            )
            window.location.replace('/')
          } else {
            await panelRequest('login', 'POST', csrf, data)
            setMobile(String(data.mobile))
            form.reset()
            setVerify(true)
          }
        } catch (err) {
          const status = err instanceof Error ? err.message : ''
          if (!['401', '419', '422', '429', '503'].includes(status)) {
            setError('ارتباط با سرویس برقرار نشد. کمی بعد دوباره تلاش کنید.')
            return
          }
          setError(
            status === '429'
              ? 'تعداد درخواست‌ها زیاد است. برای ارسال مجدد حداقل یک دقیقه صبر کنید.'
              : status === '503'
                ? 'ارسال پیامک تأیید نشد. کمی بعد دوباره تلاش کنید.'
                : status === '419'
                  ? 'نشست منقضی شد. صفحه را تازه کنید.'
                  : verify
                    ? 'کد نادرست یا منقضی است. پس از سه تلاش ناموفق باید کد تازه بگیرید.'
                    : 'شماره موبایل یا رمز عبور معتبر نیست.'
          )
        } finally {
          setBusy(false)
        }
      }}
    >
      {verify ? (
        <div className='grid gap-3'>
          <label className='grid gap-2 text-sm'>
            کد پیامک‌شده به <bdi>{mobile}</bdi>
            <Input
              dir='ltr'
              name='code'
              inputMode='numeric'
              autoComplete='one-time-code'
              required
              pattern='[0-9۰-۹٠-٩]{6}'
              maxLength={6}
              className='text-center tracking-widest'
            />
          </label>
          <p className='text-muted-foreground text-xs'>
            کد شش‌رقمی تا دو دقیقه معتبر است.
          </p>
        </div>
      ) : (
        <>
          <label className='grid gap-2 text-sm'>
            شماره موبایل
            <Input
              dir='ltr'
              name='mobile'
              inputMode='tel'
              autoComplete='username'
              required
              defaultValue={mobile}
              maxLength={25}
            />
          </label>
          <label className='grid gap-2 text-sm'>
            رمز عبور
            <PasswordInput
              name='password'
              autoComplete='current-password'
              required
              maxLength={72}
            />
          </label>
        </>
      )}
      {error && (
        <p role='alert' className='text-destructive text-sm'>
          {error}
        </p>
      )}
      <Button disabled={busy}>
        {busy ? 'در حال بررسی…' : verify ? 'تأیید کد و ورود' : 'دریافت کد ورود'}
      </Button>
      {verify && (
        <Button
          type='button'
          variant='ghost'
          disabled={busy}
          onClick={() => {
            setVerify(false)
            setError('')
          }}
        >
          تغییر شماره یا درخواست کد جدید
        </Button>
      )}
    </form>
  )
}
