import { createFileRoute } from '@tanstack/react-router'
import { OtpSettingsPage } from '@/features/auth/otp-settings-page'

export const Route = createFileRoute('/_authenticated/settings/otp')({
  component: OtpSettingsPage,
})
