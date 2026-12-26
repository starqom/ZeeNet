import { createFileRoute } from '@tanstack/react-router'
import { IdentityPage } from '@/features/identity/identity-page'

export const Route = createFileRoute('/_authenticated/identity')({
  component: IdentityPage,
})
