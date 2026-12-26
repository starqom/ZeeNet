import { useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { RefreshCw, Trash2, UserRound } from 'lucide-react'
import {
  panelRequest,
  type PanelSession,
} from '@/stores/auth-store'
import {
  contactDetailSchema,
  contactMembershipUpdateSchema,
  supportContactSchema,
  type ContactNotebook,
  type Notebook,
  type NotebookField,
} from '@/stores/p3-api'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { DetailModal } from '@/components/panel/detail-modal'
import { formatTehranDateTime } from '@/shared/jalali'
import { contactDisplayName, errorStatus } from '@/shared/p3'

function contactError(status: string, action: string): string {
  if (status === '409')
    return 'این مخاطب حذف شده است؛ برای ویرایش یا عضویت ابتدا آن را بازیابی کنید.'
  if (status === '422')
    return 'اطلاعات واردشده معتبر نیست؛ طول نام‌ها و مقادیر فیلدها را بررسی کنید.'
  if (status === '404')
    return 'مخاطب یا عضویت پیدا نشد؛ ممکن است حذف شده باشد. جزئیات را تازه کنید.'
  if (status === '419')
    return 'نشست منقضی شده است. صفحه را تازه کنید و دوباره تلاش کنید.'
  if (status === '403') return 'این عملیات برای نقش فعلی مجاز نیست.'
  return `${action} انجام نشد. اتصال به سرور را بررسی کنید و دوباره تلاش کنید.`
}

function MembershipEditor({
  session,
  contactId,
  membership,
  fields,
  onChanged,
}: {
  session: PanelSession
  contactId: string
  membership: ContactNotebook
  fields: readonly NotebookField[]
  onChanged: () => void
}) {
  const [values, setValues] = useState<Record<string, string>>(() => {
    const initial: Record<string, string> = {}
    for (const field of fields) {
      initial[field.id] = membership.custom_values[field.id] ?? ''
    }
    return initial
  })
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [confirmRemove, setConfirmRemove] = useState(false)

  async function saveValues(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy) return
    setBusy(true)
    setError('')
    setNotice('')
    const payload: Record<string, string | null> = {}
    for (const field of fields) {
      const value = (values[field.id] ?? '').trim()
      if (value.length > 500) {
        setError(`مقدار «${field.name}» حداکثر ۵۰۰ نویسه است.`)
        setBusy(false)
        return
      }
      payload[field.id] = value === '' ? null : value
    }
    try {
      contactMembershipUpdateSchema.parse(
        await panelRequest(
          `notebooks/${membership.id}/contacts/${contactId}`,
          'PATCH',
          session.csrf,
          { custom_values: payload }
        )
      )
      setNotice('مقادیر سفارشی ذخیره شد.')
      onChanged()
    } catch (err) {
      setError(contactError(errorStatus(err), 'ذخیرهٔ مقادیر سفارشی'))
    } finally {
      setBusy(false)
    }
  }

  async function removeMembership() {
    if (busy) return
    setBusy(true)
    setError('')
    setNotice('')
    try {
      await panelRequest(
        `notebooks/${membership.id}/contacts/${contactId}`,
        'DELETE',
        session.csrf,
        undefined
      )
      onChanged()
    } catch (err) {
      setError(contactError(errorStatus(err), 'حذف عضویت'))
      setBusy(false)
    }
  }

  return (
    <li className='grid gap-3 rounded-lg border p-3' data-testid='contact-membership'>
      <div className='flex flex-wrap items-center justify-between gap-2'>
        <span className='font-medium'>{membership.name}</span>
        {confirmRemove ? (
          <div className='flex flex-wrap items-center gap-2'>
            <span className='text-xs'>حذف عضویت از این دفترچه؟</span>
            <Button
              type='button'
              size='sm'
              variant='destructive'
              disabled={busy}
              onClick={() => void removeMembership()}
            >
              تأیید حذف عضویت
            </Button>
            <Button
              type='button'
              size='sm'
              variant='ghost'
              disabled={busy}
              onClick={() => setConfirmRemove(false)}
            >
              انصراف
            </Button>
          </div>
        ) : (
          <Button
            type='button'
            size='sm'
            variant='outline'
            disabled={busy}
            onClick={() => setConfirmRemove(true)}
          >
            <Trash2 aria-hidden='true' className='size-4' />
            حذف عضویت
          </Button>
        )}
      </div>
      {fields.length === 0 ? (
        <p className='text-muted-foreground text-xs'>
          برای این دفترچه فیلد سفارشی تعریف نشده است.
        </p>
      ) : (
        <form className='grid gap-3' onSubmit={saveValues} noValidate>
          <div className='grid gap-3 sm:grid-cols-2'>
            {fields.map((field) => (
              <div key={field.id} className='grid gap-1'>
                <Label htmlFor={`membership-${membership.id}-${field.id}`}>
                  {field.name}
                </Label>
                <Input
                  id={`membership-${membership.id}-${field.id}`}
                  name={`custom_${field.id}`}
                  maxLength={500}
                  value={values[field.id] ?? ''}
                  disabled={busy}
                  onChange={(event) =>
                    setValues((previous) => ({
                      ...previous,
                      [field.id]: event.target.value,
                    }))
                  }
                />
              </div>
            ))}
          </div>
          <Button
            type='submit'
            size='sm'
            variant='outline'
            className='w-fit'
            disabled={busy}
          >
            {busy ? 'در حال ذخیره…' : 'ذخیرهٔ مقادیر سفارشی'}
          </Button>
        </form>
      )}
      {error && (
        <p role='alert' className='text-destructive text-sm leading-6'>
          {error}
        </p>
      )}
      {notice && (
        <p
          role='status'
          className='text-sm text-emerald-700 dark:text-emerald-400'
        >
          {notice}
        </p>
      )}
    </li>
  )
}

export type ContactDetailsModalProps = {
  contactId: string
  notebooks: readonly Notebook[]
  session: PanelSession
  canWrite: boolean
  isSupport: boolean
  allowRestore: boolean
  onClose: () => void
  onChanged: () => void
}

export function ContactDetailsModal({
  contactId,
  notebooks,
  session,
  canWrite,
  isSupport,
  allowRestore,
  onClose,
  onChanged,
}: ContactDetailsModalProps) {
  const queryClient = useQueryClient()
  const queryKey = [
    'p3-contact-detail',
    contactId,
    session.actor_id,
    session.account_id,
    session.support_id,
    isSupport,
  ]
  const detail = useQuery({
    queryKey,
    queryFn: async ({ signal }) => {
      const raw = await panelRequest(
        `contacts/${contactId}`,
        'GET',
        undefined,
        undefined,
        session.support_id ?? undefined,
        signal
      )
      return isSupport
        ? supportContactSchema.parse(raw)
        : contactDetailSchema.parse(raw)
    },
    retry: false,
    gcTime: 0,
    staleTime: 0,
  })

  const data = detail.data
  const owner = data && !('mobile_masked' in data) ? data : null

  const [nameDraft, setNameDraft] = useState<{
    first: string
    last: string
  } | null>(null)
  const firstName = nameDraft?.first ?? owner?.first_name ?? ''
  const lastName = nameDraft?.last ?? owner?.last_name ?? ''
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [confirmDelete, setConfirmDelete] = useState(false)

  async function mutate(action: () => Promise<void>) {
    if (busy) return
    setBusy(true)
    setError('')
    setNotice('')
    try {
      await action()
    } catch (err) {
      setError(contactError(errorStatus(err), 'عملیات مخاطب'))
    } finally {
      setBusy(false)
    }
  }

  async function saveNames(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!canWrite || !owner) return
    if (firstName.trim().length > 100 || lastName.trim().length > 100) {
      setError('نام و نام خانوادگی هر کدام حداکثر ۱۰۰ نویسه هستند.')
      return
    }
    await mutate(async () => {
      contactDetailSchema.parse(
        await panelRequest(
          `contacts/${contactId}`,
          'PATCH',
          session.csrf,
          {
            first_name: firstName.trim() || null,
            last_name: lastName.trim() || null,
          }
        )
      )
      setNameDraft(null)
      setNotice('نام مخاطب ذخیره شد.')
      onChanged()
    })
  }

  async function deleteContact() {
    await mutate(async () => {
      await panelRequest(
        `contacts/${contactId}`,
        'DELETE',
        session.csrf,
        undefined
      )
      queryClient.removeQueries({ queryKey })
      onChanged()
      onClose()
    })
  }

  async function restoreContact() {
    await mutate(async () => {
      contactDetailSchema.parse(
        await panelRequest(
          `contacts/${contactId}/restore`,
          'POST',
          session.csrf,
          {}
        )
      )
      setNotice('مخاطب بازیابی شد.')
      onChanged()
    })
  }

  function fieldsFor(notebookId: string): readonly NotebookField[] {
    return notebooks.find((notebook) => notebook.id === notebookId)?.fields ?? []
  }

  return (
    <DetailModal
      open
      onOpenChange={(open) => {
        if (!open) onClose()
      }}
      title='جزئیات مخاطب'
      description={
        isSupport
          ? 'نمای پشتیبانی فقط‌خواندنی و پوشیده است؛ شماره و نام کامل نمایش داده نمی‌شود.'
          : 'اطلاعات مخاطب و مقادیر سفارشی هر دفترچه.'
      }
      className='max-h-[85svh] overflow-y-auto sm:max-w-2xl'
      loading={detail.isPending}
      error={
        detail.isError
          ? contactError(errorStatus(detail.error), 'دریافت جزئیات مخاطب')
          : null
      }
      onRetry={() => void detail.refetch()}
    >
      {data && 'mobile_masked' in data ? (
        <dl className='grid gap-3 text-sm'>
          <div className='grid gap-1'>
            <dt className='text-muted-foreground'>شناسهٔ مخاطب</dt>
            <dd>
              <bdi dir='ltr' className='font-mono text-xs break-all'>
                {data.id}
              </bdi>
            </dd>
          </div>
          <div className='grid gap-1'>
            <dt className='text-muted-foreground'>نام نمایشی پوشیده</dt>
            <dd>{data.display_name_masked}</dd>
          </div>
          <div className='grid gap-1'>
            <dt className='text-muted-foreground'>شمارهٔ موبایل پوشیده</dt>
            <dd>
              <bdi dir='ltr' className='font-mono'>
                {data.mobile_masked}
              </bdi>
            </dd>
          </div>
        </dl>
      ) : owner ? (
        <div className='grid gap-5' data-testid='contact-detail'>
          <dl className='grid gap-2 text-sm sm:grid-cols-2'>
            <div>
              <dt className='text-muted-foreground'>نام</dt>
              <dd>{owner.first_name || '—'}</dd>
            </div>
            <div>
              <dt className='text-muted-foreground'>نام خانوادگی</dt>
              <dd>{owner.last_name || '—'}</dd>
            </div>
            <div>
              <dt className='text-muted-foreground'>شمارهٔ موبایل</dt>
              <dd>
                <bdi dir='ltr' className='font-mono'>
                  {owner.mobile}
                </bdi>
              </dd>
            </div>
            <div>
              <dt className='text-muted-foreground'>نام نمایشی</dt>
              <dd>{contactDisplayName(owner) || '—'}</dd>
            </div>
            {owner.created_at && (
              <div>
                <dt className='text-muted-foreground'>تاریخ ایجاد</dt>
                <dd>{formatTehranDateTime(owner.created_at, true)}</dd>
              </div>
            )}
            {owner.updated_at && (
              <div>
                <dt className='text-muted-foreground'>آخرین ویرایش</dt>
                <dd>{formatTehranDateTime(owner.updated_at, true)}</dd>
              </div>
            )}
          </dl>

          {canWrite ? (
            <div className='grid gap-3'>
              <form className='grid gap-3' onSubmit={saveNames} noValidate>
                <h3 className='text-sm font-semibold'>ویرایش نام مخاطب</h3>
                <div className='grid gap-3 sm:grid-cols-2'>
                  <div className='grid gap-1'>
                    <Label htmlFor='contact-edit-first-name'>نام</Label>
                    <Input
                      id='contact-edit-first-name'
                      name='first_name'
                      maxLength={100}
                      value={firstName}
                      disabled={busy}
                      onChange={(event) =>
                        setNameDraft({
                          first: event.target.value,
                          last: lastName,
                        })
                      }
                    />
                  </div>
                  <div className='grid gap-1'>
                    <Label htmlFor='contact-edit-last-name'>نام خانوادگی</Label>
                    <Input
                      id='contact-edit-last-name'
                      name='last_name'
                      maxLength={100}
                      value={lastName}
                      disabled={busy}
                      onChange={(event) =>
                        setNameDraft({
                          first: firstName,
                          last: event.target.value,
                        })
                      }
                    />
                  </div>
                </div>
                <Button
                  type='submit'
                  size='sm'
                  variant='outline'
                  className='w-fit'
                  disabled={busy}
                >
                  ذخیرهٔ نام مخاطب
                </Button>
              </form>

              <div className='grid gap-2 rounded-lg border p-3'>
                <h3 className='text-sm font-semibold'>دفترچه‌های عضو</h3>
                {owner.notebooks.length === 0 ? (
                  <p className='text-muted-foreground text-xs'>
                    این مخاطب عضو هیچ دفترچه‌ای نیست.
                  </p>
                ) : (
                  <ul className='grid gap-3'>
                    {owner.notebooks.map((membership) => (
                      <MembershipEditor
                        key={membership.id}
                        session={session}
                        contactId={owner.id}
                        membership={membership}
                        fields={fieldsFor(membership.id)}
                        onChanged={onChanged}
                      />
                    ))}
                  </ul>
                )}
              </div>

              {error && (
                <p role='alert' className='text-destructive text-sm leading-6'>
                  {error}
                </p>
              )}
              {notice && (
                <p
                  role='status'
                  className='text-sm text-emerald-700 dark:text-emerald-400'
                >
                  {notice}
                </p>
              )}

              <div className='flex flex-wrap items-center gap-2 border-t pt-3'>
                {allowRestore && (
                  <Button
                    type='button'
                    variant='outline'
                    size='sm'
                    disabled={busy}
                    onClick={() => void restoreContact()}
                  >
                    <RefreshCw aria-hidden='true' className='size-4' />
                    بازیابی مخاطب
                  </Button>
                )}
                {confirmDelete ? (
                  <>
                    <Button
                      type='button'
                      variant='destructive'
                      size='sm'
                      disabled={busy}
                      onClick={() => void deleteContact()}
                    >
                      تأیید حذف مخاطب
                    </Button>
                    <Button
                      type='button'
                      variant='ghost'
                      size='sm'
                      disabled={busy}
                      onClick={() => setConfirmDelete(false)}
                    >
                      انصراف
                    </Button>
                  </>
                ) : (
                  <Button
                    type='button'
                    variant='destructive'
                    size='sm'
                    disabled={busy}
                    onClick={() => setConfirmDelete(true)}
                  >
                    <Trash2 aria-hidden='true' className='size-4' />
                    حذف مخاطب
                  </Button>
                )}
              </div>
            </div>
          ) : (
            <p className='text-muted-foreground flex items-center gap-2 text-xs'>
              <UserRound aria-hidden='true' className='size-4' />
              ویرایش مخاطب در این نقش مجاز نیست.
            </p>
          )}
        </div>
      ) : null}
    </DetailModal>
  )
}
