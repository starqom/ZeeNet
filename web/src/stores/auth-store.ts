import { z } from 'zod'

export const navigationStatusSchema = z.enum(['ready', 'under_construction'])
export const navigationLinkSchema = z.object({
  title: z.string().min(1),
  url: z.string().min(1),
  icon: z.string().min(1),
  status: navigationStatusSchema,
})
export const navigationCollapsibleSchema = z.object({
  title: z.string().min(1),
  icon: z.string().min(1),
  status: navigationStatusSchema,
  items: z.array(navigationLinkSchema).min(1),
})
export const navigationItemSchema = z.union([
  navigationLinkSchema,
  navigationCollapsibleSchema,
])
export const navigationGroupSchema = z.object({
  title: z.string().min(1),
  items: z.array(navigationItemSchema).min(1),
})
export type PanelNavigationLink = z.infer<typeof navigationLinkSchema>
export type PanelNavigationCollapsible = z.infer<
  typeof navigationCollapsibleSchema
>
export type PanelNavigationItem = z.infer<typeof navigationItemSchema>
export type PanelNavigationGroup = z.infer<typeof navigationGroupSchema>

export const adminPermissionSchema = z.enum([
  'admin.manage',
  'identity.review',
  'contacts.restore',
  'line.manage',
  'inbox.read',
  'audit.read',
])
export type AdminPermissionValue = z.infer<typeof adminPermissionSchema>

export const identityStatusSchema = z.enum([
  'incomplete',
  'submitted',
  'approved',
  'rejected',
])
export type IdentityStatusValue = z.infer<typeof identityStatusSchema>

export const sessionSchema = z.object({
  diagnostics: z.boolean(),
  can_configure: z.boolean(),
  actor_id: z.uuid(),
  role: z.enum(['customer', 'admin']),
  mobile_verified: z.boolean(),
  identity_status: identityStatusSchema.nullable(),
  admin_permissions: z.array(adminPermissionSchema),
  account_id: z.uuid().nullable(),
  support_id: z.uuid().nullable(),
  csrf: z.string().min(1),
  navigation: z.array(navigationGroupSchema),
  navigation_generation: z.string().min(1),
})
export type PanelSession = z.infer<typeof sessionSchema>

export const supportTargetStatusSchema = z.enum([
  'new',
  'established',
  'unknown',
])
export type SupportTargetStatus = z.infer<typeof supportTargetStatusSchema>

export const supportTargetSchema = z.object({
  account_id: z.uuid(),
  label: z.string().min(1).max(80),
  masked_id: z.string().min(1).max(40),
  status: supportTargetStatusSchema,
  created_at: z.string().min(1).optional(),
})
export type SupportTarget = z.infer<typeof supportTargetSchema>

const countSchema = z.number().int().nonnegative()
export const supportTargetsSchema = z.object({
  targets: z.array(supportTargetSchema),
  pagination: z.object({
    page: z.number().int().positive(),
    per_page: z.number().int().positive(),
    total: countSchema,
    total_pages: z.number().int().positive(),
  }),
  stats: z.object({
    total: countSchema,
    new: countSchema,
    established: countSchema,
    unknown: countSchema,
    new_percent: z.number().int().min(0).max(100).nullable(),
  }),
  filters: z.object({
    statuses: z.object({
      all: countSchema,
      new: countSchema,
      established: countSchema,
      unknown: countSchema,
    }),
  }),
})
export type SupportTargetsResponse = z.infer<typeof supportTargetsSchema>

export const otpSettingsSchema = z.object({
  enabled: z.boolean().optional(),
  from: z.string().min(1),
  mode: z.enum(['pattern', 'text']),
  pattern_id: z.union([
    z.number().int().positive(),
    z.string().regex(/^[0-9]+$/),
  ]),
  variable: z.string().min(1),
  format: z.enum(['string', 'object']),
  template: z.string().min(1),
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

export async function panelUpload(
  path: string,
  form: FormData,
  csrf?: string,
  support?: string,
  method = 'POST'
) {
  const response = await fetch('/api/v1/' + path, {
    method,
    cache: 'no-store',
    credentials: 'same-origin',
    headers: {
      Accept: 'application/json',
      ...(csrf && { 'X-CSRF-TOKEN': csrf }),
      ...(support && { 'X-Support-Id': support }),
    },
    body: form,
  })
  if (!response.ok) throw new Error(String(response.status))
  return response.status === 204 ? null : response.json()
}

export async function panelDownload(path: string, support?: string) {
  const response = await fetch('/api/v1/' + path, {
    cache: 'no-store',
    credentials: 'same-origin',
    headers: {
      ...(support && { 'X-Support-Id': support }),
    },
  })
  if (!response.ok) throw new Error(String(response.status))
  const disposition = response.headers.get('Content-Disposition') ?? ''
  const match = /filename="?([^";]+)"?/i.exec(disposition)
  return {
    blob: await response.blob(),
    filename: match?.[1] ?? null,
  }
}

export async function savePanelFile(
  path: string,
  fallbackName: string,
  support?: string
) {
  const { blob, filename } = await panelDownload(path, support)
  const url = URL.createObjectURL(blob)
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = filename || fallbackName
  document.body.appendChild(anchor)
  anchor.click()
  anchor.remove()
  window.setTimeout(() => URL.revokeObjectURL(url), 1000)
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
