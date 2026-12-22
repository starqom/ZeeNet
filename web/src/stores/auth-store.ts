import { z } from 'zod'

export const sessionSchema = z.object({
  diagnostics: z.boolean(),
  can_configure: z.boolean(),
  actor_id: z.uuid(),
  role: z.enum(['customer', 'admin']),
  account_id: z.uuid().nullable(),
  support_id: z.uuid().nullable(),
  csrf: z.string().min(1),
})
export type PanelSession = z.infer<typeof sessionSchema>

export const supportTargetSchema = z.object({
  account_id: z.uuid(),
  label: z.string().min(1).max(80),
  masked_id: z.string().min(1).max(40),
})
export type SupportTarget = z.infer<typeof supportTargetSchema>

export const supportTargetsSchema = z.object({
  targets: z.array(supportTargetSchema),
})

export const otpSettingsSchema = z.object({
  from: z.string(),
  pattern_id: z.union([z.number(), z.string()]),
  variable: z.string(),
  format: z.enum(['string', 'object']),
})
export type OtpSettingsValues = z.infer<typeof otpSettingsSchema>

export async function panelRequest(
  path: string,
  method = 'GET',
  csrf?: string,
  data?: object,
  support?: string,
  signal?: AbortSignal
) {
  const response = await fetch('/api/v1/' + path, {
    method,
    cache: 'no-store',
    credentials: 'same-origin',
    signal,
    headers: {
      Accept: 'application/json',
      ...(method !== 'GET' && { 'Content-Type': 'application/json' }),
      ...(csrf && { 'X-CSRF-TOKEN': csrf }),
      ...(support && { 'X-Support-Id': support }),
    },
    body: method !== 'GET' && data !== undefined ? JSON.stringify(data) : undefined,
  })
  if (!response.ok) throw new Error(String(response.status))
  return response.status === 204 ? null : response.json()
}

export async function currentSession(signal?: AbortSignal) {
  try {
    return sessionSchema.parse(
      await panelRequest('session', 'GET', undefined, undefined, undefined, signal)
    )
  } catch (error) {
    if (error instanceof Error && error.message === '401') return null
    throw error
  }
}

export async function logout(csrf: string) {
  await panelRequest('logout', 'POST', csrf, {})
}

export function maskAccountId(id: string) {
  return '••••-••••-••••-' + id.slice(-4).toUpperCase()
}
