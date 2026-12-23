import { Link } from '@tanstack/react-router'
import {
  Bell,
  ChevronLeft,
  MessageSquareText,
  ShieldCheck,
  UserRound,
} from 'lucide-react'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { usePanelSession } from '@/features/auth/session-context'

type SettingsSection = {
  href: string
  title: string
  desc: string
  status: 'آماده' | 'در حال ساخت'
  icon: React.ReactNode
}

export function SettingsHub() {
  const session = usePanelSession()
  const canConfigureOtp =
    session.role === 'admin' && session.can_configure && !session.support_id
  const sections: SettingsSection[] = [
    {
      href: '/settings/profile',
      title: 'پروفایل',
      desc: 'مشاهدهٔ اطلاعات پایهٔ نشست و نقش فعلی؛ فقط خواندنی.',
      status: 'آماده',
      icon: <UserRound aria-hidden='true' className='size-5' />,
    },
    {
      href: '/settings/account',
      title: 'امنیت حساب',
      desc: 'تغییر رمز و تنظیمات ورود دومرحله‌ای هنوز فعال نشده است.',
      status: 'در حال ساخت',
      icon: <ShieldCheck aria-hidden='true' className='size-5' />,
    },
    {
      href: '/settings/notifications',
      title: 'اعلان‌ها',
      desc: 'ترجیحات اعلان هنوز قابل تنظیم نیست.',
      status: 'در حال ساخت',
      icon: <Bell aria-hidden='true' className='size-5' />,
    },
    ...(canConfigureOtp
      ? [
          {
            href: '/settings/otp',
            title: 'پیامک ورود',
            desc: 'خط فرستنده، الگو و توکن سرویس پیامک ورود مدیر.',
            status: 'آماده' as const,
            icon: (
              <MessageSquareText aria-hidden='true' className='size-5' />
            ),
          },
        ]
      : []),
  ]

  return (
    <section aria-labelledby='settings-hub-title' className='grid gap-4'>
      <div className='grid gap-1'>
        <h2 id='settings-hub-title' className='text-lg font-semibold'>
          صفحه‌های تنظیمات
        </h2>
        <p className='text-muted-foreground text-sm leading-6'>
          فهرست صفحه‌های قابل مشاهده در این محیط؛ وضعیت هر صفحه صریح است.
        </p>
      </div>
      <ul className='grid min-w-0 gap-3'>
        {sections.map((section) => (
          <li key={section.href} className='min-w-0'>
            <Card className='min-w-0'>
              <CardHeader className='gap-1'>
                <CardTitle className='flex flex-wrap items-center gap-2 text-base'>
                  {section.icon}
                  <span>{section.title}</span>
                  <span
                    className={
                      section.status === 'آماده'
                        ? 'rounded-full border px-2 py-0.5 text-xs font-normal'
                        : 'text-muted-foreground rounded-full border border-dashed px-2 py-0.5 text-xs font-normal'
                    }
                    data-section-status={
                      section.status === 'آماده' ? 'ready' : 'under_construction'
                    }
                  >
                    {section.status}
                  </span>
                </CardTitle>
                <CardDescription className='leading-6'>
                  {section.desc}
                </CardDescription>
              </CardHeader>
              <CardContent>
                <Button
                  asChild
                  variant='outline'
                  className='min-h-11 sm:min-h-9'
                >
                  <Link to={section.href}>
                    مشاهدهٔ صفحهٔ {section.title}
                    <ChevronLeft aria-hidden='true' className='size-4' />
                  </Link>
                </Button>
              </CardContent>
            </Card>
          </li>
        ))}
      </ul>
    </section>
  )
}
