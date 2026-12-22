import { useState } from 'react'
import { panelRequest } from '@/stores/auth-store'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { PasswordInput } from '@/components/password-input'

type Fields = {
  from?: string
  pattern_id?: number | string
  variable?: string
  format?: string
}

export function OtpSettings({
  initial,
  csrf,
  setup = false,
}: {
  initial: Fields
  csrf: string
  setup?: boolean
}) {
  const [busy, setBusy] = useState(false)
  const [feedback, setFeedback] = useState<{
    message: string
    error: boolean
  } | null>(null)
  return (
    <form
      className='grid gap-4 text-sm'
      onSubmit={async (e) => {
        e.preventDefault()
        if (busy) return
        const form = e.currentTarget
        const values = Object.fromEntries(new FormData(form))
        setBusy(true)
        setFeedback(null)
        try {
          await panelRequest(
            setup ? 'setup' : 'settings/otp',
            setup ? 'POST' : 'PUT',
            csrf,
            values
          )
          if (setup) window.location.replace('/')
          else {
            setFeedback({
              message:
                'تنظیمات ذخیره شد. اتصال به حساب قم اس‌ام‌اس برقرار است.',
              error: false,
            })
            for (const field of form.querySelectorAll<HTMLInputElement>(
              'input[name=password],input[name=token]'
            ))
              field.value = ''
          }
        } catch (err) {
          const status = err instanceof Error ? err.message : ''
          setFeedback({
            message:
              status === '503'
                ? 'استعلام اعتبار انجام نشد. توکن و اتصال به قم اس‌ام‌اس را بررسی کنید.'
                : status === '403'
                  ? 'مجوز یا رمز عبور واردشده معتبر نیست.'
                  : status === '429'
                    ? 'تعداد درخواست‌ها زیاد است. کمی بعد تلاش کنید.'
                    : status === '419'
                      ? 'نشست منقضی شده است. صفحه را تازه کنید و دوباره تلاش کنید.'
                      : status === '422'
                        ? 'مقادیر واردشده معتبر نیستند؛ فیلدها را بررسی کنید.'
                        : 'ذخیره انجام نشد. اتصال به سرور و فیلدها را بررسی کنید.',
            error: true,
          })
        } finally {
          setBusy(false)
        }
      }}
    >
      {setup && (
        <>
          <label className='grid gap-1.5'>
            کلید یک‌بارۀ نصب
            <PasswordInput
              name='setup_key'
              dir='ltr'
              required
              autoComplete='off'
            />
            <span className='text-muted-foreground text-xs'>
              از فایل setup_key روی رایانهٔ میزبان بردارید.
            </span>
          </label>
          <label className='grid gap-1.5'>
            شماره موبایل مدیر
            <Input
              name='mobile'
              dir='ltr'
              inputMode='tel'
              autoComplete='username'
              required
            />
          </label>
          <div className='grid gap-3 sm:grid-cols-2'>
            <label className='grid gap-1.5'>
              رمز مدیر (حداقل ۱۲ نویسه)
              <PasswordInput
                name='password'
                required
                autoComplete='new-password'
                minLength={12}
                maxLength={72}
              />
            </label>
            <label className='grid gap-1.5'>
              تکرار رمز
              <PasswordInput
                name='password_confirmation'
                required
                autoComplete='new-password'
                minLength={12}
                maxLength={72}
              />
            </label>
          </div>
        </>
      )}
      <fieldset className='grid gap-3 rounded-lg border p-4'>
        <legend className='px-1 font-semibold'>قم اس‌ام‌اس · API v3</legend>
        <label className='grid gap-1.5'>
          توکن دسترسی {setup ? '' : '(برای تعویض)'}
          <PasswordInput
            name='token'
            required={setup}
            dir='ltr'
            autoComplete='off'
            placeholder={setup ? '' : 'خالی بگذارید تا توکن فعلی حفظ شود'}
          />
          {!setup && (
            <span className='text-muted-foreground text-xs'>
              توکن ذخیره‌شده هرگز به مرورگر برگردانده نمی‌شود؛ خالی گذاشتن آن
              توکن فعلی را حفظ می‌کند.
            </span>
          )}
        </label>
        <div className='grid grid-cols-2 gap-3'>
          <label className='grid min-w-0 gap-1.5'>
            خط فرستنده
            <Input required dir='ltr' name='from' defaultValue={initial.from} />
          </label>
          <label className='grid min-w-0 gap-1.5'>
            شماره الگو
            <Input
              required
              dir='ltr'
              name='pattern_id'
              type='number'
              min='1'
              defaultValue={initial.pattern_id}
            />
          </label>
        </div>
        <label className='grid gap-1.5'>
          نام متغیر کد
          <Input
            required
            dir='ltr'
            name='variable'
            defaultValue={initial.variable}
          />
        </label>
        <label className='grid gap-1.5'>
          ساختار پارامتر پیام
          <select
            name='format'
            className='bg-background rounded-md border p-2'
            defaultValue={initial.format ?? 'string'}
          >
            <option value='string'>رشتهٔ JSON</option>
            <option value='object'>شیء JSON</option>
          </select>
        </label>
      </fieldset>
      {!setup && (
        <label className='grid gap-1.5'>
          تأیید با رمز فعلی
          <PasswordInput
            required
            name='password'
            autoComplete='current-password'
          />
          <span className='text-muted-foreground text-xs'>
            تأیید مجدد رمز عبور برای تغییر تنظیمات حساس است و عامل دوم ورود
            محسوب نمی‌شود.
          </span>
        </label>
      )}
      {feedback && (
        <p
          role={feedback.error ? 'alert' : 'status'}
          className={
            feedback.error ? 'text-destructive text-sm' : 'text-sm'
          }
        >
          {feedback.message}
        </p>
      )}
      <Button disabled={busy} aria-busy={busy}>
        {busy
          ? 'در حال بررسی اتصال…'
          : setup
            ? 'بررسی اتصال و ساخت حساب مدیر'
            : 'بررسی اتصال و ذخیره'}
      </Button>
    </form>
  )
}
