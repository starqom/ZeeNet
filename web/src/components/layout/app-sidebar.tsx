import { LayoutDashboard, List, MessageSquareText, Settings, UsersRound } from 'lucide-react'
import { type PanelSession } from '@/stores/auth-store'
import { useLayout } from '@/context/layout-provider'
import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarHeader,
  SidebarRail,
} from '@/components/ui/sidebar'
import { type NavGroup } from './types'
import { AppTitle } from './app-title'
import { NavGroup as NavGroupView } from './nav-group'
import { NavUser } from './nav-user'

function groupsFor(session: PanelSession): NavGroup[] {
  const groups: NavGroup[] = [
    {
      title: 'فضای کاری',
      items: [{ title: 'داشبورد', url: '/', icon: LayoutDashboard }],
    },
  ]
  if (session.role !== 'admin' || session.support_id) return groups

  const adminItems: NavGroup['items'] = [
    {
      title: 'کاربران',
      icon: UsersRound,
      items: [
        {
          title: 'فهرست کاربران',
          url: '/users',
          icon: List,
        },
      ],
    },
  ]
  if (session.can_configure) {
    adminItems.push({
      title: 'تنظیمات',
      icon: Settings,
      items: [
        {
          title: 'پیامک ورود',
          url: '/settings/otp',
          icon: MessageSquareText,
        },
      ],
    })
  }
  groups.push({ title: 'مدیریت', items: adminItems })
  return groups
}

export function AppSidebar({ session }: { session: PanelSession }) {
  const { collapsible, variant } = useLayout()
  return (
    <Sidebar collapsible={collapsible} variant={variant}>
      <SidebarHeader>
        <AppTitle />
      </SidebarHeader>
      <SidebarContent>
        {groupsFor(session).map((props) => (
          <NavGroupView key={props.title} {...props} />
        ))}
      </SidebarContent>
      <SidebarFooter>
        <NavUser session={session} />
      </SidebarFooter>
      <SidebarRail />
    </Sidebar>
  )
}
