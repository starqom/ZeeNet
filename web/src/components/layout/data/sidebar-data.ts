import { LayoutDashboard } from 'lucide-react'
import { type SidebarData } from '../types'

export const sidebarData: Pick<SidebarData, 'navGroups'> = {
  navGroups: [
    {
      title: 'فضای کاری',
      items: [{ title: 'داشبورد', url: '/', icon: LayoutDashboard }],
    },
  ],
}
