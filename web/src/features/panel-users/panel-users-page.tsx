import { useEffect, useMemo, useRef, useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import {
  Eye,
  RefreshCw,
  ShieldAlert,
  UserRoundCog,
  UsersRound,
  X,
} from 'lucide-react'
import {
  panelRequest,
  sessionSchema,
  supportTargetsSchema,
  type PanelSession,
  type SupportTarget,
  type SupportTargetsResponse,
} from '@/stores/auth-store'
import { broadcastSession } from '@/stores/session-sync'
import { usePanelSession } from '@/features/auth/session-context'
import { Button } from '@/components/ui/button'
import { Card, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from '@/components/ui/tooltip'
import { Header } from '@/components/layout/header'
import { Main } from '@/components/layout/main'
import { ThemeSwitch } from '@/components/theme-switch'
import { ConfirmDialog } from '@/components/confirm-dialog'
import {
  DataTable,
  TablePagination,
  type DataTableColumn,
  type DataTableState,
} from '@/components/panel/data-table.tsx'
import { DetailModal } from '@/components/panel/detail-modal.tsx'
import {
  PageStatsStrip,
  type PageStatCard,
} from '@/components/panel/page-stats-strip.tsx'
import { StatusCounterFilter } from '@/components/panel/status-counter-filter.tsx'
import {
  UniversalAdvancedFilter,
  type FilterValues,
} from '@/components/panel/universal-advanced-filter.tsx'
import {
  filterScopeKey,
  loadPersistedFilters,
  persistFilters,
  type FilterScope,
} from '@/shared/filter-persistence.ts'
import { formatTehranDate, formatTehranDateTime } from '@/shared/jalali.ts'
import {
  defaultUsersFilterState,
  usersFilterToPersisted,
  usersFilterToQuery,
  usersStateFromPersisted,
  usersTableRegistry,
  validateUsersFilterValue,
  type SortDirection,
  type UsersFilterState,
  type UsersSortKey,
} from '@/shared/table-registry.ts'

function listErrorMessage(error: unknown) {
  const status = error instanceof Error ? error.message : ''
  if (status === '403')
    return 'دسترسی به فهرست کاربران برای این نشست مجاز نیست.'
  if (status === '419')
    return 'نشست منقضی شده است. صفحه را تازه کنید و دوباره تلاش کنید.'
  if (status === '401')
    return 'نشست شما منقضی شده است. دوباره وارد شوید.'
  return 'ارتباط با سرور برقرار نشد یا دریافت فهرست کاربران ممکن نشد.'
}

function supportErrorMessage(error: unknown) {
  const status = error instanceof Error ? error.message : ''
  if (status === '422')
    return 'دلیل پشتیبانی معتبر نیست؛ متن غیرخالی و حداکثر ۱۶۰ نویسه وارد کنید.'
  if (status === '403' || status === '404')
    return 'ورود به پشتیبانی این حساب مجاز نیست یا حساب دیگر فعال نیست.'
  if (status === '419')
    return 'نشست منقضی شده است. صفحه را تازه کنید و دوباره تلاش کنید.'
  if (status === '429')
    return 'تعداد درخواست‌ها زیاد است. کمی بعد دوباره تلاش کنید.'
  return 'ورود به حالت پشتیبانی انجام نشد. اتصال به سرور را بررسی کنید و دوباره تلاش کنید.'
}

const statusLabels: Record<SupportTarget['status'], string> = {
  new: 'جدید',
  established: 'قدیمی‌تر',
  unknown: 'نامشخص',
}

const sortKeys: readonly UsersSortKey[] = [
  'created_at',
  'label',
  'masked_id',
  'account_id',
]

function safeDateRangeChip(
  from: string,
  to: string
): string {
  const fromText = from ? formatTehranDate(from) : '—'
  if (!to) return `از ${fromText}`
  const endMillis = new Date(to).getTime()
  const toText = Number.isNaN(endMillis)
    ? '—'
    : formatTehranDate(new Date(endMillis - 1).toISOString())
  return `از ${fromText} تا ${toText}`
}

export function PanelUsersPage() {
  const session = usePanelSession()
  const isAdmin = session.role === 'admin'
  const inSupport = Boolean(session.support_id)
  const allowed = isAdmin && !inSupport
  const scope = useMemo<FilterScope>(
    () => ({
      actorId: session.actor_id,
      accountId: session.account_id,
      supportId: session.support_id,
      role: session.role,
      tableId: usersTableRegistry.tableId,
      generation: session.navigation_generation,
    }),
    [
      session.actor_id,
      session.account_id,
      session.support_id,
      session.role,
      session.navigation_generation,
    ]
  )
  const scopeKey = filterScopeKey(scope)
  return (
    <PanelUsersContent
      key={scopeKey}
      session={session}
      isAdmin={isAdmin}
      inSupport={inSupport}
      allowed={allowed}
      scope={scope}
    />
  )
}

function PanelUsersContent({
  session,
  isAdmin,
  inSupport,
  allowed,
  scope,
}: {
  session: PanelSession
  isAdmin: boolean
  inSupport: boolean
  allowed: boolean
  scope: FilterScope
}) {
  const queryClient = useQueryClient()
  const [selected, setSelected] = useState<SupportTarget | null>(null)
  const [details, setDetails] = useState<SupportTarget | null>(null)
  const [reason, setReason] = useState('')
  const [busy, setBusy] = useState(false)
  const [dialogError, setDialogError] = useState('')
  const requestSeq = useRef(0)
  const controllerRef = useRef<AbortController | null>(null)
  const detailsTriggerRef = useRef<HTMLButtonElement>(null)
  const supportTriggerRef = useRef<HTMLButtonElement>(null)
  const [filterVersion, setFilterVersion] = useState(0)

  const [state, setState] = useState<UsersFilterState>(() => {
    if (!allowed) return { ...defaultUsersFilterState }
    const persisted = loadPersistedFilters(
      scope,
      usersTableRegistry.allowedPersistenceKeys,
      validateUsersFilterValue
    )
    return usersStateFromPersisted(persisted)
  })

  useEffect(() => {
    if (!allowed) return
    persistFilters(
      scope,
      usersFilterToPersisted(state),
      usersTableRegistry.allowedPersistenceKeys
    )
  }, [allowed, scope, state])

  const queryString = useMemo(
    () => new URLSearchParams(usersFilterToQuery(state)).toString(),
    [state]
  )

  const targets = useQuery({
    queryKey: [
      'support-targets',
      scope.actorId,
      scope.supportId,
      session.csrf,
      queryString,
    ],
    queryFn: async ({ signal }) =>
      supportTargetsSchema.parse(
        await panelRequest(
          'admin/support-targets?' + queryString,
          'GET',
          undefined,
          undefined,
          undefined,
          signal
        )
      ),
    enabled: allowed,
    retry: false,
    gcTime: 0,
    staleTime: 0,
  })

  useEffect(
    () => () => {
      controllerRef.current?.abort()
    },
    []
  )

  function applyExternalFilters(patch: Partial<UsersFilterState>) {
    setState((previous) => ({ ...previous, ...patch, page: 1 }))
    setFilterVersion((value) => value + 1)
  }

  function handleStatCardClick(
    status: '' | 'new' | 'established' | 'unknown'
  ) {
    applyExternalFilters({ status })
  }

  function handleRemoveFilter(filterId: string) {
    if (filterId === 'q') applyExternalFilters({ q: '' })
    else if (filterId === 'status') applyExternalFilters({ status: '' })
    else if (filterId === 'created_range')
      applyExternalFilters({ createdFrom: '', createdTo: '' })
  }

  function handleResetFilters() {
    setState((previous) => ({
      ...previous,
      q: '',
      status: '',
      createdFrom: '',
      createdTo: '',
      page: 1,
    }))
    setFilterVersion((value) => value + 1)
  }

  function handleApply(next: FilterValues) {
    const statusValue = next.status ?? ''
    const nextStatus: UsersFilterState['status'] =
      statusValue === 'new' ||
      statusValue === 'established' ||
      statusValue === 'unknown'
        ? statusValue
        : ''
    setState((previous) => ({
      ...previous,
      q: (next.q ?? '').trim(),
      status: nextStatus,
      createdFrom: next.created_from ?? '',
      createdTo: next.created_to ?? '',
      page: 1,
    }))
  }

  function handleSearch(q: string) {
    const trimmed = q.trim().slice(0, 100)
    setState((previous) => {
      if (previous.q === trimmed && previous.page === 1) return previous
      return { ...previous, q: trimmed, page: 1 }
    })
  }

  function handleSort(key: string) {
    if (!sortKeys.includes(key as UsersSortKey)) return
    const sortKey = key as UsersSortKey
    setState((previous) => {
      const dir: SortDirection =
        previous.sort === sortKey
          ? previous.dir === 'asc'
            ? 'desc'
            : 'asc'
          : 'asc'
      return { ...previous, sort: sortKey, dir, page: 1 }
    })
  }

  function handlePageChange(page: number) {
    setState((previous) => ({
      ...previous,
      page: Math.max(1, Math.trunc(page)),
    }))
  }

  function handlePerPageChange(perPage: number) {
    if (perPage !== 10 && perPage !== 20 && perPage !== 50) return
    setState((previous) => ({ ...previous, perPage, page: 1 }))
  }

  function openSupport(target: SupportTarget) {
    requestSeq.current += 1
    controllerRef.current?.abort()
    controllerRef.current = null
    setSelected(target)
    setReason('')
    setDialogError('')
    setBusy(false)
  }

  function closeSupportDialog() {
    requestSeq.current += 1
    controllerRef.current?.abort()
    controllerRef.current = null
    setSelected(null)
    setReason('')
    setDialogError('')
    setBusy(false)
  }

  async function submitSupport() {
    if (!selected || busy) return
    const trimmed = reason.trim()
    if (trimmed === '') {
      setDialogError('وارد کردن دلیل پشتیبانی الزامی است.')
      return
    }
    if (trimmed.length > 160) {
      setDialogError('دلیل پشتیبانی حداکثر ۱۶۰ نویسه است.')
      return
    }
    setBusy(true)
    setDialogError('')
    const seq = ++requestSeq.current
    controllerRef.current?.abort()
    const controller = new AbortController()
    controllerRef.current = controller
    const targetId = selected.account_id
    try {
      const result = sessionSchema.parse(
        await panelRequest(
          `accounts/${targetId}/support`,
          'POST',
          session.csrf,
          { reason: trimmed },
          undefined,
          controller.signal
        )
      )
      if (controller.signal.aborted || seq !== requestSeq.current) return
      if (result.account_id !== targetId || !result.support_id) {
        setDialogError(
          'پاسخ سرور با حساب انتخاب‌شده مطابقت نداشت؛ عملیات متوقف شد.'
        )
        setBusy(false)
        return
      }
      try {
        sessionStorage.setItem('zeenet_support_return', '/users')
      } catch {
        // Storage can be unavailable; the banner falls back to /users.
      }
      queryClient.clear()
      broadcastSession({ type: 'session-change' })
      window.location.replace('/')
    } catch (error) {
      if (controller.signal.aborted || seq !== requestSeq.current) return
      setDialogError(supportErrorMessage(error))
      setBusy(false)
    }
  }

  const response: SupportTargetsResponse | undefined = targets.data
  const loading = allowed && targets.isPending
  const errorMessage =
    allowed && targets.isError ? listErrorMessage(targets.error) : null
  const ready = allowed && Boolean(response) && !targets.isError

  const stats = response?.stats
  const facets = response?.filters.statuses ?? {
    all: 0,
    new: 0,
    established: 0,
    unknown: 0,
  }

  const statCards: PageStatCard[] = usersTableRegistry.stats.map((spec) => {
    let value = '—'
    if (stats) {
      if (spec.id === 'total') value = String(stats.total)
      else if (spec.id === 'new') value = String(stats.new)
      else if (spec.id === 'established') value = String(stats.established)
      else if (spec.id === 'unknown') value = String(stats.unknown)
      else if (spec.id === 'new_percent')
        value =
          stats.new_percent === null ? '—' : `${stats.new_percent}٪`
    }
    const filterStatus = spec.filterStatus
    const active =
      filterStatus !== undefined && state.status === filterStatus
    return {
      id: spec.id,
      label: spec.label,
      value,
      hint: spec.hint,
      active,
      onClick:
        !spec.informational && filterStatus !== undefined
          ? () => handleStatCardClick(filterStatus)
          : undefined,
    }
  })

  const activeChips: { id: string; title: string; label: string }[] = []
  if (state.q.trim() !== '')
    activeChips.push({
      id: 'q',
      title: 'جستجو',
      label: state.q.trim(),
    })
  if (state.status !== '')
    activeChips.push({
      id: 'status',
      title: 'وضعیت حساب',
      label: statusLabels[state.status],
    })
  if (state.createdFrom !== '' || state.createdTo !== '')
    activeChips.push({
      id: 'created_range',
      title: 'بازهٔ تاریخ ایجاد',
      label: safeDateRangeChip(state.createdFrom, state.createdTo),
    })

  const columns: DataTableColumn<SupportTarget>[] = usersTableRegistry.columns.map(
    (column) => {
      if (column.id === 'label')
        return {
          id: column.id,
          header: column.header,
          sortKey: column.sortKey,
          sortable: column.sortable,
          cell: (target: SupportTarget) => (
            <span className='font-medium whitespace-nowrap'>
              {target.label}
            </span>
          ),
        }
      if (column.id === 'masked_id')
        return {
          id: column.id,
          header: column.header,
          sortKey: column.sortKey,
          sortable: column.sortable,
          cell: (target: SupportTarget) => (
            <bdi dir='ltr' className='font-mono text-xs whitespace-nowrap'>
              {target.masked_id}
            </bdi>
          ),
        }
      if (column.id === 'created_at')
        return {
          id: column.id,
          header: column.header,
          sortKey: column.sortKey,
          sortable: column.sortable,
          cell: (target: SupportTarget) =>
            target.created_at ? (
              <time
                dateTime={target.created_at}
                dir='ltr'
                className='inline-block font-mono text-xs whitespace-nowrap'
              >
                {formatTehranDateTime(target.created_at, true)}
              </time>
            ) : (
              <span className='text-muted-foreground whitespace-nowrap'>
                نامشخص
              </span>
            ),
        }
      if (column.id === 'status')
        return {
          id: column.id,
          header: column.header,
          cell: (target: SupportTarget) => (
            <span className='inline-block rounded-full border px-2 py-0.5 text-xs whitespace-nowrap'>
              {statusLabels[target.status]}
            </span>
          ),
        }
      return {
        id: column.id,
        header: column.header,
        cell: (target: SupportTarget) => (
          <div className='flex items-center gap-2 whitespace-nowrap'>
            <Tooltip>
              <TooltipTrigger asChild>
                <Button
                  type='button'
                  size='icon'
                  variant='outline'
                  aria-label='ورود به پنل این کاربر'
                  data-action='support'
                  onClick={(event) => {
                    supportTriggerRef.current = event.currentTarget
                    openSupport(target)
                  }}
                >
                  <UserRoundCog aria-hidden='true' className='size-4' />
                </Button>
              </TooltipTrigger>
              <TooltipContent>ورود به پنل این کاربر</TooltipContent>
            </Tooltip>
            <Tooltip>
              <TooltipTrigger asChild>
                <Button
                  type='button'
                  size='icon'
                  variant='outline'
                  aria-label='مشاهده جزئیات کاربر'
                  data-action='details'
                  onClick={(event) => {
                    detailsTriggerRef.current = event.currentTarget
                    setDetails(target)
                  }}
                >
                  <Eye aria-hidden='true' className='size-4' />
                </Button>
              </TooltipTrigger>
              <TooltipContent>مشاهده جزئیات کاربر</TooltipContent>
            </Tooltip>
          </div>
        ),
      }
    }
  )

  const tableState: DataTableState = !allowed
    ? 'forbidden'
    : loading
      ? 'loading'
      : targets.isError
        ? 'error'
        : response && response.targets.length > 0
          ? 'ready'
          : 'empty'

  return (
    <>
      <Header>
        <div className='ms-auto'>
          <ThemeSwitch />
        </div>
      </Header>
      <Main>
        <div className='mb-5 flex flex-wrap items-start justify-between gap-3'>
          <div className='grid min-w-0 gap-1'>
            <h1 className='text-2xl font-bold tracking-tight'>
              فهرست کاربران
            </h1>
            <p className='text-muted-foreground text-sm'>
              حساب‌های فعالی که مجوز بازبینی و پشتیبانی دارند.
            </p>
          </div>
          {allowed && (
            <Button
              type='button'
              variant='outline'
              disabled={targets.isFetching}
              onClick={() => void targets.refetch()}
            >
              <RefreshCw
                aria-hidden='true'
                className={targets.isFetching ? 'motion-safe:animate-spin' : ''}
              />
              به‌روزرسانی
            </Button>
          )}
        </div>

        {!isAdmin ? (
          <Card role='alert' className='max-w-xl'>
            <CardHeader>
              <CardTitle className='flex items-center gap-2'>
                <ShieldAlert aria-hidden='true' className='size-5' />
                دسترسی مجاز نیست
              </CardTitle>
              <CardDescription>
                فهرست کاربران و ورود به پنل آنان فقط برای مدیر دارای مجوز
                پشتیبانی قابل استفاده است.
              </CardDescription>
            </CardHeader>
          </Card>
        ) : inSupport ? (
          <Card role='status' className='max-w-xl'>
            <CardHeader>
              <CardTitle className='flex items-center gap-2'>
                <UsersRound aria-hidden='true' className='size-5' />
                حالت پشتیبانی فعال است
              </CardTitle>
              <CardDescription>
                برای مشاهدهٔ فهرست کاربران و ورود به حساب دیگر، ابتدا از نوار
                بالای صفحه «پایان پشتیبانی» را بزنید تا به همین فهرست بازگردید.
              </CardDescription>
            </CardHeader>
          </Card>
        ) : (
          <div className='grid min-w-0 gap-4'>
            <PageStatsStrip
              cards={statCards}
              loading={loading}
              error={errorMessage}
              onRetry={() => void targets.refetch()}
            />

            <StatusCounterFilter
              value={state.status}
              facets={facets}
              disabled={loading || Boolean(errorMessage)}
              onChange={(nextStatus) =>
                handleStatCardClick(
                  nextStatus === 'new' ||
                    nextStatus === 'established' ||
                    nextStatus === 'unknown'
                    ? nextStatus
                    : ''
                )
              }
            />

            <div
              data-testid='active-filter-chips'
              className='flex min-w-0 flex-wrap items-center gap-2'
            >
              {activeChips.length === 0 ? (
                <span className='text-muted-foreground text-xs'>
                  فیلتر فعالی وجود ندارد.
                </span>
              ) : (
                activeChips.map((chip) => (
                  <span
                    key={chip.id}
                    data-filter-chip={chip.id}
                    className='bg-muted inline-flex min-h-9 max-w-full items-center gap-1 rounded-full border ps-3 pe-1 text-xs'
                  >
                    <span className='truncate'>
                      <span className='text-muted-foreground'>
                        {chip.title}:
                      </span>{' '}
                      {chip.label}
                    </span>
                    <button
                      type='button'
                      aria-label={`حذف فیلتر ${chip.title}`}
                      onClick={() => handleRemoveFilter(chip.id)}
                      className='focus-visible:ring-ring inline-flex size-8 shrink-0 items-center justify-center rounded-full hover:bg-background focus-visible:ring-2 focus-visible:outline-none'
                    >
                      <X aria-hidden='true' className='size-3.5' />
                    </button>
                  </span>
                ))
              )}
            </div>

            <UniversalAdvancedFilter
              key={filterVersion}
              registry={usersTableRegistry}
              values={{
                q: state.q,
                status: state.status,
                created_from: state.createdFrom,
                created_to: state.createdTo,
              }}
              onApply={handleApply}
              onSearch={handleSearch}
              onReset={handleResetFilters}
              loading={loading || targets.isFetching}
            />

            <DataTable
              testId='users-data-table'
              columns={columns}
              rows={response?.targets ?? []}
              rowKey={(target) => target.account_id}
              caption='فهرست کاربران دارای مجوز پشتیبانی'
              state={tableState}
              loadingLabel='در حال دریافت فهرست کاربران…'
              stale={ready && targets.isFetching}
              errorTitle='دریافت فهرست کاربران ممکن نشد'
              errorMessage={
                errorMessage ?? 'دریافت فهرست کاربران ممکن نشد.'
              }
              onRetry={() => void targets.refetch()}
              retryLabel='تلاش دوباره'
              emptyTitle='کاربری برای نمایش وجود ندارد'
              emptyMessage={
                state.q || state.status || state.createdFrom || state.createdTo
                  ? 'با فیلترهای فعلی کاربری یافت نشد؛ فیلترها را تغییر دهید یا پاک کنید.'
                  : 'در حال حاضر هیچ حساب فعالی با مجوز کامل پشتیبانی برای شما ثبت نشده است.'
              }
              sort={{ key: state.sort, dir: state.dir }}
              onSortChange={handleSort}
              minTableWidthClass='min-w-[760px]'
              footer={
                response ? (
                  <TablePagination
                    page={response.pagination.page}
                    totalPages={response.pagination.total_pages}
                    total={response.pagination.total}
                    perPage={response.pagination.per_page}
                    onPageChange={handlePageChange}
                    onPerPageChange={handlePerPageChange}
                    disabled={targets.isFetching}
                  />
                ) : null
              }
            />
          </div>
        )}

        <DetailModal
          open={Boolean(details)}
          onOpenChange={(open) => {
            if (!open) setDetails(null)
          }}
          title='جزئیات کاربر'
          description='این اطلاعات فقط از فهرست مجاز سرور خوانده شده و شامل دادهٔ خصوصی یا زمینهٔ ورود به حساب نیست.'
          returnFocusRef={detailsTriggerRef}
        >
          {details && (
            <dl className='grid gap-3 text-sm'>
              <div className='grid gap-1'>
                <dt className='text-muted-foreground'>کاربر</dt>
                <dd className='font-medium'>{details.label}</dd>
              </div>
              <div className='grid gap-1'>
                <dt className='text-muted-foreground'>شناسهٔ ماسک‌شده</dt>
                <dd>
                  <bdi dir='ltr' className='font-mono'>
                    {details.masked_id}
                  </bdi>
                </dd>
              </div>
              <div className='grid gap-1'>
                <dt className='text-muted-foreground'>وضعیت</dt>
                <dd>{statusLabels[details.status]}</dd>
              </div>
              <div className='grid gap-1'>
                <dt className='text-muted-foreground'>تاریخ ایجاد</dt>
                <dd>
                  {details.created_at ? (
                    <time dateTime={details.created_at} dir='ltr' className='font-mono'>
                      {formatTehranDateTime(details.created_at, true)}
                    </time>
                  ) : (
                    'نامشخص'
                  )}
                </dd>
              </div>
            </dl>
          )}
        </DetailModal>

        <ConfirmDialog
          open={Boolean(selected)}
          onOpenChange={(open) => {
            if (!open) closeSupportDialog()
          }}
          title='ورود به پنل این کاربر'
          desc={
            selected ? (
              <span className='grid gap-1'>
                <span>
                  ورود به حالت پشتیبانی برای{' '}
                  <strong>{selected.label}</strong>
                </span>
                <span>
                  شناسهٔ ماسک‌شده:{' '}
                  <bdi dir='ltr' className='font-mono'>
                    {selected.masked_id}
                  </bdi>
                </span>
                <span>
                  نشست مدیر حفظ می‌شود، اما تا پایان پشتیبانی دسترسی مدیریتی
                  محدود است.
                </span>
              </span>
            ) : (
              ''
            )
          }
          confirmText={
            busy ? 'در حال ورود به پشتیبانی…' : 'تأیید و ورود به پشتیبانی'
          }
          cancelBtnText='انصراف'
          disabled={busy}
          isLoading={busy}
          handleConfirm={() => void submitSupport()}
          returnFocusRef={supportTriggerRef}
          className='sm:max-w-lg'
        >
          <div className='grid gap-2'>
            <label htmlFor='support-reason' className='text-sm font-medium'>
              دلیل پشتیبانی
            </label>
            <textarea
              id='support-reason'
              name='reason'
              required
              maxLength={160}
              rows={3}
              disabled={busy}
              value={reason}
              onChange={(event) => {
                setReason(event.target.value)
                if (dialogError) setDialogError('')
              }}
              placeholder='مثلاً: بررسی درخواست پشتیبانی مشتری با شمارهٔ تیکت…'
              className='bg-background focus-visible:border-ring focus-visible:ring-ring/50 aria-invalid:ring-destructive/20 min-h-20 w-full rounded-md border px-3 py-2 text-sm outline-none focus-visible:ring-[3px] disabled:opacity-50'
            />
            <div className='text-muted-foreground flex items-center justify-between text-xs'>
              <span>دلیل برای ممیزی ذخیره می‌شود و باید غیرخالی باشد.</span>
              <span>{reason.length} از ۱۶۰</span>
            </div>
            {selected && (
              <p className='text-muted-foreground text-xs'>
                پر کردن شناسهٔ دستی لازم نیست؛ هدف از همین ردیف انتخاب شده است.
              </p>
            )}
            {dialogError && (
              <p role='alert' className='text-destructive text-sm'>
                {dialogError}
              </p>
            )}
          </div>
        </ConfirmDialog>
      </Main>
    </>
  )
}
