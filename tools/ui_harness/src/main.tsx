import { StrictMode, useMemo, useRef, useState } from 'react'
import ReactDOM from 'react-dom/client'
import './harness.css'
import { Button } from '@/components/ui/button'
import { MoneyInput, MoneyDisplay, NumberInput, IdentifierInput } from '@/components/panel/money-inputs'
import {
  JalaliDatePicker,
  JalaliDateTimePicker,
  JalaliDateRangePicker,
  type DateRangeValue,
} from '@/components/panel/jalali-pickers'
import {
  DataTable,
  TablePagination,
  type DataTableColumn,
  type DataTableState,
} from '@/components/panel/data-table'
import {
  PageStatsStrip,
  type PageStatCard,
} from '@/components/panel/page-stats-strip'
import { StatusCounterFilter, type StatusCounterValue } from '@/components/panel/status-counter-filter'
import {
  UniversalAdvancedFilter,
  type FilterValues,
} from '@/components/panel/universal-advanced-filter'
import { DetailModal } from '@/components/panel/detail-modal'
import { RecipientTable, type RecipientRow } from '@/components/panel/recipient-table'
import type { TableRegistry } from '@/shared/table-registry'
import { usersTableRegistry } from '@/shared/table-registry'
import { P3Scenario } from './p3-scenarios'

function useInvalidCount() {
  const [invalid, setInvalid] = useState<Record<string, string>>({})
  return {
    invalid,
    setValidity(key: string, valid: boolean, error: string | null) {
      setInvalid((prev) => {
        if (valid) {
          if (!(key in prev)) return prev
          const next = { ...prev }
          delete next[key]
          return next
        }
        return { ...prev, [key]: error ?? 'نامعتبر' }
      })
    },
    clear() {
      setInvalid({})
    },
  }
}

function MoneyHarness() {
  const [money, setMoney] = useState('')
  const [moneyValid, setMoneyValid] = useState(true)
  const [submitted, setSubmitted] = useState<string | null>(null)
  const [showErrors, setShowErrors] = useState(false)
  const [number, setNumber] = useState('')
  const [identifier, setIdentifier] = useState('')
  const [otp, setOtp] = useState('')
  const [displayValue, setDisplayValue] = useState('123456789012345678901234')
  const [resetToken, setResetToken] = useState(0)
  const numberState = useInvalidCount()
  const identifierState = useInvalidCount()
  const otpState = useInvalidCount()

  return (
    <main dir='rtl' lang='fa' className='mx-auto grid w-full min-w-0 max-w-3xl grid-cols-1 gap-6 p-4'>
      <h1 className='text-xl font-bold'>آزمون ورودی‌های عددی و مبلغ</h1>
      <form
        noValidate
        data-testid='money-form'
        className='grid gap-3'
        onSubmit={(event) => {
          event.preventDefault()
          setShowErrors(true)
          if (!moneyValid || money === '') {
            setSubmitted('blocked')
            return
          }
          setSubmitted('submitted:' + money)
        }}
      >
        <label htmlFor='amount'>مبلغ (ریال)</label>
        <MoneyInput
          id='amount'
          name='amount'
          required
          showErrors={showErrors}
          resetToken={resetToken}
          value={money}
          onValueChange={(next) => setMoney(next)}
          onValidityChange={(valid, error) =>
            setMoneyValid(valid && error === null)
          }
        />
        <output data-testid='money-value'>{money}</output>
        <output data-testid='money-valid'>{moneyValid ? 'true' : 'false'}</output>
        <Button type='submit' data-testid='money-submit'>
          ثبت مبلغ
        </Button>
        <output data-testid='money-submitted'>{submitted ?? ''}</output>
        <Button
          type='button'
          variant='outline'
          onClick={() => {
            setResetToken((v) => v + 1)
            setMoney('')
            setMoneyValid(true)
            setSubmitted(null)
            setShowErrors(false)
          }}
        >
          پاک‌سازی مبلغ
        </Button>
      </form>

      <section className='grid min-w-0 gap-2'>
        <h2 className='font-semibold'>نمایش مبلغ</h2>
        <div
          dir='ltr'
          role='region'
          aria-label='نمایش مبلغ کامل'
          tabIndex={0}
          data-testid='money-display-scroll'
          className='min-w-0 max-w-full overflow-x-auto'
        >
          <MoneyDisplay value={displayValue} />
        </div>
        <input
          aria-label='مقدار نمایش'
          value={displayValue}
          onChange={(event) => setDisplayValue(event.target.value)}
        />
      </section>

      <section className='grid gap-2'>
        <label htmlFor='number'>عدد با حفظ صفر ابتدایی</label>
        <NumberInput
          id='number'
          name='number'
          required
          showErrors={false}
          resetToken={resetToken}
          value={number}
          onValueChange={(next) => {
            setNumber(next)
            setSubmitted(null)
          }}
          onValidityChange={(valid, error) =>
            numberState.setValidity('number', valid, error)
          }
        />
        <output data-testid='number-value'>{number}</output>
        <output data-testid='number-error'>
          {numberState.invalid.number ?? ''}
        </output>
      </section>

      <section className='grid gap-2'>
        <label htmlFor='identifier'>شناسه عددی</label>
        <IdentifierInput
          id='identifier'
          name='identifier'
          mode='digits'
          resetToken={resetToken}
          value={identifier}
          onValueChange={setIdentifier}
          onValidityChange={(valid, error) =>
            identifierState.setValidity('identifier', valid, error)
          }
        />
        <output data-testid='identifier-value'>{identifier}</output>
        <output data-testid='identifier-error'>
          {identifierState.invalid.identifier ?? ''}
        </output>
      </section>

      <section className='grid gap-2'>
        <label htmlFor='otp'>کد یک‌بارمصرف</label>
        <IdentifierInput
          id='otp'
          name='otp'
          mode='otp'
          resetToken={resetToken}
          value={otp}
          onValueChange={setOtp}
          onValidityChange={(valid, error) =>
            otpState.setValidity('otp', valid, error)
          }
        />
        <output data-testid='otp-value'>{otp}</output>
        <output data-testid='otp-error'>{otpState.invalid.otp ?? ''}</output>
      </section>
      <Button
        type='button'
        data-testid='reset-inputs'
        onClick={() => {
          setResetToken((v) => v + 1)
          setNumber('')
          setIdentifier('')
          setOtp('')
          numberState.clear()
          identifierState.clear()
          otpState.clear()
        }}
      >
        بازنشانی ورودی‌ها
      </Button>
    </main>
  )
}

function JalaliHarness() {
  const [date, setDate] = useState<string | null>(null)
  const [dateTime, setDateTime] = useState<string | null>(null)
  const [range, setRange] = useState<DateRangeValue>({ from: null, to: null })
  const [dateValid, setDateValid] = useState(true)
  const [dateError, setDateError] = useState('')
  const [dateTimeValid, setDateTimeValid] = useState(true)
  const [dateTimeError, setDateTimeError] = useState('')
  const [rangeValid, setRangeValid] = useState(true)
  const [rangeError, setRangeError] = useState('')
  const [resetToken, setResetToken] = useState(0)

  return (
    <main dir='rtl' lang='fa' className='mx-auto grid max-w-3xl gap-6 p-4'>
      <h1 className='text-xl font-bold'>آزمون تاریخ شمسی</h1>
      <JalaliDatePicker
        id='jalali-date'
        name='jalali-date'
        label='تاریخ شمسی'
        resetToken={resetToken}
        value={date}
        onChange={(next) => {
          setDate(next)
        }}
        onValidityChange={(valid, error) => {
          setDateValid(valid)
          setDateError(error ?? '')
        }}
      />
      <output data-testid='date-utc'>{date ?? ''}</output>
      <output data-testid='date-valid'>{dateValid ? 'true' : 'false'}</output>
      <output data-testid='date-error'>{dateError}</output>

      <JalaliDateTimePicker
        id='jalali-datetime'
        name='jalali-datetime'
        label='تاریخ و ساعت شمسی'
        resetToken={resetToken}
        value={dateTime}
        onChange={setDateTime}
        onValidityChange={(valid, error) => {
          setDateTimeValid(valid)
          setDateTimeError(error ?? '')
        }}
      />
      <output data-testid='datetime-utc'>{dateTime ?? ''}</output>
      <output data-testid='datetime-valid'>
        {dateTimeValid ? 'true' : 'false'}
      </output>
      <output data-testid='datetime-error'>{dateTimeError}</output>
      <output data-testid='datetime-tehran'>
        {dateTime ? dateTime : ''}
      </output>

      <JalaliDateRangePicker
        id='jalali-range'
        resetToken={resetToken}
        value={range}
        onChange={(next) => setRange(next)}
        onValidityChange={(valid, error) => {
          setRangeValid(valid)
          setRangeError(error ?? '')
        }}
      />
      <output data-testid='range-from'>{range.from ?? ''}</output>
      <output data-testid='range-to'>{range.to ?? ''}</output>
      <output data-testid='range-valid'>{rangeValid ? 'true' : 'false'}</output>
      <output data-testid='range-error'>{rangeError}</output>
      <Button
        type='button'
        data-testid='reset-dates'
        onClick={() => {
          setResetToken((v) => v + 1)
          setDate(null)
          setDateTime(null)
          setRange({ from: null, to: null })
          setDateValid(true)
          setDateTimeValid(true)
          setRangeValid(true)
          setDateError('')
          setDateTimeError('')
          setRangeError('')
        }}
      >
        بازنشانی تاریخ‌ها
      </Button>
    </main>
  )
}

const harnessRegistry: TableRegistry = {
  tableId: 'harness',
  title: 'آزمون فیلتر',
  columns: [],
  filters: [
    {
      id: 'q',
      type: 'search',
      label: 'جستجوی عمومی',
      placeholder: 'جستجو…',
      keys: ['q'],
      maxLength: 100,
    },
    {
      id: 'status',
      type: 'select',
      label: 'وضعیت',
      keys: ['status'],
      options: [
        { value: 'new', label: 'جدید' },
        { value: 'established', label: 'قدیمی‌تر' },
      ],
    },
    {
      id: 'created_range',
      type: 'dateRange',
      label: 'بازهٔ تاریخ',
      keys: ['created_from', 'created_to'],
      minKey: 'created_from',
      maxKey: 'created_to',
    },
    {
      id: 'amount_range',
      type: 'moneyRange',
      label: 'بازهٔ مبلغ',
      keys: ['amount_min', 'amount_max'],
      minKey: 'amount_min',
      maxKey: 'amount_max',
    },
    {
      id: 'count_range',
      type: 'numberRange',
      label: 'بازهٔ تعداد',
      keys: ['count_min', 'count_max'],
      minKey: 'count_min',
      maxKey: 'count_max',
    },
  ],
  stats: [],
  allowedPersistenceKeys: [
    'q',
    'status',
    'created_from',
    'created_to',
    'amount_min',
    'amount_max',
    'count_min',
    'count_max',
  ],
}

type HarnessRow = {
  id: string
  label: string
  amount: string
  createdAt: string
  status: string
  note: string
}

const harnessRows: HarnessRow[] = [
  {
    id: 'r1',
    label: 'ردیف اول',
    amount: '123456789012345678901234',
    createdAt: '2026-12-23T09:30:00Z',
    status: 'جدید',
    note: 'یادداشت طولانی برای آزمون تک‌خطی بودن سلول‌ها در عرض کم',
  },
  {
    id: 'r2',
    label: 'ردیف دوم',
    amount: '5000',
    createdAt: '2026-11-01T10:00:00Z',
    status: 'قدیمی‌تر',
    note: 'توضیح دوم',
  },
]

function TableHarness() {
  const [tableState, setTableState] = useState<DataTableState>('ready')
  const [rows, setRows] = useState<HarnessRow[]>(harnessRows)
  const [stale, setStale] = useState(false)
  const [sort, setSort] = useState<{ key: string; dir: 'asc' | 'desc' }>({
    key: 'created_at',
    dir: 'desc',
  })
  const [sortCalls, setSortCalls] = useState(0)
  const [page, setPage] = useState(1)
  const [perPage, setPerPage] = useState(10)
  const [statsError, setStatsError] = useState<string | null>(null)
  const [statsLoading, setStatsLoading] = useState(false)
  const [retryCalls, setRetryCalls] = useState(0)
  const [statClicks, setStatClicks] = useState('')
  const [counter, setCounter] = useState<StatusCounterValue>('')
  const [counterDisabled, setCounterDisabled] = useState(false)
  const [loadingLabelMs, setLoadingLabelMs] = useState(0)
  void loadingLabelMs

  const statCards: PageStatCard[] = [
    {
      id: 'total',
      label: 'کل کاربران مجاز',
      value: '12',
      hint: 'همهٔ حساب‌ها',
      active: counter === '',
      onClick: () => {
        setStatClicks('total')
        setCounter('')
      },
    },
    {
      id: 'new',
      label: 'کاربران جدید',
      value: '5',
      hint: '۳۰ روز اخیر',
      active: counter === 'new',
      onClick: () => {
        setStatClicks('new')
        setCounter('new')
      },
    },
    {
      id: 'established',
      label: 'کاربران قدیمی‌تر',
      value: '4',
      hint: 'قدیمی‌تر از ۳۰ روز',
      active: counter === 'established',
      onClick: () => {
        setStatClicks('established')
        setCounter('established')
      },
    },
    {
      id: 'unknown',
      label: 'تاریخ نامشخص',
      value: '3',
      hint: 'بدون تاریخ',
      active: counter === 'unknown',
      onClick: () => {
        setStatClicks('unknown')
        setCounter('unknown')
      },
    },
    {
      id: 'new_percent',
      label: 'سهم کاربران جدید',
      value: '42٪',
      hint: 'درصد از کل',
    },
  ]

  const columns: DataTableColumn<HarnessRow>[] = useMemo(
    () => [
      {
        id: 'label',
        header: 'کاربر',
        sortable: true,
        sortKey: 'label',
        cell: (row) => <span className='font-medium'>{row.label}</span>,
      },
      {
        id: 'masked_id',
        header: 'شناسه',
        sortable: true,
        sortKey: 'masked_id',
        cell: (row) => (
          <bdi dir='ltr' className='font-mono text-xs'>
            ••••-{row.id}
          </bdi>
        ),
      },
      {
        id: 'amount',
        header: 'مبلغ',
        cell: (row) => (
          <MoneyDisplay value={row.amount} className='text-xs' />
        ),
      },
      {
        id: 'created_at',
        header: 'تاریخ ایجاد',
        sortable: true,
        sortKey: 'created_at',
        cell: (row) => (
          <time dateTime={row.createdAt} className='font-mono text-xs'>
            {row.createdAt}
          </time>
        ),
      },
      {
        id: 'status',
        header: 'وضعیت',
        cell: (row) => <span>{row.status}</span>,
      },
      {
        id: 'note',
        header: 'توضیح',
        cell: (row) => <span>{row.note}</span>,
      },
      {
        id: 'actions',
        header: 'عملیات',
        cell: (row) => (
          <div className='flex items-center gap-2'>
            <Button
              type='button'
              size='icon'
              variant='outline'
              aria-label={`عملیات ${row.label}`}
              data-action='support'
            >
              ⚙
            </Button>
            <Button
              type='button'
              size='icon'
              variant='outline'
              aria-label={`مشاهده جزئیات ${row.label}`}
              data-action='details'
            >
              👁
            </Button>
          </div>
        ),
      },
    ],
    []
  )

  return (
    <main dir='rtl' lang='fa' className='mx-auto grid max-w-6xl min-w-0 gap-4 p-2 sm:p-4'>
      <h1 className='text-xl font-bold'>آزمون جدول و آمار</h1>
      <div className='flex flex-wrap gap-2'>
        {(
          ['ready', 'loading', 'error', 'empty', 'forbidden'] as const
        ).map((state) => (
          <Button
            key={state}
            type='button'
            size='sm'
            variant={tableState === state ? 'default' : 'outline'}
            data-set-state={state}
            onClick={() => setTableState(state)}
          >
            {state}
          </Button>
        ))}
        <Button
          type='button'
          size='sm'
          variant='outline'
          data-testid='toggle-stale'
          onClick={() => setStale((v) => !v)}
        >
          تازه‌سازی
        </Button>
        <Button
          type='button'
          size='sm'
          variant='outline'
          data-testid='toggle-stats-error'
          onClick={() =>
            setStatsError((v) => (v ? null : 'دریافت آمار ممکن نشد'))
          }
        >
          خطای آمار
        </Button>
        <Button
          type='button'
          size='sm'
          variant='outline'
          data-testid='toggle-stats-loading'
          onClick={() => setStatsLoading((v) => !v)}
        >
          بارگذاری آمار
        </Button>
        <Button
          type='button'
          size='sm'
          variant='outline'
          data-testid='toggle-counter-disabled'
          onClick={() => setCounterDisabled((v) => !v)}
        >
          غیرفعال‌سازی شمارنده
        </Button>
        <Button
          type='button'
          size='sm'
          variant='outline'
          data-testid='empty-rows'
          onClick={() => setRows([])}
        >
          بدون ردیف
        </Button>
        <Button
          type='button'
          size='sm'
          variant='outline'
          data-testid='restore-rows'
          onClick={() => setRows(harnessRows)}
        >
          بازگردانی ردیف‌ها
        </Button>
      </div>
      <output data-testid='stat-clicks'>{statClicks}</output>
      <output data-testid='sort-state'>
        {sort.key}:{sort.dir}:{sortCalls}
      </output>
      <output data-testid='stats-retry'>{retryCalls}</output>
      <PageStatsStrip
        cards={statCards}
        loading={statsLoading}
        error={statsError}
        stale={stale}
        onRetry={() => setRetryCalls((v) => v + 1)}
      />
      <StatusCounterFilter
        value={counter}
        facets={{ all: 12, new: 5, established: 4, unknown: 3 }}
        disabled={counterDisabled}
        onChange={(next) => setCounter(next)}
      />
      <output data-testid='counter-value'>{counter}</output>
      <DataTable
        testId='harness-data-table'
        columns={columns}
        rows={rows}
        rowKey={(row) => row.id}
        caption='جدول آزمایشی'
        state={tableState}
        stale={stale}
        loadingLabel='در حال دریافت جدول…'
        errorTitle='خطای جدول'
        errorMessage='دریافت جدول ممکن نشد.'
        onRetry={() => setRetryCalls((v) => v + 1)}
        emptyTitle='جدول خالی است'
        emptyMessage='ردیفی وجود ندارد.'
        sort={sort}
        onSortChange={(key) => {
          setSort((prev) => ({
            key,
            dir: prev.key === key && prev.dir === 'asc' ? 'desc' : 'asc',
          }))
          setSortCalls((v) => v + 1)
        }}
        minTableWidthClass='min-w-[980px]'
        footer={
          <TablePagination
            page={page}
            totalPages={3}
            total={27}
            perPage={perPage}
            onPageChange={setPage}
            onPerPageChange={(next) => {
              setPerPage(next)
              setPage(1)
            }}
          />
        }
      />
    </main>
  )
}

function AdvancedHarness() {
  const [values, setValues] = useState<FilterValues>({
    q: '',
    status: '',
    created_from: '',
    created_to: '',
    amount_min: '',
    amount_max: '',
    count_min: '',
    count_max: '',
  })
  const [applied, setApplied] = useState(values)
  const [searchCalls, setSearchCalls] = useState<string[]>([])
  const [applyCount, setApplyCount] = useState(0)
  const [resetCount, setResetCount] = useState(0)
  const [filterVersion, setFilterVersion] = useState(0)

  function applyExternal(patch: Partial<FilterValues>) {
    setValues((prev) => ({ ...prev, ...patch }))
    setApplied((prev) => ({ ...prev, ...patch }))
    setFilterVersion((v) => v + 1)
  }

  return (
    <main dir='rtl' lang='fa' className='mx-auto grid max-w-6xl min-w-0 gap-4 p-2 sm:p-4'>
      <h1 className='text-xl font-bold'>آزمون فیلتر پیشرفته</h1>
      <div className='flex flex-wrap gap-2'>
        <Button
          type='button'
          size='sm'
          variant='outline'
          data-testid='external-status-new'
          onClick={() => applyExternal({ status: 'new' })}
        >
          وضعیت جدید
        </Button>
        <Button
          type='button'
          size='sm'
          variant='outline'
          data-testid='external-clear'
          onClick={() =>
            applyExternal({
              q: '',
              status: '',
              created_from: '',
              created_to: '',
              amount_min: '',
              amount_max: '',
              count_min: '',
              count_max: '',
            })
          }
        >
          پاک‌سازی بیرونی
        </Button>
      </div>
      <div className='grid min-w-0 gap-1 text-xs break-all'>
        <output data-testid='filter-applied'>{JSON.stringify(applied)}</output>
        <output data-testid='filter-values'>{JSON.stringify(values)}</output>
        <output data-testid='filter-search-calls'>
          {JSON.stringify(searchCalls)}
        </output>
        <output data-testid='filter-apply-count'>{applyCount}</output>
        <output data-testid='filter-reset-count'>{resetCount}</output>
      </div>
      <UniversalAdvancedFilter
        key={filterVersion}
        registry={harnessRegistry}
        values={values}
        onApply={(next) => {
          setApplied(next)
          setValues(next)
          setApplyCount((v) => v + 1)
        }}
        onSearch={(q) => {
          setSearchCalls((prev) => [...prev, q])
          setValues((prev) => ({ ...prev, q }))
          setApplied((prev) => ({ ...prev, q }))
        }}
        onReset={() => {
          const cleared: FilterValues = {
            q: '',
            status: '',
            created_from: '',
            created_to: '',
            amount_min: '',
            amount_max: '',
            count_min: '',
            count_max: '',
          }
          setValues(cleared)
          setApplied(cleared)
          setResetCount((v) => v + 1)
        }}
        loading={false}
      />
    </main>
  )
}

function DetailHarness() {
  const [open, setOpen] = useState(false)
  const [mode, setMode] = useState<
    'ready' | 'loading' | 'offline' | 'error' | 'empty'
  >('ready')
  const [retryCalls, setRetryCalls] = useState(0)
  const triggerRef = useRef<HTMLButtonElement>(null)
  const secondRef = useRef<HTMLButtonElement>(null)

  return (
    <main dir='rtl' lang='fa' className='mx-auto grid max-w-3xl gap-4 p-4'>
      <h1 className='text-xl font-bold'>آزمون پنجرهٔ جزئیات</h1>
      <div className='flex flex-wrap gap-2'>
        <Button
          ref={triggerRef}
          type='button'
          aria-label='باز کردن جزئیات'
          onClick={() => setOpen(true)}
        >
          چشم
        </Button>
        <Button
          ref={secondRef}
          type='button'
          aria-label='دکمهٔ دوم'
          onClick={() => setOpen(true)}
        >
          دکمه دوم
        </Button>
      </div>
      <div className='flex flex-wrap gap-2'>
        {(['ready', 'loading', 'offline', 'error', 'empty'] as const).map(
          (value) => (
            <Button
              key={value}
              type='button'
              size='sm'
              variant={mode === value ? 'default' : 'outline'}
              data-detail-mode={value}
              onClick={() => setMode(value)}
            >
              {value}
            </Button>
          )
        )}
      </div>
      <output data-testid='detail-retry-calls'>{retryCalls}</output>
      <DetailModal
        open={open}
        onOpenChange={setOpen}
        title='جزئیات کاربر'
        description='توضیح آزمایشی جزئیات'
        returnFocusRef={
          mode === 'ready' && retryCalls > 0 ? secondRef : triggerRef
        }
        loading={mode === 'loading'}
        offline={mode === 'offline'}
        error={mode === 'error' ? 'دریافت جزئیات ممکن نشد.' : null}
        empty={mode === 'empty'}
        onRetry={() => setRetryCalls((v) => v + 1)}
      >
        <p data-testid='detail-content'>محتوای جزئیات آزمایشی</p>
      </DetailModal>
    </main>
  )
}

const recipientRows: RecipientRow[] = [
  {
    id: '1',
    recipient: '09120000001',
    status: 'delivered',
    lastReport: '2026-12-23T09:30:00Z',
  },
  {
    id: '2',
    recipient: '09120000002',
    status: 'failed',
    lastReport: null,
  },
  {
    id: '3',
    recipient: '09120000003',
    status: 'awaiting',
    lastReport: '2026-12-22T20:00:00Z',
  },
]

function RecipientHarness() {
  const [copied, setCopied] = useState('')
  return (
    <main dir='rtl' lang='fa' className='mx-auto grid max-w-3xl min-w-0 gap-4 p-2 sm:p-4'>
      <h1 className='text-xl font-bold'>آزمون جدول گیرندگان</h1>
      <output data-testid='recipient-copied'>{copied}</output>
      <RecipientTable
        rows={recipientRows}
        onCopy={(value) => setCopied(value)}
      />
    </main>
  )
}

function App() {
  const params = new URLSearchParams(window.location.search)
  const scenario = params.get('scenario') ?? 'money'
  const variant = params.get('variant') ?? 'default'
  if (scenario === 'money') return <MoneyHarness />
  if (scenario === 'jalali') return <JalaliHarness />
  if (scenario === 'table') return <TableHarness />
  if (scenario === 'advanced') return <AdvancedHarness />
  if (scenario === 'detail') return <DetailHarness />
  if (scenario === 'recipient') return <RecipientHarness />
  if (scenario.startsWith('p3-'))
    return <P3Scenario scenario={scenario} variant={variant} />
  return <main>سناریوی ناشناخته</main>
}

ReactDOM.createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>
)
