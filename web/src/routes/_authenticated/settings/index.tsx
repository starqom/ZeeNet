import { createFileRoute } from '@tanstack/react-router'
import { SettingsHub } from '@/features/settings/hub'

export const Route = createFileRoute('/_authenticated/settings/')({
  component: SettingsHub,
})
