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

export async function panelRequest(
  path: string,
  method = 'GET',
  csrf?: string,
  data?: object,
  support?: string
) {
  const response = await fetch('/api/v1/' + path, {
    method,
    cache: 'no-store',
    credentials: 'same-origin',
    headers: {
      Accept: 'application/json',
      'Content-Type': 'application/json',
      ...(csrf && { 'X-CSRF-TOKEN': csrf }),
      ...(support && { 'X-Support-Id': support }),
    },
    body: data && JSON.stringify(data),
  })
  if (!response.ok) throw new Error(String(response.status))
  return response.status === 204 ? null : response.json()
}

export async function currentSession() {
  try {
    return sessionSchema.parse(await panelRequest('session'))
  } catch (error) {
    if (error instanceof Error && error.message === '401') return null
    throw error
  }
}

export async function logout() {
  const session = await currentSession()
  if (session) await panelRequest('logout', 'POST', session.csrf)
  window.location.replace('/')
}
