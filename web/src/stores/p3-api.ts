import { z } from 'zod'

export const paginationSchema = z.object({
  page: z.number().int().positive(),
  per_page: z.number().int().positive(),
  total: z.number().int().nonnegative(),
  total_pages: z.number().int().positive(),
})

export const identityDocumentSchema = z.object({
  id: z.uuid(),
  kind: z.enum(['national_id_card', 'birth_certificate']),
  original_name: z.string(),
  mime: z.string(),
  size: z.number().int().nonnegative(),
  uploaded_at: z.string().nullable(),
})
export type IdentityDocument = z.infer<typeof identityDocumentSchema>

export const identityProfileSchema = z.object({
  status: z.enum(['incomplete', 'submitted', 'approved', 'rejected']),
  first_name: z.string().nullable(),
  family_name: z.string().nullable(),
  national_id: z.string().nullable(),
  birth_certificate_number: z.string().nullable(),
  address: z.string().nullable(),
  birth_date: z.string().nullable(),
  bank_card_masked: z.string().nullable(),
  mobile_verified: z.boolean(),
  rejection_reason: z.string().nullable(),
  submitted_at: z.string().nullable(),
  reviewed_at: z.string().nullable(),
  documents: z.array(identityDocumentSchema),
})
export type IdentityProfile = z.infer<typeof identityProfileSchema>

export const identitySupportSchema = z.object({
  status: z.enum(['incomplete', 'submitted', 'approved', 'rejected']),
  masked_name: z.string(),
  mobile_verified: z.boolean(),
  support_read_only: z.literal(true),
})
export type IdentitySupport = z.infer<typeof identitySupportSchema>

export const identityReviewItemSchema = z.object({
  account_id: z.uuid(),
  status: z.enum(['incomplete', 'submitted', 'approved', 'rejected']),
  first_name: z.string().nullable(),
  family_name: z.string().nullable(),
  national_id: z.string().nullable(),
  birth_certificate_number: z.string().nullable(),
  address: z.string().nullable(),
  birth_date: z.string().nullable(),
  bank_card_masked: z.string().nullable(),
  mobile_verified: z.boolean(),
  submitted_at: z.string().nullable(),
  reviewed_at: z.string().nullable(),
  rejection_reason: z.string().nullable(),
  documents: z.array(identityDocumentSchema),
})
export type IdentityReviewItem = z.infer<typeof identityReviewItemSchema>

export const identityReviewQueueSchema = z.object({
  items: z.array(identityReviewItemSchema),
  total: z.number().int().nonnegative(),
})

export const identityDecisionResultSchema = z.object({
  status: z.enum(['approved', 'rejected']),
  gift: z
    .object({
      status: z.string(),
      credit_issued: z.boolean(),
    })
    .optional(),
})
export type IdentityDecisionResult = z.infer<
  typeof identityDecisionResultSchema
>

export const notebookFieldSchema = z.object({
  id: z.uuid(),
  name: z.string(),
})
export type NotebookField = z.infer<typeof notebookFieldSchema>

export const notebookSchema = z.object({
  id: z.uuid(),
  name: z.string(),
  contact_count: z.number().int().nonnegative(),
  fields: z.array(notebookFieldSchema).optional(),
  created_at: z.string().nullable(),
  updated_at: z.string().nullable(),
  deleted_at: z.string().nullable(),
})
export type Notebook = z.infer<typeof notebookSchema>

export const notebooksResponseSchema = z.object({
  notebooks: z.array(notebookSchema),
})

export const ownerContactSchema = z.object({
  id: z.uuid(),
  mobile: z.string(),
  first_name: z.string().nullable(),
  last_name: z.string().nullable(),
  created_at: z.string().nullable(),
  updated_at: z.string().nullable(),
})
export type OwnerContact = z.infer<typeof ownerContactSchema>

export const supportContactSchema = z.object({
  id: z.uuid(),
  mobile_masked: z.string(),
  display_name_masked: z.string(),
})
export type SupportContact = z.infer<typeof supportContactSchema>

export type ContactListItem = OwnerContact | SupportContact

export function isSupportContact(
  contact: ContactListItem
): contact is SupportContact {
  return 'mobile_masked' in contact
}

export const contactsListResponseSchema = z.object({
  contacts: z.array(z.union([ownerContactSchema, supportContactSchema])),
  pagination: paginationSchema,
})
export type ContactsListResponse = z.infer<typeof contactsListResponseSchema>

export const contactNotebookSchema = z.object({
  id: z.uuid(),
  name: z.string(),
  custom_values: z.record(z.string(), z.string().nullable()),
})
export type ContactNotebook = z.infer<typeof contactNotebookSchema>

export const contactDetailSchema = ownerContactSchema.extend({
  notebooks: z.array(contactNotebookSchema),
})
export type ContactDetail = z.infer<typeof contactDetailSchema>

export const contactCreateResultSchema = z.object({
  created: z.boolean(),
  contact: ownerContactSchema,
  notebook_id: z.string().nullable(),
})
export type ContactCreateResult = z.infer<typeof contactCreateResultSchema>

export const contactMembershipUpdateSchema = z.object({
  contact_id: z.uuid(),
  notebook_id: z.uuid(),
  custom_values: z.record(z.string(), z.string().nullable()),
})

export const importSummarySchema = z.object({
  total: z.number().int().nonnegative(),
  valid: z.number().int().nonnegative(),
  invalid: z.number().int().nonnegative(),
  duplicate: z.number().int().nonnegative(),
  conflict: z.number().int().nonnegative(),
})
export type ImportSummary = z.infer<typeof importSummarySchema>

export const importRowSchema = z.object({
  row_number: z.number().int().nonnegative(),
  status: z.enum(['valid', 'invalid', 'duplicate', 'conflict']),
  message: z.string().nullable(),
  mobile: z.string(),
  first_name: z.string(),
  last_name: z.string(),
})
export type ImportRow = z.infer<typeof importRowSchema>

export const importReportSchema = z.object({
  id: z.uuid(),
  status: z.enum(['previewed', 'committed']),
  summary: importSummarySchema,
  columns: z.array(z.string()),
  mapping: z.record(z.string(), z.string()),
  rows: z.array(importRowSchema),
})
export type ImportReport = z.infer<typeof importReportSchema>

export const importCommitResultSchema = z.object({
  status: z.literal('committed'),
  summary: importSummarySchema,
  committed: z.object({
    created: z.number().int().nonnegative(),
    attached: z.number().int().nonnegative(),
    updated: z.number().int().nonnegative(),
    skipped: z.number().int().nonnegative(),
    rejected: z.number().int().nonnegative(),
  }),
})
export type ImportCommitResult = z.infer<typeof importCommitResultSchema>

export const recipientSnapshotItemSchema = z.object({
  mobile: z.string(),
  first_name: z.string().nullable(),
  last_name: z.string().nullable(),
  source: z.enum(['notebook', 'contact', 'manual']),
})
export type RecipientSnapshotItem = z.infer<
  typeof recipientSnapshotItemSchema
>

export const recipientSnapshotSchema = z.object({
  id: z.uuid(),
  unique_count: z.number().int().nonnegative(),
  duplicate_count: z.number().int().nonnegative(),
  submitted_count: z.number().int().nonnegative(),
  created_at: z.string(),
  items: z.array(recipientSnapshotItemSchema),
})
export type RecipientSnapshot = z.infer<typeof recipientSnapshotSchema>

export const recipientSnapshotSummarySchema = z.object({
  id: z.uuid(),
  unique_count: z.number().int().nonnegative(),
  duplicate_count: z.number().int().nonnegative(),
  created_at: z.string(),
})
export type RecipientSnapshotSummary = z.infer<
  typeof recipientSnapshotSummarySchema
>

export const recipientSnapshotsListSchema = z.object({
  snapshots: z.array(recipientSnapshotSummarySchema),
})
