import { createFileRoute } from '@tanstack/react-router'
import { AdminIdentityPage } from '@/features/admin-identity/admin-identity-page'

export const Route = createFileRoute('/_authenticated/admin/identity')({
  component: AdminIdentityPage,
})
