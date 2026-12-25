import { useMemo, useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { Link } from '@tanstack/react-router'
import {
  BookUser,
  Eye,
  ListChecks,
  RefreshCw,
  Send,
  UsersRound,
} from 'lucide-react'
import { panelRequest, type PanelSession } from '@/stores/auth-store'
import {
  contactsListResponseSchema,
  notebooksResponseSchema,
  recipientSnapshotSchema,
  recipientSnapshotsListSchema,
  type ContactListItem,
  type ContactsListResponse,
  type RecipientSnapshotSummary,
} from '@/stores/p3-api'
import { usePanelSession } from '@/features/auth/session-context'
import { ForbiddenCard } from '@/features/p3/forbidden-card'
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Textarea } from '@/components/ui/textarea'
import { Header } from '@/components/layout/header'
import { Main } from '@/components/layout/main'
import { ThemeSwitch } from '@/components/theme-switch'
import { DetailModal } from '@/components/panel/detail-modal'
import {
  DataTable,
  TablePagination,
  type DataTableColumn,
  type DataTableState,
} from '@/components/panel/data-table'
import { formatTehranDateTime } from '@/shared/jalali'
import {
  buildRecipientPayload,
  contactDisplayName,
  contactsQuery,
  errorStatus,
  parseManualRecipients,
} from '@/shared/p3'
import { RecipientItemsTable } from './recipient-items-table'

const PER_PAGE_OPTIONS = [10, 20, 50] as const

function notebooksErrorMessage(status: string): string {
  if (status === '419')
    return 'نشست منقضی شده است. صفحه را تازه کنید و دوباره تلاش کنید.'
  if (status === '403')
    return 'دسترسی به دفترچه‌ها برای این نشست مجاز نیست.'
  return 'دریافت دفترچه‌ها ممکن نشد. اتصال به سرور را بررسی کنید.'
}

function contactsErrorMessage(status: string): string {
  if (status === '422')
    return 'پارامترهای جستجو یا صفحه‌بندی معتبر نیستند؛ جستجو را پاک کنید.'
  if (status === '419')
    return 'نشست منقضی شده است. صفحه را تازه کنید و دوباره تلاش کنید.'
  return 'دریافت مخاطبین ممکن نشد. اتصال به سرور را بررسی کنید.'
}

function snapshotsErrorMessage(status: string): string {
  if (status === '403')
    return 'دسترسی به فهرست گیرندگان فقط برای حساب مشتری مجاز است.'
  if (status === '419')
    return 'نشست منقضی شده است. صفحه را تازه کنید و دوباره تلاش کنید.'
  return 'دریافت تاریخچهٔ فهرست‌های گیرندگان ممکن نشد. اتصال به سرور را بررسی کنید.'
}

function createErrorMessage(status: string): string {
  if (status === '403')
    return 'ساخت فهرست گیرندگان فقط برای حساب مشتری با احراز هویت تأییدشده مجاز است.'
  if (status === '404')
    return 'یکی از دفترچه‌ها یا مخاطبین انتخاب‌شده پیدا نشد یا حذف شده است؛ انتخاب‌ها را تازه کنید.'
  if (status === '422')
    return 'انتخاب گیرندگان یا شماره‌های دستی معتبر نیست؛ حداقل یک گیرنده انتخاب کنید و شماره‌ها را بررسی کنید.'
  if (status === '419')
    return 'نشست منقضی شده است. صفحه را تازه کنید و دوباره تلاش کنید.'
  return 'ساخت فهرست گیرندگان انجام نشد. اتصال به سرور را بررسی کنید و دوباره تلاش کنید.'
}

function snapshotDetailErrorMessage(status: string): string {
  if (status === '404')
    return 'این فهرست گیرندگان پیدا نشد یا به حساب دیگری تعلق دارد.'
  if (status === '403')
    return 'دسترسی به این فهرست گیرندگان مجاز نیست.'
  if (status === '419')
    return 'نشست منقضی شده است. صفحه را تازه کنید و دوباره تلاش کنید.'
  return 'دریافت جزئیات فهرست گیرندگان ممکن نشد. اتصال به سرور را بررسی کنید.'
}

function contactName(contact: ContactListItem): string {
  if ('display_name_masked' in contact) return contact.display_name_masked
  return contactDisplayName(contact) || '—'
}

function contactMobile(contact: ContactListItem): string {
  return 'mobile_masked' in contact ? contact.mobile_masked : contact.mobile
}

function toggleId(
  values: readonly string[],
  id: string,
  checked: boolean
): string[] {
  if (checked) return values.includes(id) ? [...values] : [...values, id]
  return values.filter((value) => value !== id)
}

function RecipientsContent({ session }: { session: PanelSession }) {
  const queryClient = useQueryClient()
  const approved = session.identity_status === 'approved'
  const scope = [
    session.actor_id,
    session.account_id,
    session.support_id,
  ] as const

  const [selectedNotebookIds, setSelectedNotebookIds] = useState<string[]>([])
  const [selectedContactIds, setSelectedContactIds] = useState<string[]>([])
  const [manualText, setManualText] = useState('')
  const [searchInput, setSearchInput] = useState('')
  const [searchQ, setSearchQ] = useState('')
  const [contactsPage, setContactsPage] = useState(1)
  const [contactsPerPage, setContactsPerPage] = useState(10)
  const [busy, setBusy] = useState(false)
  const [createError, setCreateError] = useState('')
  const [createNotice, setCreateNotice] = useState('')
  const [createdSnapshot, setCreatedSnapshot] = useState<{
    summary: {
      id: string
      unique_count: number
      duplicate_count: number
      submitted_count: number
      created_at: string
    }
    items: ReturnType<typeof recipientSnapshotSchema.parse>['items']
  } | null>(null)
  const [selectedSnapshotId, setSelectedSnapshotId] = useState<string | null>(
    null
  )

  const notebooks = useQuery({
    queryKey: ['p3-recipient-notebooks', ...scope],
    queryFn: async ({ signal }) =>
      notebooksResponseSchema.parse(
        await panelRequest(
          'notebooks',
          'GET',
          undefined,
          undefined,
          undefined,
          signal
        )
      ),
    retry: false,
    gcTime: 0,
    staleTime: 0,
  })

  const contactQueryString = useMemo(
    () =>
      contactsQuery({
        q: searchQ,
        page: contactsPage,
        perPage: contactsPerPage,
      }),
    [searchQ, contactsPage, contactsPerPage]
  )

  const contacts = useQuery({
    queryKey: ['p3-recipient-contacts', ...scope, contactQueryString],
    queryFn: async ({ signal }): Promise<ContactsListResponse> =>
      contactsListResponseSchema.parse(
        await panelRequest(
          `contacts${contactQueryString ? '?' + contactQueryString : ''}`,
          'GET',
          undefined,
          undefined,
          undefined,
          signal
        )
      ),
    retry: false,
    gcTime: 0,
    staleTime: 0,
  })

  const snapshots = useQuery({
    queryKey: ['p3-recipient-snapshots', ...scope],
    queryFn: async ({ signal }) =>
      recipientSnapshotsListSchema.parse(
        await panelRequest(
          'recipients/snapshots',
          'GET',
          undefined,
          undefined,
          undefined,
          signal
        )
      ),
    retry: false,
    gcTime: 0,
    staleTime: 0,
  })

  const selectedSnapshot = useQuery({
    queryKey: ['p3-recipient-snapshot', ...scope, selectedSnapshotId],
    enabled: Boolean(selectedSnapshotId),
    queryFn: async ({ signal }) =>
      recipientSnapshotSchema.parse(
        await panelRequest(
          `recipients/snapshots/${selectedSnapshotId}`,
          'GET',
          undefined,
          undefined,
          undefined,
          signal
        )
      ),
    retry: false,
    gcTime: 0,
    staleTime: 0,
  })

  const activeNotebooks = (notebooks.data?.notebooks ?? []).filter(
    (notebook) => !notebook.deleted_at
  )
  const manualNumbers = useMemo(
    () => parseManualRecipients(manualText),
    [manualText]
  )

  const contactRows = contacts.data?.contacts ?? []
  const snapshotRows = snapshots.data?.snapshots ?? []

  function refreshNotebooks() {
    void queryClient.invalidateQueries({ queryKey: ['p3-recipient-notebooks'] })
  }

  function refreshSnapshots() {
    void queryClient.invalidateQueries({ queryKey: ['p3-recipient-snapshots'] })
  }

  function applySearch(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setSearchQ(searchInput.trim().slice(0, 100))
    setContactsPage(1)
  }

  function clearSearch() {
    setSearchInput('')
    setSearchQ('')
    setContactsPage(1)
  }

  function handleContactsPageChange(page: number) {
    setContactsPage(Math.max(1, Math.trunc(page)))
  }

  function handleContactsPerPageChange(perPage: number) {
    if (
      !PER_PAGE_OPTIONS.includes(perPage as (typeof PER_PAGE_OPTIONS)[number])
    ) {
      return
    }
    setContactsPerPage(perPage)
    setContactsPage(1)
  }

  async function createSnapshot() {
    if (busy) return
    setCreateError('')
    setCreateNotice('')
    if (!approved) {
      setCreateError(
        'برای ساخت فهرست گیرندگان، احراز هویت شما باید تأیید شده باشد.'
      )
      return
    }
    const payload = buildRecipientPayload({
      notebookIds: selectedNotebookIds,
      contactIds: selectedContactIds,
      manual: manualNumbers,
    })
    if (
      payload.notebook_ids.length === 0 &&
      payload.contact_ids.length === 0 &&
      payload.manual.length === 0
    ) {
      setCreateError(
        'حداقل یک دفترچه، یک مخاطب یا یک شمارهٔ موبایل دستی انتخاب کنید.'
      )
      return
    }
    if (payload.manual.some((value) => value.length > 25)) {
      setCreateError('هر شمارهٔ موبایل دستی حداکثر ۲۵ نویسه است.')
      return
    }
    setBusy(true)
    try {
      const result = recipientSnapshotSchema.parse(
        await panelRequest(
          'recipients/snapshots',
          'POST',
          session.csrf,
          payload
        )
      )
      setCreatedSnapshot({
        summary: {
          id: result.id,
          unique_count: result.unique_count,
          duplicate_count: result.duplicate_count,
          submitted_count: result.submitted_count,
          created_at: result.created_at,
        },
        items: result.items,
      })
      setCreateNotice(
        `فهرست گیرندگان با ${result.unique_count} گیرندهٔ یکتا ساخته شد.`
      )
      setSelectedNotebookIds([])
      setSelectedContactIds([])
      setManualText('')
      refreshSnapshots()
    } catch (err) {
      setCreateError(createErrorMessage(errorStatus(err)))
    } finally {
      setBusy(false)
    }
  }

  const contactColumns: readonly DataTableColumn<ContactListItem>[] = useMemo(
    () => [
      {
        id: 'select',
        header: 'انتخاب',
        cell: (contact) => (
          <input
            type='checkbox'
            aria-label={`انتخاب مخاطب ${contactMobile(contact)}`}
            checked={selectedContactIds.includes(contact.id)}
            disabled={!approved || busy}
            onChange={(event) =>
              setSelectedContactIds((previous) =>
                toggleId(previous, contact.id, event.target.checked)
              )
            }
          />
        ),
      },
      {
        id: 'name',
        header: 'نام',
        cell: (contact) => contactName(contact),
      },
      {
        id: 'mobile',
        header: 'شماره موبایل',
        cell: (contact) => (
          <bdi dir='ltr' className='font-mono text-xs'>
            {contactMobile(contact)}
          </bdi>
        ),
      },
    ],
    [approved, busy, selectedContactIds]
  )

  const snapshotColumns: readonly DataTableColumn<RecipientSnapshotSummary>[] =
    useMemo(
      () => [
        {
          id: 'created_at',
          header: 'تاریخ ساخت',
          cell: (snapshot) => formatTehranDateTime(snapshot.created_at, true),
        },
        {
          id: 'unique_count',
          header: 'گیرندگان یکتا',
          cell: (snapshot) => snapshot.unique_count,
        },
        {
          id: 'duplicate_count',
          header: 'تکراری حذف‌شده',
          cell: (snapshot) => snapshot.duplicate_count,
        },
        {
          id: 'actions',
          header: 'عملیات',
          cell: (snapshot) => (
            <Button
              type='button'
              size='sm'
              variant='outline'
              data-snapshot-id={snapshot.id}
              onClick={() => setSelectedSnapshotId(snapshot.id)}
            >
              <Eye aria-hidden='true' className='size-4' />
              مشاهدهٔ جزئیات
            </Button>
          ),
        },
      ],
      []
    )

  const contactsTableState: DataTableState = contacts.isPending
    ? 'loading'
    : contacts.isError
      ? 'error'
      : contactRows.length === 0
        ? 'empty'
        : 'ready'

  const snapshotsTableState: DataTableState = snapshots.isPending
    ? 'loading'
    : snapshots.isError
      ? 'error'
      : snapshotRows.length === 0
        ? 'empty'
        : 'ready'

  return (
    <>
      <Header>
        <div className='ms-auto'>
          <ThemeSwitch />
        </div>
      </Header>
      <Main className='grid min-w-0 gap-5'>
        <div className='grid gap-2'>
          <h1 className='text-2xl font-bold tracking-tight'>
            فهرست گیرندگان
          </h1>
          <p className='text-muted-foreground text-sm leading-6'>
            فهرست گیرندگان از دفترچه‌ها، مخاطبین و شماره‌های دستی ساخته می‌شود؛
            موبایل‌ها به شکل یکتا ذخیره می‌شوند و فهرست ساخته‌شده تغییرناپذیر
            است.
          </p>
        </div>

        {!approved && (
          <Alert data-testid='recipients-identity-gate' className='max-w-3xl'>
            <AlertTitle>احراز هویت تأیید نشده است</AlertTitle>
            <AlertDescription>
              برای ساخت فهرست گیرندگان باید وضعیت احراز هویت شما «تأییدشده»
              باشد. می‌توانید تاریخچهٔ فهرست‌های قبلی را ببینید یا از صفحهٔ{' '}
              <Link
                to='/identity'
                className='text-foreground font-medium underline underline-offset-4'
              >
                احراز هویت
              </Link>{' '}
              پروندهٔ خود را تکمیل و ارسال کنید.
            </AlertDescription>
          </Alert>
        )}

        <div
          className='grid min-w-0 gap-4'
          data-testid='recipient-builder'
          aria-disabled={!approved || busy}
        >
          <fieldset
            disabled={!approved || busy}
            className='m-0 grid min-w-0 gap-4 border-0 p-0'
          >
            <div className='grid min-w-0 gap-4 lg:grid-cols-2'>
              <Card className='min-w-0'>
                <CardHeader className='gap-2'>
                  <CardTitle className='flex items-center gap-2 text-base'>
                    <BookUser aria-hidden='true' className='size-5' />
                    انتخاب دفترچه
                  </CardTitle>
                  <CardDescription className='leading-6'>
                    همهٔ مخاطبین دفترچه‌های انتخاب‌شده وارد فهرست می‌شوند.
                  </CardDescription>
                </CardHeader>
                <CardContent className='grid gap-3'>
                  {notebooks.isPending && (
                    <p role='status' className='text-muted-foreground text-sm'>
                      در حال دریافت دفترچه‌ها…
                    </p>
                  )}
                  {notebooks.isError && (
                    <div role='alert' className='grid gap-2 text-sm'>
                      <p className='text-destructive'>
                        {notebooksErrorMessage(errorStatus(notebooks.error))}
                      </p>
                      <Button
                        type='button'
                        size='sm'
                        variant='outline'
                        className='w-fit'
                        onClick={refreshNotebooks}
                      >
                        <RefreshCw aria-hidden='true' className='size-4' />
                        تلاش دوباره
                      </Button>
                    </div>
                  )}
                  {notebooks.data && activeNotebooks.length === 0 && (
                    <p className='text-muted-foreground text-sm leading-6'>
                      هنوز دفترچهٔ فعالی ندارید. از صفحهٔ{' '}
                      <Link
                        to='/contacts'
                        className='text-foreground font-medium underline underline-offset-4'
                      >
                        دفترچه مخاطبین
                      </Link>{' '}
                      یک دفترچه بسازید.
                    </p>
                  )}
                  {activeNotebooks.length > 0 && (
                    <ul className='grid gap-2'>
                      {activeNotebooks.map((notebook) => (
                        <li key={notebook.id}>
                          <label className='flex min-h-10 cursor-pointer items-center justify-between gap-2 rounded-md border px-3 py-2 text-sm'>
                            <span className='flex items-center gap-2'>
                              <input
                                type='checkbox'
                                name='notebook_ids'
                                value={notebook.id}
                                checked={selectedNotebookIds.includes(
                                  notebook.id
                                )}
                                onChange={(event) =>
                                  setSelectedNotebookIds((previous) =>
                                    toggleId(
                                      previous,
                                      notebook.id,
                                      event.target.checked
                                    )
                                  )
                                }
                              />
                              <span>{notebook.name}</span>
                            </span>
                            <Badge variant='outline'>
                              {notebook.contact_count} مخاطب
                            </Badge>
                          </label>
                        </li>
                      ))}
                    </ul>
                  )}
                </CardContent>
              </Card>

              <Card className='min-w-0'>
                <CardHeader className='gap-2'>
                  <CardTitle className='flex items-center gap-2 text-base'>
                    <ListChecks aria-hidden='true' className='size-5' />
                    انتخاب مخاطب
                  </CardTitle>
                  <CardDescription className='leading-6'>
                    مخاطبین را جستجو و به‌صورت موردی انتخاب کنید؛ انتخاب‌ها بین
                    صفحه‌ها و جستجوها حفظ می‌شوند.
                  </CardDescription>
                </CardHeader>
                <CardContent className='grid min-w-0 gap-3'>
                  <form
                    className='flex min-w-0 flex-wrap items-end gap-2'
                    onSubmit={applySearch}
                    data-testid='recipient-contact-search-form'
                  >
                    <div className='grid min-w-[180px] flex-1 gap-1'>
                      <Label htmlFor='recipient-contact-search'>
                        جستجوی مخاطب (نام یا موبایل)
                      </Label>
                      <Input
                        id='recipient-contact-search'
                        name='contact_q'
                        maxLength={100}
                        value={searchInput}
                        disabled={!approved || busy}
                        onChange={(event) => setSearchInput(event.target.value)}
                        placeholder='نام یا شماره موبایل…'
                      />
                    </div>
                    <Button
                      type='submit'
                      variant='outline'
                      disabled={!approved || busy}
                    >
                      جستجو
                    </Button>
                    {searchQ !== '' && (
                      <Button
                        type='button'
                        variant='ghost'
                        disabled={!approved || busy}
                        onClick={clearSearch}
                      >
                        پاک‌سازی
                      </Button>
                    )}
                  </form>

                  <DataTable
                    testId='recipient-contacts-table'
                    columns={contactColumns}
                    rows={contactRows}
                    rowKey={(contact) => contact.id}
                    caption='فهرست مخاطبین برای انتخاب گیرنده'
                    state={contactsTableState}
                    loadingLabel='در حال دریافت مخاطبین…'
                    stale={contactsTableState === 'ready' && contacts.isFetching}
                    errorMessage={
                      contacts.isError
                        ? contactsErrorMessage(errorStatus(contacts.error))
                        : 'دریافت مخاطبین ممکن نشد.'
                    }
                    onRetry={() => void contacts.refetch()}
                    emptyTitle='مخاطبی یافت نشد'
                    emptyMessage={
                      searchQ
                        ? 'با جستجوی فعلی مخاطبی یافت نشد.'
                        : 'هنوز مخاطبی ثبت نشده است.'
                    }
                    minTableWidthClass='min-w-[440px]'
                    footer={
                      contacts.data ? (
                        <TablePagination
                          page={contacts.data.pagination.page}
                          totalPages={contacts.data.pagination.total_pages}
                          total={contacts.data.pagination.total}
                          perPage={contacts.data.pagination.per_page}
                          onPageChange={handleContactsPageChange}
                          onPerPageChange={handleContactsPerPageChange}
                          perPageOptions={PER_PAGE_OPTIONS}
                          disabled={contacts.isFetching || busy}
                        />
                      ) : null
                    }
                  />
                </CardContent>
              </Card>
            </div>

            <Card>
              <CardHeader className='gap-2'>
                <CardTitle className='flex items-center gap-2 text-base'>
                  <UsersRound aria-hidden='true' className='size-5' />
                  شماره‌های موبایل دستی
                </CardTitle>
                <CardDescription className='leading-6'>
                  هر شماره را در یک خط یا با ویرگول جدا کنید. شماره‌های فارسی،
                  عربی و پیش‌شماره‌های مختلف هنگام ساخت به شکل یکتا یکسان‌سازی
                  می‌شوند.
                </CardDescription>
              </CardHeader>
              <CardContent className='grid gap-3'>
                <div className='grid gap-1'>
                  <Label htmlFor='recipient-manual-mobiles'>
                    شماره‌های موبایل دستی (اختیاری)
                  </Label>
                  <Textarea
                    id='recipient-manual-mobiles'
                    name='manual'
                    dir='ltr'
                    rows={4}
                    value={manualText}
                    disabled={!approved || busy}
                    onChange={(event) => setManualText(event.target.value)}
                    placeholder={'09120000000\n09120000001'}
                  />
                  <p
                    className='text-muted-foreground text-xs'
                    data-testid='manual-count'
                  >
                    {manualNumbers.length} شمارهٔ دستی شناسایی شد.
                  </p>
                </div>
              </CardContent>
            </Card>
          </fieldset>

          <Card>
            <CardContent className='flex flex-wrap items-center justify-between gap-3 p-4'>
              <div className='flex flex-wrap items-center gap-2 text-sm'>
                <Badge variant='outline'>
                  دفترچه: {selectedNotebookIds.length}
                </Badge>
                <Badge variant='outline'>
                  مخاطب: {selectedContactIds.length}
                </Badge>
                <Badge variant='outline'>دستی: {manualNumbers.length}</Badge>
              </div>
              <Button
                type='button'
                data-testid='create-recipient-snapshot'
                disabled={!approved || busy}
                onClick={() => void createSnapshot()}
              >
                <Send aria-hidden='true' className='size-4' />
                {busy ? 'در حال ساخت…' : 'ساخت فهرست گیرندگان'}
              </Button>
            </CardContent>
          </Card>

          {createError && (
            <p
              role='alert'
              className='text-destructive text-sm leading-6'
              data-testid='recipient-create-error'
            >
              {createError}
            </p>
          )}
          {createNotice && (
            <p
              role='status'
              className='text-sm leading-6 text-emerald-700 dark:text-emerald-400'
              data-testid='recipient-create-notice'
            >
              {createNotice}
            </p>
          )}
        </div>

        {createdSnapshot && (
          <Card data-testid='recipient-create-result'>
            <CardHeader className='gap-2'>
              <CardTitle className='text-base'>
                فهرست گیرندگان ساخته‌شده
              </CardTitle>
              <CardDescription className='leading-6'>
                این فهرست تغییرناپذیر است و در تاریخچهٔ پایین صفحه نیز ثبت شده
                است.
              </CardDescription>
            </CardHeader>
            <CardContent className='grid min-w-0 gap-4'>
              <dl className='grid gap-3 text-sm sm:grid-cols-4'>
                <div>
                  <dt className='text-muted-foreground'>گیرندگان یکتا</dt>
                  <dd className='font-semibold'>
                    {createdSnapshot.summary.unique_count}
                  </dd>
                </div>
                <div>
                  <dt className='text-muted-foreground'>تکراری حذف‌شده</dt>
                  <dd className='font-semibold'>
                    {createdSnapshot.summary.duplicate_count}
                  </dd>
                </div>
                <div>
                  <dt className='text-muted-foreground'>ورودی‌ها</dt>
                  <dd className='font-semibold'>
                    {createdSnapshot.summary.submitted_count}
                  </dd>
                </div>
                <div>
                  <dt className='text-muted-foreground'>تاریخ ساخت</dt>
                  <dd>{formatTehranDateTime(createdSnapshot.summary.created_at, true)}</dd>
                </div>
              </dl>
              <RecipientItemsTable
                items={createdSnapshot.items}
                testId='created-recipient-items'
                caption='گیرندگان یکتای فهرست ساخته‌شده'
              />
            </CardContent>
          </Card>
        )}

        <Card className='min-w-0'>
          <CardHeader className='gap-2'>
            <div className='flex flex-wrap items-start justify-between gap-2'>
              <div className='grid gap-1'>
                <CardTitle className='text-base'>
                  تاریخچهٔ فهرست‌های گیرندگان
                </CardTitle>
                <CardDescription className='leading-6'>
                  هر فهرست یک تصویر تغییرناپذیر از گیرندگان یکتاست.
                </CardDescription>
              </div>
              <Button
                type='button'
                size='sm'
                variant='outline'
                disabled={snapshots.isFetching}
                onClick={refreshSnapshots}
              >
                <RefreshCw
                  aria-hidden='true'
                  className={
                    snapshots.isFetching
                      ? 'size-4 motion-safe:animate-spin'
                      : 'size-4'
                  }
                />
                به‌روزرسانی
              </Button>
            </div>
          </CardHeader>
          <CardContent className='min-w-0'>
            <DataTable
              testId='recipient-snapshots-table'
              columns={snapshotColumns}
              rows={snapshotRows}
              rowKey={(snapshot) => snapshot.id}
              caption='تاریخچهٔ فهرست‌های گیرندگان'
              state={snapshotsTableState}
              loadingLabel='در حال دریافت تاریخچه…'
              stale={snapshotsTableState === 'ready' && snapshots.isFetching}
              errorMessage={
                snapshots.isError
                  ? snapshotsErrorMessage(errorStatus(snapshots.error))
                  : 'دریافت تاریخچه ممکن نشد.'
              }
              onRetry={() => void snapshots.refetch()}
              emptyTitle='هنوز فهرست گیرندانی ساخته نشده است'
              emptyMessage='پس از ساخت نخستین فهرست، خلاصهٔ آن اینجا نمایش داده می‌شود.'
              minTableWidthClass='min-w-[560px]'
            />
          </CardContent>
        </Card>
      </Main>

      {selectedSnapshotId && (
        <DetailModal
          open
          onOpenChange={(open) => {
            if (!open) setSelectedSnapshotId(null)
          }}
          title='جزئیات فهرست گیرندگان'
          description='تصویر تغییرناپذیر گیرندگان یکتا و شمارندگان ورودی.'
          className='max-h-[85svh] overflow-y-auto sm:max-w-3xl'
          loading={selectedSnapshot.isPending}
          error={
            selectedSnapshot.isError
              ? snapshotDetailErrorMessage(errorStatus(selectedSnapshot.error))
              : null
          }
          onRetry={() => void selectedSnapshot.refetch()}
          footer={
            <Button
              type='button'
              variant='outline'
              onClick={() => setSelectedSnapshotId(null)}
            >
              بستن
            </Button>
          }
        >
          {selectedSnapshot.data && (
            <div className='grid min-w-0 gap-4' data-testid='recipient-detail'>
              <dl className='grid gap-3 text-sm sm:grid-cols-4'>
                <div>
                  <dt className='text-muted-foreground'>گیرندگان یکتا</dt>
                  <dd className='font-semibold'>
                    {selectedSnapshot.data.unique_count}
                  </dd>
                </div>
                <div>
                  <dt className='text-muted-foreground'>تکراری حذف‌شده</dt>
                  <dd className='font-semibold'>
                    {selectedSnapshot.data.duplicate_count}
                  </dd>
                </div>
                <div>
                  <dt className='text-muted-foreground'>ورودی‌ها</dt>
                  <dd className='font-semibold'>
                    {selectedSnapshot.data.submitted_count}
                  </dd>
                </div>
                <div>
                  <dt className='text-muted-foreground'>تاریخ ساخت</dt>
                  <dd>
                    {formatTehranDateTime(selectedSnapshot.data.created_at, true)}
                  </dd>
                </div>
              </dl>
              <RecipientItemsTable
                items={selectedSnapshot.data.items}
                testId='recipient-detail-items'
                caption='گیرندگان یکتای فهرست انتخاب‌شده'
              />
            </div>
          )}
        </DetailModal>
      )}
    </>
  )
}

export function RecipientsPage() {
  const session = usePanelSession()
  const allowed =
    session.role === 'customer' && session.support_id === null

  return (
    <>
      <Header>
        <div className='ms-auto'>
          <ThemeSwitch />
        </div>
      </Header>
      <Main>
        {!allowed ? (
          <ForbiddenCard
            title='دسترسی به فهرست گیرندگان مجاز نیست'
            description='این صفحه فقط برای حساب مشتری مجاز است؛ مدیران و نشست‌های پشتیبانی به فهرست گیرندگان دسترسی ندارند.'
          />
        ) : (
          <RecipientsContent
            key={`${session.actor_id}:${session.account_id ?? ''}:${session.identity_status ?? ''}`}
            session={session}
          />
        )}
      </Main>
    </>
  )
}
