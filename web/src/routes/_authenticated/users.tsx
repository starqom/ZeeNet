import { createFileRoute } from '@tanstack/react-router'
import { PanelUsersPage } from '@/features/panel-users/panel-users-page'

export const Route = createFileRoute('/_authenticated/users')({
  component: PanelUsersPage,
})
