import { useQuery } from '@tanstack/react-query'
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
import { Header } from '@/components/layout/header'
import { Main } from '@/components/layout/main'
import { ThemeSwitch } from '@/components/theme-switch'
import { OtpSettings } from './otp-settings'

export function OtpSettingsPage() {
  const session = usePanelSession()
  const allowed =
    session.role === 'admin' && session.can_configure && !session.support_id
  const settings = useQuery({
    queryKey: ['otp-settings', session.actor_id, session.csrf],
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
    <>
      <Header>
        <div className='ms-auto'>
          <ThemeSwitch />
        </div>
      </Header>
      <Main>
        <div className='mb-5 grid gap-1'>
          <h1 className='text-2xl font-bold tracking-tight'>
            تنظیمات پیامک ورود
          </h1>
          <p className='text-muted-foreground text-sm'>
            خط فرستنده، شماره الگو، نام متغیر کد و توکن سرویس قم اس‌ام‌اس.
          </p>
        </div>
        {!allowed ? (
          <Card role='alert' className='max-w-xl'>
            <CardHeader>
              <CardTitle>دسترسی مجاز نیست</CardTitle>
              <CardDescription>
                این بخش فقط برای مدیر اصلی و خارج از حالت پشتیبانی در دسترس
                است. برای بازگشت از منوی کنار صفحه استفاده کنید.
              </CardDescription>
            </CardHeader>
          </Card>
        ) : settings.isPending ? (
          <p role='status'>در حال دریافت تنظیمات…</p>
        ) : settings.isError ? (
          <Card role='alert' className='max-w-xl'>
            <CardHeader>
              <CardTitle>دریافت تنظیمات ممکن نشد</CardTitle>
              <CardDescription>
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
              <CardDescription>
                توکن دسترسی هرگز در پاسخ سرور یا صفحه نمایش داده نمی‌شود.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <OtpSettings
                initial={settings.data}
                csrf={session.csrf}
              />
            </CardContent>
          </Card>
        )}
      </Main>
    </>
  )
}
