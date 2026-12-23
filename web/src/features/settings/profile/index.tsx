import { Link } from '@tanstack/react-router'
import { LayoutDashboard, Settings as SettingsIcon } from 'lucide-react'
import { maskAccountId } from '@/stores/auth-store'
import { usePanelSession } from '@/features/auth/session-context'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { ContentSection } from '../components/content-section'

export function SettingsProfile() {
  const session = usePanelSession()
  const roleLabel = session.role === 'admin' ? 'مدیر' : 'مشتری'
  const accountLabel = maskAccountId(
    session.account_id ?? session.actor_id
  )
  return (
    <ContentSection
      title='پروفایل'
      desc='اطلاعات پایهٔ نشست فعلی؛ ویرایش پروفایل در این نسخه فقط خواندنی است.'
    >
      <div className='grid min-w-0 gap-4'>
        <Card className='min-w-0'>
          <CardHeader>
            <CardTitle className='text-base'>اطلاعات نشست</CardTitle>
            <CardDescription>
              این اطلاعات از نشست مجاز سرور خوانده شده و شامل توکن، رمز یا راز
              دیگری نیست.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <dl className='grid gap-3 text-sm'>
              <div className='grid gap-1'>
                <dt className='text-muted-foreground'>نقش</dt>
                <dd className='font-medium'>{roleLabel}</dd>
              </div>
              <div className='grid gap-1'>
                <dt className='text-muted-foreground'>شناسهٔ کاربر</dt>
                <dd>
                  <bdi dir='ltr' className='font-mono text-xs break-all'>
                    {session.actor_id}
                  </bdi>
                </dd>
              </div>
              <div className='grid gap-1'>
                <dt className='text-muted-foreground'>
                  حساب مرتبط (ماسک‌شده)
                </dt>
                <dd>
                  <bdi dir='ltr' className='font-mono'>
                    {accountLabel}
                  </bdi>
                </dd>
              </div>
              <div className='grid gap-1'>
                <dt className='text-muted-foreground'>حالت پشتیبانی</dt>
                <dd>
                  {session.support_id
                    ? 'فعال — دسترسی مدیریتی محدود است'
                    : 'غیرفعال'}
                </dd>
              </div>
              <div className='grid gap-1'>
                <dt className='text-muted-foreground'>وضعیت نشست</dt>
                <dd>فعال و تأییدشده با سرور</dd>
              </div>
            </dl>
          </CardContent>
        </Card>
        <div className='flex flex-wrap gap-2'>
          <Button
            asChild
            variant='outline'
            className='min-h-11 sm:min-h-9'
          >
            <Link to='/settings'>
              <SettingsIcon aria-hidden='true' className='size-4' />
              بازگشت به مرکز تنظیمات
            </Link>
          </Button>
          <Button
            asChild
            variant='outline'
            className='min-h-11 sm:min-h-9'
          >
            <Link to='/'>
              <LayoutDashboard aria-hidden='true' className='size-4' />
              بازگشت به داشبورد
            </Link>
          </Button>
        </div>
      </div>
    </ContentSection>
  )
}
