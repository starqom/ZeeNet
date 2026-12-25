import { z } from 'zod'
import { panelRequest } from '@/stores/auth-store'

export const csrfResponseSchema = z.object({
  csrf: z.string().min(1),
})

export const lifecycleChallengeSchema = z.object({
  expires_in: z.number().int().positive(),
  resend_after: z.number().int().nonnegative(),
})

export type LifecycleChallenge = z.infer<typeof lifecycleChallengeSchema>

export async function freshCsrf(): Promise<string> {
  return csrfResponseSchema.parse(await panelRequest('csrf')).csrf
}

export function statusFromError(error: unknown): string {
  return error instanceof Error ? error.message : ''
}
