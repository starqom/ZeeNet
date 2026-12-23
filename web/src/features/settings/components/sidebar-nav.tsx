import { type JSX } from 'react'
import { useLocation, useNavigate, Link } from '@tanstack/react-router'
import { cn } from '@/lib/utils'
import { buttonVariants } from '@/components/ui/button'
import { ScrollArea } from '@/components/ui/scroll-area'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'

type SidebarNavItem = {
  href: string
  title: string
  icon: JSX.Element
  badge?: string
}

type SidebarNavProps = React.HTMLAttributes<HTMLElement> & {
  items: SidebarNavItem[]
}

export function SidebarNav({ className, items, ...props }: SidebarNavProps) {
  const { pathname } = useLocation()
  const navigate = useNavigate()
  const value = items.some((item) => item.href === pathname)
    ? pathname
    : '/settings'

  return (
    <>
      <div className='p-1 md:hidden'>
        <Select
          value={value}
          onValueChange={(next) => navigate({ to: next })}
        >
          <SelectTrigger
            className='h-11 w-full sm:w-60'
            aria-label='انتخاب بخش تنظیمات'
          >
            <SelectValue placeholder='انتخاب بخش تنظیمات' />
          </SelectTrigger>
          <SelectContent>
            {items.map((item) => (
              <SelectItem key={item.href} value={item.href}>
                <div className='flex min-w-0 items-center gap-x-2 px-1 py-1'>
                  <span className='shrink-0'>{item.icon}</span>
                  <span className='truncate'>{item.title}</span>
                  {item.badge && (
                    <span className='text-muted-foreground text-xs whitespace-nowrap'>
                      ({item.badge})
                    </span>
                  )}
                </div>
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>

      <ScrollArea
        orientation='horizontal'
        type='always'
        className='bg-background hidden w-full min-w-40 px-1 py-2 md:block'
      >
        <nav
          aria-label='بخش‌های تنظیمات'
          className={cn(
            'flex gap-2 py-1 lg:flex-col lg:gap-1',
            className
          )}
          {...props}
        >
          {items.map((item) => {
            const active = pathname === item.href
            return (
              <Link
                key={item.href}
                to={item.href}
                aria-current={active ? 'page' : undefined}
                data-active={active ? 'true' : 'false'}
                className={cn(
                  buttonVariants({ variant: 'ghost' }),
                  active
                    ? 'bg-muted hover:bg-accent'
                    : 'hover:bg-accent hover:underline',
                  'min-h-11 justify-start gap-2 whitespace-nowrap lg:min-h-9'
                )}
              >
                <span aria-hidden='true'>{item.icon}</span>
                <span>{item.title}</span>
                {item.badge && (
                  <span className='text-muted-foreground text-xs'>
                    ({item.badge})
                  </span>
                )}
              </Link>
            )
          })}
        </nav>
      </ScrollArea>
    </>
  )
}
