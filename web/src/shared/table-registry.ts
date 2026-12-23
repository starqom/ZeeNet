export type TableColumnKind =
  | 'text'
  | 'identifier'
  | 'datetime'
  | 'status'
  | 'actions'
  | 'recipient'
  | 'report'

export type TableColumnSpec = {
  id: string
  header: string
  kind: TableColumnKind
  sortKey?: 'created_at' | 'label' | 'masked_id' | 'account_id'
  sortable?: boolean
  /** True only for the last logical column that carries the eye/details button. */
  holdsDetails?: boolean
  /** The three-column recipient exception has no details column. */
  detailsException?: boolean
}

export type TableFilterFieldType =
  | 'search'
  | 'select'
  | 'dateRange'
  | 'moneyRange'
  | 'numberRange'

export type TableFilterOption = { value: string; label: string }

export type TableFilterFieldSpec = {
  id: string
  type: TableFilterFieldType
  label: string
  placeholder?: string
  options?: readonly TableFilterOption[]
  /** Query keys owned by this field (used by persistence/reset). */
  keys: readonly string[]
  minKey?: string
  maxKey?: string
  searchableColumns?: readonly string[]
  maxLength?: number
}

export type TableStatCardSpec = {
  id: string
  label: string
  hint: string
  /** Authorized filter patch applied by clicking this card; omit for informational cards. */
  filterStatus?: '' | 'new' | 'established' | 'unknown'
  informational?: boolean
}

export type TableRegistry = {
  tableId: string
  title: string
  columns: readonly TableColumnSpec[]
  filters: readonly TableFilterFieldSpec[]
  stats: readonly TableStatCardSpec[]
  allowedPersistenceKeys: readonly string[]
}

/** Recipient table exception (UI-F04): exactly three columns, never a details column. */
export const recipientTableRegistry = {
  tableId: 'campaign-recipients',
  title: 'گیرندگان کمپین',
  columns: [
    { id: 'recipient', header: 'گیرنده', kind: 'recipient' },
    { id: 'status', header: 'وضعیت تحویل', kind: 'status' },
    { id: 'last_report', header: 'آخرین گزارش', kind: 'report' },
  ],
  filters: [],
  stats: [],
  allowedPersistenceKeys: [],
  detailsException: true,
} as const satisfies TableRegistry & { detailsException: true }

export const usersStatusOptions = [
  { value: 'new', label: 'جدید (۳۰ روز اخیر)' },
  { value: 'established', label: 'قدیمی‌تر از ۳۰ روز' },
  { value: 'unknown', label: 'نامشخص' },
] as const

export const usersTableRegistry: TableRegistry = {
  tableId: 'admin-users',
  title: 'فهرست کاربران',
  columns: [
    {
      id: 'label',
      header: 'کاربر',
      kind: 'text',
      sortKey: 'label',
      sortable: true,
    },
    {
      id: 'masked_id',
      header: 'شناسهٔ ماسک‌شده',
      kind: 'identifier',
      sortKey: 'masked_id',
      sortable: true,
    },
    {
      id: 'created_at',
      header: 'تاریخ ایجاد',
      kind: 'datetime',
      sortKey: 'created_at',
      sortable: true,
    },
    { id: 'status', header: 'وضعیت', kind: 'status' },
    {
      id: 'actions',
      header: 'عملیات',
      kind: 'actions',
      holdsDetails: true,
    },
  ],
  filters: [
    {
      id: 'q',
      type: 'search',
      label: 'جستجوی عمومی',
      placeholder: 'نام کاربر، شناسه، عدد یا تاریخ شمسی…',
      keys: ['q'],
      searchableColumns: ['label', 'masked_id', 'account_id', 'created_at'],
      maxLength: 100,
    },
    {
      id: 'status',
      type: 'select',
      label: 'وضعیت حساب',
      keys: ['status'],
      options: usersStatusOptions,
    },
    {
      id: 'created_range',
      type: 'dateRange',
      label: 'بازهٔ تاریخ ایجاد (شمسی)',
      keys: ['created_from', 'created_to'],
      minKey: 'created_from',
      maxKey: 'created_to',
    },
  ],
  stats: [
    {
      id: 'total',
      label: 'کل کاربران مجاز',
      hint: 'همهٔ حساب‌های در دسترس این نشست',
      filterStatus: '',
    },
    {
      id: 'new',
      label: 'کاربران جدید',
      hint: 'ایجادشده در ۳۰ روز اخیر',
      filterStatus: 'new',
    },
    {
      id: 'established',
      label: 'کاربران قدیمی‌تر',
      hint: 'ایجادشده پیش از ۳۰ روز اخیر',
      filterStatus: 'established',
    },
    {
      id: 'unknown',
      label: 'تاریخ نامشخص',
      hint: 'بدون تاریخ ایجاد مجاز',
      filterStatus: 'unknown',
    },
    {
      id: 'new_percent',
      label: 'سهم کاربران جدید',
      hint: 'درصد از کل کاربران مجاز',
      informational: true,
    },
  ],
  allowedPersistenceKeys: [
    'q',
    'status',
    'created_from',
    'created_to',
    'sort',
    'dir',
    'per_page',
  ],
}

export type UsersSortKey = 'created_at' | 'label' | 'masked_id' | 'account_id'
export type SortDirection = 'asc' | 'desc'

export type UsersFilterState = {
  q: string
  status: '' | 'new' | 'established' | 'unknown'
  createdFrom: string
  createdTo: string
  sort: UsersSortKey
  dir: SortDirection
  page: number
  perPage: number
}

export const defaultUsersFilterState: UsersFilterState = {
  q: '',
  status: '',
  createdFrom: '',
  createdTo: '',
  sort: 'created_at',
  dir: 'desc',
  page: 1,
  perPage: 10,
}

const sortKeys: readonly UsersSortKey[] = [
  'created_at',
  'label',
  'masked_id',
  'account_id',
]
const statusValues = ['', 'new', 'established', 'unknown'] as const

function isIsoUtcInstant(value: string): boolean {
  if (
    !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{3})?Z$/.test(value)
  ) {
    return false
  }
  return !Number.isNaN(new Date(value).getTime())
}

/** Validate a persisted/query key against the permitted user-list filters. */
export function validateUsersFilterValue(key: string, value: string): boolean {
  switch (key) {
    case 'q':
      return value.length <= 100
    case 'status':
      return (statusValues as readonly string[]).includes(value)
    case 'created_from':
    case 'created_to':
      return isIsoUtcInstant(value)
    case 'sort':
      return (sortKeys as readonly string[]).includes(value)
    case 'dir':
      return value === 'asc' || value === 'desc'
    case 'per_page':
      return value === '10' || value === '20' || value === '50'
    default:
      return false
  }
}

/** Convert the page filter state to the exact server query parameters. */
export function usersFilterToQuery(
  state: UsersFilterState,
  overrides: Partial<UsersFilterState> = {}
): Record<string, string> {
  const merged = { ...state, ...overrides }
  const query: Record<string, string> = {
    sort: merged.sort,
    dir: merged.dir,
    page: String(Math.max(1, Math.trunc(merged.page))),
    per_page: String(merged.perPage),
  }
  const q = merged.q.trim()
  if (q !== '') query.q = q
  if (merged.status !== '') query.status = merged.status
  if (merged.createdFrom !== '' && isIsoUtcInstant(merged.createdFrom)) {
    query.created_from = merged.createdFrom
  }
  if (merged.createdTo !== '' && isIsoUtcInstant(merged.createdTo)) {
    query.created_to = merged.createdTo
  }
  return query
}

/** Build persisted key/value pairs from state (page is intentionally not stored). */
export function usersFilterToPersisted(
  state: UsersFilterState
): Record<string, string> {
  const query = usersFilterToQuery(state, { page: 1 })
  const persisted: Record<string, string> = {}
  for (const key of usersTableRegistry.allowedPersistenceKeys) {
    if (query[key] && query[key] !== '') persisted[key] = query[key]
  }
  return persisted
}

/** Restore state from validated persisted values, falling back to safe defaults. */
export function usersStateFromPersisted(
  values: Record<string, string>
): UsersFilterState {
  const state: UsersFilterState = { ...defaultUsersFilterState }
  for (const [key, value] of Object.entries(values)) {
    if (!validateUsersFilterValue(key, value)) continue
    if (key === 'q') state.q = value
    else if (key === 'status') state.status = value as UsersFilterState['status']
    else if (key === 'created_from') state.createdFrom = value
    else if (key === 'created_to') state.createdTo = value
    else if (key === 'sort') state.sort = value as UsersSortKey
    else if (key === 'dir') state.dir = value as SortDirection
    else if (key === 'per_page') state.perPage = Number(value)
  }
  return state
}

/** Validate that a registry keeps details inside the last logical column only. */
export function registryHasValidDetailsColumn(registry: TableRegistry): boolean {
  if (registry.tableId === recipientTableRegistry.tableId) return false
  const indexes = registry.columns
    .map((column, index) => (column.holdsDetails ? index : -1))
    .filter((index) => index >= 0)
  return (
    indexes.length === 1 &&
    indexes[0] === registry.columns.length - 1 &&
    registry.columns[indexes[0]].kind === 'actions'
  )
}
