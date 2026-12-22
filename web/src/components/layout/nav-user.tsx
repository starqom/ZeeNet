import { useRef } from 'react'
import { ChevronsUpDown, LogOut, UserRound } from 'lucide-react'
import useDialogState from '@/hooks/use-dialog-state'
import { maskAccountId, type PanelSession } from '@/stores/auth-store'
import { Avatar, AvatarFallback } from '@/components/ui/avatar'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import {
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
  useSidebar,
} from '@/components/ui/sidebar'
import { SignOutDialog } from '@/components/sign-out-dialog'

export function NavUser({ session }: { session: PanelSession }) {
  const { isMobile, state } = useSidebar()
  const [open, setOpen] = useDialogState()
  const menuTriggerRef = useRef<HTMLButtonElement>(null)
  const roleLabel = session.role === 'admin' ? 'مدیر' : 'مشتری'
  const accountLabel = session.account_id
    ? maskAccountId(session.account_id)
    : maskAccountId(session.actor_id)

  return (
    <>
      <SidebarMenu>
        <SidebarMenuItem>
          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <SidebarMenuButton
                ref={menuTriggerRef}
                size='lg'
                aria-label='منوی حساب کاربری'
                tooltip={
                  state === 'collapsed' && !isMobile ? 'حساب کاربری' : undefined
                }
                className='data-[state=open]:bg-sidebar-accent data-[state=open]:text-sidebar-accent-foreground'
              >
                <Avatar className='h-8 w-8 rounded-lg'>
                  <AvatarFallback className='rounded-lg'>
                    <UserRound className='size-4' aria-hidden='true' />
                  </AvatarFallback>
                </Avatar>
                <div className='grid flex-1 text-start text-sm leading-tight group-data-[collapsible=icon]:hidden'>
                  <span className='truncate font-semibold'>{roleLabel}</span>
                  <bdi
                    dir='ltr'
                    className='text-muted-foreground truncate text-xs'
                  >
                    {accountLabel}
                  </bdi>
                </div>
                <ChevronsUpDown
                  className='ms-auto size-4 group-data-[collapsible=icon]:hidden'
                  aria-hidden='true'
                />
              </SidebarMenuButton>
            </DropdownMenuTrigger>
            <DropdownMenuContent
              className='w-(--radix-dropdown-menu-trigger-width) min-w-56 rounded-lg'
              side={isMobile ? 'bottom' : 'left'}
              align='end'
              sideOffset={4}
            >
              <DropdownMenuLabel className='p-0 font-normal'>
                <div className='flex items-center gap-2 px-1 py-1.5 text-start text-sm'>
                  <Avatar className='h-8 w-8 rounded-lg'>
                    <AvatarFallback className='rounded-lg'>
                      <UserRound className='size-4' aria-hidden='true' />
                    </AvatarFallback>
                  </Avatar>
                  <div className='grid flex-1 text-start text-sm leading-tight'>
                    <span className='truncate font-semibold'>{roleLabel}</span>
                    <bdi
                      dir='ltr'
                      className='text-muted-foreground truncate text-xs'
                    >
                      {session.account_id
                        ? maskAccountId(session.account_id)
                        : maskAccountId(session.actor_id)}
                    </bdi>
                  </div>
                </div>
              </DropdownMenuLabel>
              <DropdownMenuSeparator />
              <DropdownMenuItem
                variant='destructive'
                onSelect={() => {
                  setOpen(true)
                }}
              >
                <LogOut aria-hidden='true' />
                خروج از حساب
              </DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
        </SidebarMenuItem>
      </SidebarMenu>

      <SignOutDialog
        open={!!open}
        onOpenChange={setOpen}
        returnFocusRef={menuTriggerRef}
      />
    </>
  )
}
