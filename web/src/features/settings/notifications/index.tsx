import { Link } from '@tanstack/react-router'
import { Bell, LayoutDashboard, Settings as SettingsIcon } from 'lucide-react'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { ContentSection } from '../components/content-section'

export function SettingsNotifications() {
  return (
    <ContentSection
      title='اعلان‌ها'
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
              <Bell aria-hidden='true' className='size-5' />
              در حال ساخت
            </CardTitle>
            <CardDescription className='leading-6'>
              تنظیم اعلان‌ها هنوز فعال نیست؛ در این صفحه هیچ اعلانی ارسال یا
              ذخیره نمی‌شود و تنظیمات ناقصی نمایش داده نمی‌شود.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <p className='text-muted-foreground text-sm leading-6'>
              پس از آماده‌شدن، ترجیحات اعلان در همین صفحه و با پشتیبانی سرور در
              دسترس خواهد بود.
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
