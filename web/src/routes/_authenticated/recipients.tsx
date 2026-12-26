import { createFileRoute } from '@tanstack/react-router'
import { RecipientsPage } from '@/features/recipients/recipients-page'

export const Route = createFileRoute('/_authenticated/recipients')({
  component: RecipientsPage,
})
