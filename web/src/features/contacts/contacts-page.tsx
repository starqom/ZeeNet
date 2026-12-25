import { useMemo, useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import {
  BookUser,
  Eye,
  RefreshCw,
  RotateCcw,
  Upload,
  UsersRound,
} from 'lucide-react'
import {
  panelRequest,
  type PanelSession,
} from '@/stores/auth-store'
import {
  contactsListResponseSchema,
  notebooksResponseSchema,
  type ContactListItem,
  type ContactsListResponse,
} from '@/stores/p3-api'
import { usePanelSession } from '@/features/auth/session-context'
import { ForbiddenCard } from '@/features/p3/forbidden-card'
import { Alert, AlertDescription } from '@/components/ui/alert'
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
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { Header } from '@/components/layout/header'
import { Main } from '@/components/layout/main'
import { ThemeSwitch } from '@/components/theme-switch'
import {
  DataTable,
  TablePagination,
  type DataTableColumn,
  type DataTableState,
} from '@/components/panel/data-table'
import {
  contactDisplayName,
  contactsQuery,
  errorStatus,
} from '@/shared/p3'
import { ContactCreateCard } from './contact-create-card'
import { ContactDetailsModal } from './contact-details-modal'
import { ImportPanel } from './import-panel'
import { NotebooksPanel } from './notebooks-panel'

function notebooksErrorMessage(status: string): string {
  if (status === '422')
    return 'پارامترهای دریافت دفترچه‌ها معتبر نیستند. صفحه را تازه کنید.'
  if (status === '403')
    return 'دسترسی به دفترچه‌ها برای این نقش یا نشست مجاز نیست.'
  if (status === '419')
    return 'نشست منقضی شده است. صفحه را تازه کنید و دوباره تلاش کنید.'
  return 'دریافت دفترچه‌ها ممکن نشد. اتصال به سرور را بررسی کنید.'
}

function contactsErrorMessage(status: string): string {
  if (status === '422')
    return 'پارامترهای جستجو یا صفحه‌بندی معتبر نیستند؛ فیلترها را پاک کنید.'
  if (status === '404')
    return 'دفترچهٔ انتخاب‌شده پیدا نشد یا حذف شده است.'
  if (status === '403')
    return 'دسترسی به فهرست مخاطبین برای این نقش یا نشست مجاز نیست.'
  if (status === '419')
    return 'نشست منقضی شده است. صفحه را تازه کنید و دوباره تلاش کنید.'
  return 'دریافت فهرست مخاطبین ممکن نشد. اتصال به سرور را بررسی کنید.'
}

const PER_PAGE_OPTIONS = [10, 20, 50] as const

type ContactFilters = {
  q: string
  notebookId: string
  includeDeleted: boolean
  page: number
  perPage: number
}

function ContactRowActions({
  contact,
  session,
  includeDeleted,
  onOpenDetails,
  onRestored,
}: {
  contact: ContactListItem
  session: PanelSession
  includeDeleted: boolean
  onOpenDetails: () => void
  onRestored: () => void
}) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function restore() {
    if (busy) return
    setBusy(true)
    setError('')
    try {
      await panelRequest(
        `contacts/${contact.id}/restore`,
        'POST',
        session.csrf,
        {}
      )
      onRestored()
    } catch (err) {
      setError(
        errorStatus(err) === '404'
          ? 'مخاطب پیدا نشد.'
          : 'بازیابی مخاطب انجام نشد.'
      )
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className='flex flex-wrap items-center gap-2'>
      <Button
        type='button'
        size='sm'
        variant='outline'
        onClick={onOpenDetails}
      >
        <Eye aria-hidden='true' className='size-4' />
        جزئیات
      </Button>
      {includeDeleted && (
        <Button
          type='button'
          size='sm'
          variant='outline'
          disabled={busy}
          onClick={() => void restore()}
        >
          <RotateCcw aria-hidden='true' className='size-4' />
          {busy ? 'در حال بازیابی…' : 'بازیابی'}
        </Button>
      )}
      {error && (
        <span role='alert' className='text-destructive text-xs'>
          {error}
        </span>
      )}
    </div>
  )
}

function ContactsContent({
  session,
  isSupport,
  canWrite,
}: {
  session: PanelSession
  isSupport: boolean
  canWrite: boolean
}) {
  const queryClient = useQueryClient()
  const [section, setSection] = useState('contacts')
  const [notebooksIncludeDeleted, setNotebooksIncludeDeleted] = useState(false)
  const [qInput, setQInput] = useState('')
  const [filters, setFilters] = useState<ContactFilters>({
    q: '',
    notebookId: '',
    includeDeleted: false,
    page: 1,
    perPage: 20,
  })
  const [selectedContactId, setSelectedContactId] = useState<string | null>(
    null
  )

  const supportHeader = session.support_id ?? undefined
  const scope = [
    session.actor_id,
    session.account_id,
    session.support_id,
  ] as const

  const notebooks = useQuery({
    queryKey: [
      'p3-notebooks',
      ...scope,
      supportHeader,
      { includeDeleted: notebooksIncludeDeleted },
    ],
    queryFn: async ({ signal }) =>
      notebooksResponseSchema.parse(
        await panelRequest(
          `notebooks${notebooksIncludeDeleted ? '?include_deleted=1' : ''}`,
          'GET',
          undefined,
          undefined,
          supportHeader,
          signal
        )
      ),
    retry: false,
    gcTime: 0,
    staleTime: 0,
  })

  const queryString = useMemo(
    () =>
      contactsQuery({
        q: filters.q,
        notebookId: filters.notebookId || undefined,
        includeDeleted: filters.includeDeleted,
        page: filters.page,
        perPage: filters.perPage,
      }),
    [filters]
  )

  const contacts = useQuery({
    queryKey: ['p3-contacts', ...scope, supportHeader, queryString],
    queryFn: async ({ signal }): Promise<ContactsListResponse> =>
      contactsListResponseSchema.parse(
        await panelRequest(
          `contacts${queryString ? '?' + queryString : ''}`,
          'GET',
          undefined,
          undefined,
          supportHeader,
          signal
        )
      ),
    retry: false,
    gcTime: 0,
    staleTime: 0,
  })

  const notebookRows = notebooks.data?.notebooks ?? []
  const activeNotebooks = notebookRows.filter((notebook) => !notebook.deleted_at)

  function refreshNotebooks() {
    void queryClient.invalidateQueries({ queryKey: ['p3-notebooks'] })
  }

  function refreshContacts() {
    void queryClient.invalidateQueries({ queryKey: ['p3-contacts'] })
  }

  function refreshAll() {
    refreshNotebooks()
    refreshContacts()
  }

  function applySearch(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const nextQ = qInput.trim().slice(0, 100)
    setFilters((previous) => ({ ...previous, q: nextQ, page: 1 }))
  }

  function clearSearch() {
    setQInput('')
    setFilters((previous) => ({ ...previous, q: '', page: 1 }))
  }

  function handlePageChange(page: number) {
    setFilters((previous) => ({
      ...previous,
      page: Math.max(1, Math.trunc(page)),
    }))
  }

  function handlePerPageChange(perPage: number) {
    if (!PER_PAGE_OPTIONS.includes(perPage as (typeof PER_PAGE_OPTIONS)[number]))
      return
    setFilters((previous) => ({ ...previous, perPage, page: 1 }))
  }

  const columns: readonly DataTableColumn<ContactListItem>[] = useMemo(
    () => [
      {
        id: 'contact',
        header: 'مخاطب',
        cell: (contact) =>
          'mobile_masked' in contact ? (
            <span className='font-medium'>{contact.display_name_masked}</span>
          ) : (
            <span className='font-medium'>
              {contactDisplayName(contact) || '—'}
            </span>
          ),
      },
      {
        id: 'mobile',
        header: 'شماره موبایل',
        cell: (contact) => (
          <bdi dir='ltr' className='font-mono text-xs'>
            {'mobile_masked' in contact
              ? contact.mobile_masked
              : contact.mobile}
          </bdi>
        ),
      },
      {
        id: 'actions',
        header: 'عملیات',
        cell: (contact) => (
          <ContactRowActions
            contact={contact}
            session={session}
            includeDeleted={canWrite && filters.includeDeleted}
            onOpenDetails={() => setSelectedContactId(contact.id)}
            onRestored={() => {
              refreshAll()
              refreshNotebooks()
            }}
          />
        ),
      },
    ],
    // ContactRowActions depends on stable session/filters values and callbacks.
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [filters.includeDeleted, canWrite, session]
  )

  const rows = contacts.data?.contacts ?? []
  const tableState: DataTableState = contacts.isPending
    ? 'loading'
    : contacts.isError
      ? 'error'
      : rows.length === 0
        ? 'empty'
        : 'ready'
  const hasActiveFilters =
    filters.q !== '' || filters.notebookId !== '' || filters.includeDeleted

  return (
    <>
        <div className='grid gap-2'>
          <h1 className='text-2xl font-bold tracking-tight'>
            دفترچه مخاطبین
          </h1>
          <p className='text-muted-foreground text-sm leading-6'>
            مخاطبین بین دفترچه‌ها مشترک‌اند؛ هر عضویت می‌تواند مقادیر سفارشی
            مستقل داشته باشد و حذف یا بازیابی فقط پروفایل مشترک را تغییر می‌دهد.
          </p>
        </div>

        {isSupport && (
          <Alert className='mb-4 max-w-3xl' data-testid='support-readonly-notice'>
            <AlertDescription>
              نمای پشتیبانی فقط‌خواندنی است؛ شمارهٔ موبایل و نام مخاطبین پوشیده
              نمایش داده می‌شوند و امکان ساخت، ویرایش، حذف یا ورود فایل وجود
              ندارد.
            </AlertDescription>
          </Alert>
        )}

        <Tabs value={section} onValueChange={setSection} className='min-w-0'>
          <TabsList className='mb-4 h-auto w-full flex-wrap justify-start sm:w-fit'>
            <TabsTrigger value='contacts' data-testid='contacts-tab'>
              <UsersRound aria-hidden='true' className='size-4' />
              مخاطبین
            </TabsTrigger>
            <TabsTrigger value='notebooks' data-testid='notebooks-tab'>
              <BookUser aria-hidden='true' className='size-4' />
              دفترچه‌ها و فیلدها
            </TabsTrigger>
            {canWrite && (
              <TabsTrigger value='import' data-testid='import-tab'>
                <Upload aria-hidden='true' className='size-4' />
                ورود از فایل
              </TabsTrigger>
            )}
          </TabsList>

          <TabsContent value='contacts' className='grid min-w-0 gap-4'>
            {canWrite && (
              <ContactCreateCard
                session={session}
                notebooks={activeNotebooks}
                onCreated={refreshAll}
              />
            )}

            <Card>
              <CardHeader className='gap-2'>
                <div className='flex flex-wrap items-start justify-between gap-2'>
                  <div className='grid gap-1'>
                    <CardTitle className='text-base'>
                      فهرست مخاطبین
                    </CardTitle>
                    <CardDescription className='leading-6'>
                      جستجو با نام یا شمارهٔ موبایل (ارقام فارسی، عربی و صفر
                      ابتدایی حفظ می‌شود).
                    </CardDescription>
                  </div>
                  <Button
                    type='button'
                    variant='outline'
                    size='sm'
                    disabled={contacts.isFetching}
                    onClick={refreshContacts}
                  >
                    <RefreshCw
                      aria-hidden='true'
                      className={
                        contacts.isFetching
                          ? 'size-4 motion-safe:animate-spin'
                          : 'size-4'
                      }
                    />
                    به‌روزرسانی
                  </Button>
                </div>
              </CardHeader>
              <CardContent className='grid min-w-0 gap-4'>
                <form
                  className='flex min-w-0 flex-wrap items-end gap-2'
                  onSubmit={applySearch}
                  data-testid='contacts-search-form'
                >
                  <div className='grid min-w-[200px] flex-1 gap-1'>
                    <Label htmlFor='contacts-search-q'>
                      جستجوی مخاطب (نام یا موبایل)
                    </Label>
                    <Input
                      id='contacts-search-q'
                      name='q'
                      maxLength={100}
                      value={qInput}
                      onChange={(event) => setQInput(event.target.value)}
                      placeholder='نام یا شماره موبایل…'
                    />
                  </div>
                  <Button type='submit' variant='outline'>
                    جستجو
                  </Button>
                  {filters.q !== '' && (
                    <Button type='button' variant='ghost' onClick={clearSearch}>
                      پاک‌سازی جستجو
                    </Button>
                  )}
                </form>

                <div className='flex min-w-0 flex-wrap items-end gap-3'>
                  <div className='grid min-w-[180px] flex-1 gap-1 sm:max-w-xs'>
                    <Label htmlFor='contacts-notebook-filter'>
                      فیلتر دفترچه
                    </Label>
                    <select
                      id='contacts-notebook-filter'
                      name='notebook_filter'
                      className='border-input bg-transparent focus-visible:ring-ring h-9 w-full rounded-md border px-3 text-sm shadow-xs focus-visible:ring-[3px] focus-visible:outline-none disabled:opacity-50'
                      value={filters.notebookId}
                      onChange={(event) =>
                        setFilters((previous) => ({
                          ...previous,
                          notebookId: event.target.value,
                          page: 1,
                        }))
                      }
                    >
                      <option value=''>همهٔ دفترچه‌ها</option>
                      {activeNotebooks.map((notebook) => (
                        <option key={notebook.id} value={notebook.id}>
                          {notebook.name}
                        </option>
                      ))}
                    </select>
                  </div>
                  {canWrite && (
                    <label className='flex min-h-9 items-center gap-2 text-sm'>
                      <input
                        type='checkbox'
                        name='include_deleted'
                        checked={filters.includeDeleted}
                        onChange={(event) =>
                          setFilters((previous) => ({
                            ...previous,
                            includeDeleted: event.target.checked,
                            page: 1,
                          }))
                        }
                      />
                      نمایش مخاطبین حذف‌شده
                    </label>
                  )}
                </div>

                {filters.q !== '' && (
                  <p className='text-muted-foreground text-xs' role='status'>
                    جستجوی فعال برای: <span className='font-medium'>{filters.q}</span>
                  </p>
                )}

                <DataTable
                  testId='contacts-table'
                  columns={columns}
                  rows={rows}
                  rowKey={(contact) => contact.id}
                  caption='فهرست مخاطبین حساب'
                  state={tableState}
                  loadingLabel='در حال دریافت مخاطبین…'
                  stale={tableState === 'ready' && contacts.isFetching}
                  errorMessage={
                    contacts.isError
                      ? contactsErrorMessage(errorStatus(contacts.error))
                      : 'دریافت فهرست مخاطبین ممکن نشد.'
                  }
                  onRetry={() => void contacts.refetch()}
                  emptyTitle='مخاطبی یافت نشد'
                  emptyMessage={
                    hasActiveFilters
                      ? 'با فیلترهای فعلی مخاطبی یافت نشد؛ جستجو یا فیلترها را تغییر دهید.'
                      : 'هنوز مخاطبی ثبت نشده است.'
                  }
                  minTableWidthClass={
                    isSupport ? 'min-w-[460px]' : 'min-w-[620px]'
                  }
                  footer={
                    contacts.data ? (
                      <TablePagination
                        page={contacts.data.pagination.page}
                        totalPages={contacts.data.pagination.total_pages}
                        total={contacts.data.pagination.total}
                        perPage={contacts.data.pagination.per_page}
                        onPageChange={handlePageChange}
                        onPerPageChange={handlePerPageChange}
                        perPageOptions={PER_PAGE_OPTIONS}
                        disabled={contacts.isFetching}
                      />
                    ) : null
                  }
                />
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value='notebooks' className='min-w-0'>
            <NotebooksPanel
              session={session}
              canWrite={canWrite}
              notebooks={notebookRows}
              loading={notebooks.isPending}
              fetching={notebooks.isFetching}
              error={
                notebooks.isError
                  ? notebooksErrorMessage(errorStatus(notebooks.error))
                  : null
              }
              includeDeleted={notebooksIncludeDeleted}
              onIncludeDeletedChange={setNotebooksIncludeDeleted}
              onRetry={() => void notebooks.refetch()}
              onChanged={refreshAll}
            />
          </TabsContent>

          {canWrite && (
            <TabsContent value='import' className='min-w-0'>
              <ImportPanel
                session={session}
                notebooks={activeNotebooks}
                onImported={refreshAll}
              />
            </TabsContent>
          )}
        </Tabs>

        {selectedContactId && (
          <ContactDetailsModal
            contactId={selectedContactId}
            notebooks={activeNotebooks}
            session={session}
            canWrite={canWrite}
            isSupport={isSupport}
            allowRestore={canWrite && filters.includeDeleted}
            onClose={() => setSelectedContactId(null)}
            onChanged={refreshAll}
          />
        )}
    </>
  )
}

export function ContactsPage() {
  const session = usePanelSession()
  const isSupport = session.role === 'admin' && session.support_id !== null
  const isCustomer = session.role === 'customer' && session.support_id === null
  const allowed = isCustomer || isSupport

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
            title='دسترسی به دفترچه مخاطبین مجاز نیست'
            description='این صفحه فقط برای حساب مشتری یا نشست پشتیبانی فعال با دسترسی پوشیده‌شده قابل استفاده است؛ مدیران بدون نشست پشتیبانی به داده‌های مخاطبین دسترسی ندارند.'
          />
        ) : (
          <div className='grid gap-4'>
            <Badge variant='outline' className='w-fit'>
              {isSupport ? 'نمای پشتیبانی (فقط‌خواندنی)' : 'حساب مشتری'}
            </Badge>
            <ContactsContent
              key={`${session.actor_id}:${session.account_id ?? ''}:${session.support_id ?? ''}`}
              session={session}
              isSupport={isSupport}
              canWrite={isCustomer}
            />
          </div>
        )}
      </Main>
    </>
  )
}
