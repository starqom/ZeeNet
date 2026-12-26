import { useState } from 'react'
import { otpSettingsPayload, previewOtp } from '@/shared/auth'
import {
  otpSettingsSchema,
  panelRequest,
  type OtpSettingsValues,
} from '@/stores/auth-store'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'
import { PasswordInput } from '@/components/password-input'

const DEFAULT_TEMPLATE = 'کد ورود شما: {code}'

type Fields = {
  enabled?: boolean
  from?: string | null
  mode?: string | null
  pattern_id?: number | string | null
  variable?: string | null
  format?: string | null
  template?: string | null
}

type Values = {
  enabled: boolean
  from: string
  mode: 'pattern' | 'text'
  pattern_id: string
  variable: string
  format: 'string' | 'object'
  template: string
}

function normalize(initial: Fields): Values {
  return {
    enabled: initial.enabled ?? true,
    from: typeof initial.from === 'string' ? initial.from : '',
    mode: initial.mode === 'text' ? 'text' : 'pattern',
    pattern_id:
      initial.pattern_id === undefined || initial.pattern_id === null
        ? ''
        : String(initial.pattern_id),
    variable:
      typeof initial.variable === 'string' && initial.variable !== ''
        ? initial.variable
        : 'verification-code',
    format: initial.format === 'object' ? 'object' : 'string',
    template:
      typeof initial.template === 'string' && initial.template !== ''
        ? initial.template
        : DEFAULT_TEMPLATE,
  }
}

export function OtpSettings({
  initial,
  csrf,
  setup = false,
  onSaved,
}: {
  initial: Fields
  csrf: string
  setup?: boolean
  onSaved?: (settings: OtpSettingsValues) => void
}) {
  const [values, setValues] = useState<Values>(() => normalize(initial))
  const [busy, setBusy] = useState(false)
  const [feedback, setFeedback] = useState<{
    message: string
    error: boolean
  } | null>(null)
  return (
    <form
      className='grid min-w-0 gap-4 text-sm'
      onSubmit={async (e) => {
        e.preventDefault()
        if (busy) return
        const form = e.currentTarget
        const raw = Object.fromEntries(new FormData(form))
        setBusy(true)
        setFeedback(null)
        try {
          if ((e.nativeEvent as SubmitEvent).submitter?.id === 'test-otp') {
            if (
              !window.confirm(
                'یک پیامک واقعی با تنظیمات ذخیره‌شده فقط به موبایل مدیر اصلی ارسال شود؟'
              )
            )
              return
            await panelRequest('settings/otp/test', 'POST', csrf, {
              password: String(raw.password ?? ''),
            })
            setFeedback({
              message:
                'درخواست آزمایشی پذیرفته شد. دریافت را روی گوشی بررسی کنید.',
              error: false,
            })
            return
          }
          const settings = {
            ...otpSettingsPayload(values),
            provider: 'qmsms',
            enabled: values.enabled,
          }
          if (
            !values.enabled &&
            !window.confirm(
              'ورود پیامکی متوقف خواهد شد. پیش از خروج ارسال را دوباره فعال کنید. ادامه می‌دهید؟'
            )
          )
            return
          const result = await panelRequest(
            setup ? 'setup' : 'settings/otp',
            setup ? 'POST' : 'PUT',
            csrf,
            setup
              ? { ...raw, ...settings }
              : {
                  ...settings,
                  token: String(raw.token ?? ''),
                  password: String(raw.password ?? ''),
                }
          )
          if (setup) window.location.replace('/')
          else {
            const saved = otpSettingsSchema.parse(result)
            setValues(normalize(saved))
            onSaved?.(saved)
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
                ? 'پذیرش درخواست تأیید نشد. پیش از تکرار، وضعیت ارسال و تنظیمات را بررسی کنید.'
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
          <label className='grid min-w-0 gap-1.5'>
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
          <label className='grid min-w-0 gap-1.5'>
            شماره موبایل مدیر
            <Input
              name='mobile'
              dir='ltr'
              inputMode='tel'
              autoComplete='username'
              required
            />
          </label>
          <div className='grid min-w-0 gap-3 sm:grid-cols-2'>
            <label className='grid min-w-0 gap-1.5'>
              رمز مدیر (حداقل ۱۲ نویسه)
              <PasswordInput
                name='password'
                required
                autoComplete='new-password'
                minLength={12}
                maxLength={72}
              />
            </label>
            <label className='grid min-w-0 gap-1.5'>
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
      <fieldset className='grid min-w-0 gap-3 rounded-lg border p-4'>
        <label className='grid gap-1'>
          سرویس‌دهنده
          <select name='provider' defaultValue='qmsms'>
            <option value='qmsms'>قم اس‌ام‌اس</option>
          </select>
        </label>
        {!setup && (
          <label className='flex items-center gap-2'>
            <input
              type='checkbox'
              name='enabled'
              checked={values.enabled}
              onChange={(event) =>
                setValues({ ...values, enabled: event.target.checked })
              }
            />
            ارسال واقعی کد ورود
          </label>
        )}
        <legend className='px-1 font-semibold'>قم اس‌ام‌اس · API v3</legend>
        <label className='grid min-w-0 gap-1.5'>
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
        <label className='grid min-w-0 gap-1.5'>
          روش ارسال کد ورود
          <select
            name='mode'
            value={values.mode}
            onChange={(event) =>
              setValues((current) => ({
                ...current,
                mode: event.target.value === 'text' ? 'text' : 'pattern',
              }))
            }
            className='bg-background w-full min-w-0 rounded-md border p-2'
          >
            <option value='pattern'>ارسال با الگوی پیامک (Pattern)</option>
            <option value='text'>ارسال با متن دلخواه پیامک</option>
          </select>
          <span className='text-muted-foreground text-xs'>
            {values.mode === 'pattern'
              ? 'کد شش‌رقمی در متغیر تعیین‌شده و با الگوی ثبت‌شدهٔ قم اس‌ام‌اس ارسال می‌شود.'
              : 'متن پیامک با جای‌گذاری کد شش‌رقمی به‌جای {code} ارسال می‌شود.'}
          </span>
        </label>
        <div className='grid min-w-0 gap-3 sm:grid-cols-2'>
          <label className='grid min-w-0 gap-1.5'>
            خط فرستنده
            <Input
              required
              dir='ltr'
              name='from'
              value={values.from}
              onChange={(event) =>
                setValues((current) => ({
                  ...current,
                  from: event.target.value,
                }))
              }
            />
          </label>
          <label className='grid min-w-0 gap-1.5'>
            نام متغیر کد ورود
            <Input
              required
              dir='ltr'
              name='variable'
              value={values.variable}
              onChange={(event) =>
                setValues((current) => ({
                  ...current,
                  variable: event.target.value,
                }))
              }
            />
            <span className='text-muted-foreground text-xs'>
              پیش‌فرض <bdi dir='ltr'>verification-code</bdi> است و در حالت الگو
              استفاده می‌شود؛ می‌توانید آن را تغییر دهید.
            </span>
          </label>
        </div>
        {values.mode === 'pattern' ? (
          <div className='grid min-w-0 gap-3 sm:grid-cols-2'>
            <label className='grid min-w-0 gap-1.5'>
              شماره الگو
              <Input
                required
                dir='ltr'
                name='pattern_id'
                type='number'
                min='1'
                value={values.pattern_id}
                onChange={(event) =>
                  setValues((current) => ({
                    ...current,
                    pattern_id: event.target.value,
                  }))
                }
              />
            </label>
            <label className='grid min-w-0 gap-1.5'>
              ساختار پارامتر پیام الگو
              <select
                required
                name='format'
                className='bg-background w-full min-w-0 rounded-md border p-2'
                value={values.format}
                onChange={(event) =>
                  setValues((current) => ({
                    ...current,
                    format:
                      event.target.value === 'object' ? 'object' : 'string',
                  }))
                }
              >
                <option value='string'>رشتهٔ JSON</option>
                <option value='object'>شیء JSON</option>
              </select>
            </label>
          </div>
        ) : (
          <label className='grid min-w-0 gap-1.5'>
            متن دلخواه پیامک کد ورود
            <Textarea
              required
              name='template'
              rows={3}
              maxLength={500}
              dir='auto'
              value={values.template}
              onChange={(event) =>
                setValues((current) => ({
                  ...current,
                  template: event.target.value,
                }))
              }
              placeholder={DEFAULT_TEMPLATE}
            />
            <span className='text-muted-foreground text-xs'>
              جای‌نگهدار <bdi dir='ltr'>{'{' + values.variable + '}'}</bdi> یا{' '}
              <bdi dir='ltr'>{'{code}'}</bdi> را درج کنید. هنگام ارسال با کد
              شش‌رقمی ورود جایگزین می‌شود.
            </span>
          </label>
        )}
        <output
          data-testid='otp-preview'
          role='note'
          className='break-words whitespace-pre-wrap'
        >
          پیش‌نمایش نمونه‌ —{' '}
          {values.mode === 'text'
            ? previewOtp(values.template, values.variable) ||
              'جای‌نگهدار نامعتبر است'
            : values.variable + ' = 123456'}
        </output>
      </fieldset>
      {!setup && (
        <label className='grid min-w-0 gap-1.5'>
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
          className={feedback.error ? 'text-destructive text-sm' : 'text-sm'}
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
      {!setup && (
        <Button
          variant='outline'
          type='submit'
          id='test-otp'
          disabled={busy || !values.enabled}
        >
          آزمون ارسال با تنظیمات ذخیره‌شده
        </Button>
      )}
    </form>
  )
}
