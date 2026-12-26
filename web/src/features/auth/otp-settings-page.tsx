import { useQuery, useQueryClient } from '@tanstack/react-query'
import { otpSettingsSchema, panelRequest } from '@/stores/auth-store'
import { usePanelSession } from '@/features/auth/session-context'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { OtpSettings } from './otp-settings'

export function OtpSettingsPage() {
  const session = usePanelSession()
  const queryClient = useQueryClient()
  const allowed =
    session.role === 'admin' && session.can_configure && !session.support_id
  const queryKey = ['otp-settings', session.actor_id, session.csrf]
  const settings = useQuery({
    queryKey,
    queryFn: async ({ signal }) =>
      otpSettingsSchema.parse(
        await panelRequest(
          'settings/otp',
          'GET',
          undefined,
          undefined,
          undefined,
          signal
        )
      ),
    enabled: allowed,
    retry: false,
    gcTime: 0,
    staleTime: 0,
  })

  return (
    <section aria-labelledby='otp-settings-title' className='grid min-w-0 gap-4'>
      <div className='grid gap-1'>
        <h2 id='otp-settings-title' className='text-xl font-bold tracking-tight'>
          تنظیمات پیامک ورود
        </h2>
        <p className='text-muted-foreground text-sm leading-6'>
          روش ارسال (الگوی پیامک یا متن دلخواه)، خط فرستنده، نام متغیر کد ورود و
          توکن سرویس قم اس‌ام‌اس.
        </p>
      </div>
      {!allowed ? (
        <Card role='alert' className='max-w-xl'>
          <CardHeader>
            <CardTitle>دسترسی مجاز نیست</CardTitle>
            <CardDescription className='leading-6'>
              این بخش فقط برای مدیر اصلی و خارج از حالت پشتیبانی در دسترس است.
              برای بازگشت از منوی کنار صفحه استفاده کنید.
            </CardDescription>
          </CardHeader>
        </Card>
      ) : settings.isPending ? (
        <p role='status' className='text-muted-foreground text-sm'>
          در حال دریافت تنظیمات…
        </p>
      ) : settings.isError ? (
        <Card role='alert' className='max-w-xl'>
          <CardHeader>
            <CardTitle>دریافت تنظیمات ممکن نشد</CardTitle>
            <CardDescription className='leading-6'>
              {settings.error instanceof Error &&
              settings.error.message === '403'
                ? 'دسترسی این نشست به تنظیمات پیامک ورود مجاز نیست.'
                : 'اتصال به سرور یا وضعیت نشست را بررسی کنید و دوباره تلاش کنید.'}
            </CardDescription>
          </CardHeader>
          <CardContent>
            <Button onClick={() => void settings.refetch()}>
              تلاش دوباره
            </Button>
          </CardContent>
        </Card>
      ) : (
        <Card className='max-w-xl'>
          <CardHeader>
            <CardTitle>تنظیمات فعلی</CardTitle>
            <CardDescription className='leading-6'>
              توکن دسترسی هرگز در پاسخ سرور یا صفحه نمایش داده نمی‌شود.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <OtpSettings
              initial={settings.data}
              csrf={session.csrf}
              onSaved={(saved) => queryClient.setQueryData(queryKey, saved)}
            />
          </CardContent>
        </Card>
      )}
    </section>
  )
}
