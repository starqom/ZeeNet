import {
  Bell,
  BookUser,
  IdCard,
  LayoutDashboard,
  List,
  MessageSquareText,
  Settings,
  ShieldCheck,
  UserRound,
  UsersRound,
} from 'lucide-react'
import {
  type PanelNavigationGroup,
  type PanelNavigationItem,
  type PanelSession,
} from '@/stores/auth-store'
import { useLayout } from '@/context/layout-provider'
import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarHeader,
  SidebarRail,
} from '@/components/ui/sidebar'
import { type NavGroup, type NavItem } from './types'
import { AppTitle } from './app-title'
import { NavGroup as NavGroupView } from './nav-group'
import { NavUser } from './nav-user'

const STATUS_BADGE: Record<'ready' | 'under_construction', string | undefined> =
  {
    ready: undefined,
    under_construction: 'در حال ساخت',
  }

const NAV_ICONS = {
  dashboard: LayoutDashboard,
  profile: UserRound,
  settings: Settings,
  shield: ShieldCheck,
  bell: Bell,
  users: UsersRound,
  list: List,
  message: MessageSquareText,
  'id-card': IdCard,
  'address-book': BookUser,
} as const

function iconFor(name: string) {
  return NAV_ICONS[name as keyof typeof NAV_ICONS] ?? LayoutDashboard
}

function toNavItem(item: PanelNavigationItem): NavItem {
  if ('items' in item) {
    return {
      title: item.title,
      icon: iconFor(item.icon),
      badge: STATUS_BADGE[item.status],
      items: item.items.map((child) => ({
        title: child.title,
        url: child.url,
        icon: iconFor(child.icon),
        badge: STATUS_BADGE[child.status],
      })),
    }
  }
  return {
    title: item.title,
    url: item.url,
    icon: iconFor(item.icon),
    badge: STATUS_BADGE[item.status],
  }
}

function groupsFor(navigation: PanelNavigationGroup[]): NavGroup[] {
  return navigation.map((group) => ({
    title: group.title,
    items: group.items.map(toNavItem),
  }))
}

export function AppSidebar({ session }: { session: PanelSession }) {
  const { collapsible, variant } = useLayout()
  return (
    <Sidebar collapsible={collapsible} variant={variant}>
      <SidebarHeader>
        <AppTitle />
      </SidebarHeader>
      <SidebarContent>
        <div
          key={`${session.navigation_generation}:${session.support_id ?? 'admin'}`}
          className='contents'
          data-navigation-generation={session.navigation_generation}
        >
          {groupsFor(session.navigation).map((props) => (
            <NavGroupView key={props.title} {...props} />
          ))}
        </div>
      </SidebarContent>
      <SidebarFooter>
        <NavUser session={session} />
      </SidebarFooter>
      <SidebarRail />
    </Sidebar>
  )
}
