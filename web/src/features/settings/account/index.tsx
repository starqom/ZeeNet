import { Link } from '@tanstack/react-router'
import { LayoutDashboard, Settings as SettingsIcon, ShieldCheck } from 'lucide-react'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { ContentSection } from '../components/content-section'

export function SettingsAccount() {
  return (
    <ContentSection
      title='امنیت حساب'
      desc='این بخش هنوز آماده نیست و به‌صورت صریح در حال ساخت است.'
    >
      <div className='grid min-w-0 gap-4'>
        <Card
          role='status'
          data-construction='true'
          className='max-w-xl border-dashed'
        >
          <CardHeader>
            <CardTitle className='flex items-center gap-2 text-base'>
              <ShieldCheck aria-hidden='true' className='size-5' />
              در حال ساخت
            </CardTitle>
            <CardDescription className='leading-6'>
              امنیت حساب هنوز در دسترس نیست؛ تا زمان آماده‌شدن، هیچ تغییر رمز،
              نشست یا ورود دومرحله‌ای از این صفحه اعمال نمی‌شود.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <p className='text-muted-foreground text-sm leading-6'>
              برای مشاهدهٔ اطلاعات فعلی نشست از صفحهٔ پروفایل استفاده کنید.
            </p>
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
