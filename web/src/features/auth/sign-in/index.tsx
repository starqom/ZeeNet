import { useQuery } from '@tanstack/react-query'
import { Link } from '@tanstack/react-router'
import { panelRequest } from '@/stores/auth-store'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { AuthLayout } from '../auth-layout'
import { OtpSettings } from '../otp-settings'
import { UserAuthForm } from './components/user-auth-form'

export function SignIn() {
  const query = useQuery({
    queryKey: ['csrf'],
    queryFn: () => panelRequest('csrf'),
    retry: false,
    refetchOnWindowFocus: false,
  })
  const first = query.data?.setup
  return (
    <AuthLayout>
      <Card className='gap-5'>
        <CardHeader>
          <CardTitle className='text-xl'>
            {first ? 'راه‌اندازی زی‌نت' : 'ورود به زی‌نت'}
          </CardTitle>
          <CardDescription className='leading-6'>
            {first
              ? 'حساب مدیر اصلی و سرویس پیامک را یک بار تنظیم کنید.'
              : 'پس از تأیید شماره موبایل و رمز عبور، کد ورود برایتان پیامک می‌شود.'}
          </CardDescription>
        </CardHeader>
        <CardContent>
          {query.isPending ? (
            'در حال اتصال…'
          ) : query.isError ? (
            <Button onClick={() => query.refetch()}>تلاش مجدد</Button>
          ) : first ? (
            <OtpSettings
              setup
              csrf={query.data.csrf}
              initial={query.data.defaults}
            />
          ) : (
            <div className='grid gap-4'>
              <UserAuthForm />
              <div className='text-muted-foreground flex flex-wrap justify-between gap-2 text-sm'>
                <Link
                  to='/sign-up'
                  className='hover:text-primary underline underline-offset-4'
                >
                  ساخت حساب کاربری
                </Link>
                <Link
                  to='/forgot-password'
                  className='hover:text-primary underline underline-offset-4'
                >
                  بازیابی رمز عبور
                </Link>
              </div>
            </div>
          )}
        </CardContent>
      </Card>
    </AuthLayout>
  )
}
