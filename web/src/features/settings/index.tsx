import { Link, Outlet } from '@tanstack/react-router'
import {
  Bell,
  LayoutDashboard,
  MessageSquareText,
  Settings as SettingsIcon,
  ShieldCheck,
  UserRound,
} from 'lucide-react'
import { Separator } from '@/components/ui/separator'
import { Button } from '@/components/ui/button'
import { Header } from '@/components/layout/header'
import { Main } from '@/components/layout/main'
import { ThemeSwitch } from '@/components/theme-switch'
import { usePanelSession } from '@/features/auth/session-context'
import { SidebarNav } from './components/sidebar-nav'

export function Settings() {
  const session = usePanelSession()
  const canConfigureOtp =
    session.role === 'admin' && session.can_configure && !session.support_id
  const sidebarNavItems = [
    {
      title: 'پروفایل',
      href: '/settings/profile',
      icon: <UserRound size={18} aria-hidden='true' />,
    },
    {
      title: 'مرکز تنظیمات',
      href: '/settings',
      icon: <SettingsIcon size={18} aria-hidden='true' />,
    },
    {
      title: 'امنیت حساب',
      href: '/settings/account',
      icon: <ShieldCheck size={18} aria-hidden='true' />,
      badge: 'در حال ساخت',
    },
    {
      title: 'اعلان‌ها',
      href: '/settings/notifications',
      icon: <Bell size={18} aria-hidden='true' />,
      badge: 'در حال ساخت',
    },
    ...(canConfigureOtp
      ? [
          {
            title: 'پیامک ورود',
            href: '/settings/otp',
            icon: <MessageSquareText size={18} aria-hidden='true' />,
          },
        ]
      : []),
  ]

  return (
    <>
      <Header>
        <div className='ms-auto'>
          <ThemeSwitch />
        </div>
      </Header>

      <Main>
        <div className='flex flex-wrap items-start justify-between gap-3'>
          <div className='min-w-0 space-y-0.5'>
            <h1 className='text-2xl font-bold tracking-tight md:text-3xl'>
              مرکز تنظیمات
            </h1>
            <p className='text-muted-foreground text-sm leading-6'>
              مدیریت حساب کاربری، امنیت و اعلان‌ها؛ بخش‌های آماده و در حال ساخت
              به‌صورت صریح مشخص شده‌اند.
            </p>
          </div>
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
        <Separator className='my-4 lg:my-6' />
        <div className='flex min-w-0 flex-1 flex-col gap-4 lg:flex-row lg:gap-8'>
          <aside className='top-0 min-w-0 lg:sticky lg:w-1/5'>
            <SidebarNav items={sidebarNavItems} />
          </aside>
          <div className='min-w-0 w-full'>
            <Outlet />
          </div>
        </div>
      </Main>
    </>
  )
}
