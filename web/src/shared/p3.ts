export type IdentityStatus =
  | 'incomplete'
  | 'submitted'
  | 'approved'
  | 'rejected'

export type AdminPermission =
  | 'admin.manage'
  | 'identity.review'
  | 'contacts.restore'
  | 'line.manage'
  | 'inbox.read'
  | 'audit.read'

export type DocumentKind = 'national_id_card' | 'birth_certificate'
export type ImportStrategy = 'keep_existing' | 'fill_empty' | 'replace'
export type ImportRowStatus = 'valid' | 'invalid' | 'duplicate' | 'conflict'
export type RecipientSource = 'notebook' | 'contact' | 'manual'

export const IDENTITY_STATUS_LABELS: Record<IdentityStatus, string> = {
  incomplete: 'تکمیل‌نشده',
  submitted: 'در انتظار بررسی',
  approved: 'تأییدشده',
  rejected: 'ردشده',
}

export const ADMIN_PERMISSION_LABELS: Record<AdminPermission, string> = {
  'admin.manage': 'مدیریت مدیران و مجوزها',
  'identity.review': 'بررسی احراز هویت',
  'contacts.restore': 'بازیابی مخاطبین حذف‌شده',
  'line.manage': 'مدیریت خطوط',
  'inbox.read': 'خواندن صندوق ورودی',
  'audit.read': 'خواندن گزارش ممیزی',
}

export const DOCUMENT_KIND_LABELS: Record<DocumentKind, string> = {
  national_id_card: 'تصویر کارت ملی',
  birth_certificate: 'تصویر شناسنامه',
}

export const IMPORT_ROW_STATUS_LABELS: Record<ImportRowStatus, string> = {
  valid: 'معتبر',
  invalid: 'نامعتبر',
  duplicate: 'تکراری در فایل',
  conflict: 'موجود در مخاطبین',
}

export const IMPORT_STRATEGY_LABELS: Record<ImportStrategy, string> = {
  keep_existing: 'حفظ اطلاعات موجود و افزودن عضویت',
  fill_empty: 'تکمیل فیلدهای خالی موجود',
  replace: 'جایگزینی اطلاعات موجود',
}

export const RECIPIENT_SOURCE_LABELS: Record<RecipientSource, string> = {
  notebook: 'دفترچه',
  contact: 'مخاطب',
  manual: 'دستی',
}

export function identityStatusLabel(status: string | null | undefined): string {
  if (status && status in IDENTITY_STATUS_LABELS) {
    return IDENTITY_STATUS_LABELS[status as IdentityStatus]
  }
  return 'نامشخص'
}

export function adminPermissionLabel(permission: string): string {
  if (permission in ADMIN_PERMISSION_LABELS) {
    return ADMIN_PERMISSION_LABELS[permission as AdminPermission]
  }
  return permission
}

export function documentKindLabel(kind: string): string {
  if (kind in DOCUMENT_KIND_LABELS) {
    return DOCUMENT_KIND_LABELS[kind as DocumentKind]
  }
  return kind
}

export function importRowStatusLabel(status: string): string {
  if (status in IMPORT_ROW_STATUS_LABELS) {
    return IMPORT_ROW_STATUS_LABELS[status as ImportRowStatus]
  }
  return status
}

export function importStrategyLabel(strategy: string): string {
  if (strategy in IMPORT_STRATEGY_LABELS) {
    return IMPORT_STRATEGY_LABELS[strategy as ImportStrategy]
  }
  return strategy
}

export function recipientSourceLabel(source: string): string {
  if (source in RECIPIENT_SOURCE_LABELS) {
    return RECIPIENT_SOURCE_LABELS[source as RecipientSource]
  }
  return source
}

export function giftStatusLabel(status: string): string {
  if (status === 'issued') return 'صادرشده'
  if (status === 'already_issued') return 'قبلاً صادر شده'
  if (status === 'configuration_missing')
    return 'پیکربندی مبلغ هدیه تنظیم نشده است'
  if (status === 'disabled') return 'حساب غیرفعال است'
  if (status === 'not_eligible') return 'حساب واجد شرایط نیست'
  return status
}

export function identityDecisionResultMessage(
  decision: 'approve' | 'reject',
  result: { status: string; gift?: { status: string; credit_issued: boolean } }
): string {
  if (decision === 'reject') return 'پرونده رد شد و دلیل برای مشتری ثبت شد.'
  if (!result.gift) return 'پرونده تأیید شد.'
  if (result.gift.credit_issued) {
    return `پرونده تأیید شد و اعتبار هدیه صادر شد (${giftStatusLabel(result.gift.status)}).`
  }
  return `پرونده تأیید شد؛ اعتبار هدیه صادر نشد: ${giftStatusLabel(result.gift.status)}.`
}

export function parseManualRecipients(input: string): string[] {
  return input
    .split(/[\n\r,،;]+/u)
    .map((value) => value.trim())
    .filter((value) => value.length > 0)
}

export type ImportMappingInput = {
  mobile?: string
  first_name?: string
  last_name?: string
}

/**
 * Convert optional mapping form fields to the JSON mapping contract.
 * Empty values are omitted so the server keeps its default header mapping;
 * leading/trailing whitespace is ignored.
 */
export function importMappingFromInput(
  values: ImportMappingInput
): Record<string, string> | undefined {
  const mapping: Record<string, string> = {}
  for (const field of ['mobile', 'first_name', 'last_name'] as const) {
    const value = values[field]?.trim()
    if (value) mapping[field] = value
  }
  return Object.keys(mapping).length > 0 ? mapping : undefined
}

export type ContactsQueryInput = {
  q?: string
  notebookId?: string
  includeDeleted?: boolean
  page?: number
  perPage?: number
}

/**
 * Build the allowed contact list query. Search text is never converted to a
 * number, preserving leading zeros and Persian/Arabic digits for the server.
 */
export function contactsQuery(params: ContactsQueryInput): string {
  const query = new URLSearchParams()
  const q = params.q?.trim()
  if (q) query.set('q', q)
  if (params.notebookId) query.set('notebook_id', params.notebookId)
  if (params.includeDeleted) query.set('include_deleted', '1')
  if (
    typeof params.page === 'number' &&
    Number.isInteger(params.page) &&
    params.page >= 1
  ) {
    query.set('page', String(params.page))
  }
  if (
    typeof params.perPage === 'number' &&
    Number.isInteger(params.perPage) &&
    params.perPage >= 1
  ) {
    query.set('per_page', String(params.perPage))
  }
  return query.toString()
}

export function contactDisplayName(contact: {
  first_name?: string | null
  last_name?: string | null
}): string {
  return [contact.first_name, contact.last_name]
    .filter((value): value is string => Boolean(value && value.trim()))
    .join(' ')
}

export function formatBytes(size: number): string {
  if (!Number.isFinite(size) || size < 0) return '—'
  if (size < 1024) return `${size} بایت`
  if (size < 1024 * 1024) return `${(size / 1024).toFixed(1)} کیلوبایت`
  return `${(size / (1024 * 1024)).toFixed(1)} مگابایت`
}

export function canReviewIdentity(session: {
  role: string
  support_id: string | null
  admin_permissions: readonly string[]
}): boolean {
  return (
    session.role === 'admin' &&
    session.support_id === null &&
    session.admin_permissions.includes('identity.review')
  )
}

export type IdentityReadinessInput = {
  first_name?: string | null
  family_name?: string | null
  national_id?: string | null
  birth_certificate_number?: string | null
  address?: string | null
  birth_date?: string | null
  bank_card_masked?: string | null
  mobile_verified?: boolean
  documents: readonly { kind: string }[]
}

export function identityReadiness(profile: IdentityReadinessInput): {
  fieldsComplete: boolean
  documentsComplete: boolean
  mobileVerified: boolean
  ready: boolean
} {
  const fieldsComplete = Boolean(
    profile.first_name &&
      profile.family_name &&
      profile.national_id &&
      profile.birth_certificate_number &&
      profile.address &&
      profile.birth_date &&
      profile.bank_card_masked
  )
  const kinds = new Set(profile.documents.map((document) => document.kind))
  const documentsComplete =
    kinds.has('national_id_card') && kinds.has('birth_certificate')
  const mobileVerified = profile.mobile_verified !== false
  return {
    fieldsComplete,
    documentsComplete,
    mobileVerified,
    ready: fieldsComplete && documentsComplete && mobileVerified,
  }
}

export type RecipientSelectionInput = {
  notebookIds: readonly string[]
  contactIds: readonly string[]
  manual: readonly string[]
}

export function buildRecipientPayload(selection: RecipientSelectionInput): {
  notebook_ids: string[]
  contact_ids: string[]
  manual: string[]
} {
  const ids = (values: readonly string[]) =>
    Array.from(
      new Set(values.map((value) => value.trim()).filter((value) => value))
    )
  return {
    notebook_ids: ids(selection.notebookIds),
    contact_ids: ids(selection.contactIds),
    manual: selection.manual
      .map((value) => value.trim())
      .filter((value) => value.length > 0),
  }
}

export function errorStatus(error: unknown): string {
  return error instanceof Error ? error.message : ''
}
