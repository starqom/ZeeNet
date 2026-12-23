export type FilterScope = {
  actorId: string
  accountId: string | null
  supportId: string | null
  role: string
  tableId: string
  generation: string
}

export type StorageLike = Pick<Storage, 'getItem' | 'setItem' | 'removeItem'>

const STORAGE_VERSION = 1
const MAX_VALUE_LENGTH = 200

/** Stable storage scope covering user, account, support scope, table, role and generation. */
export function filterScopeKey(scope: FilterScope): string {
  return [
    'zeenet-filters-v1',
    scope.role,
    scope.actorId,
    scope.accountId ?? '-',
    scope.supportId ?? '-',
    scope.tableId,
    scope.generation,
  ].join(':')
}

function defaultStorage(): StorageLike | null {
  try {
    if (typeof window === 'undefined' || !window.localStorage) return null
    return window.localStorage
  } catch {
    return null
  }
}

/** Load only permitted persisted filters for the exact scope; never throws. */
export function loadPersistedFilters(
  scope: FilterScope,
  allowedKeys: readonly string[],
  validate?: (key: string, value: string) => boolean,
  storage: StorageLike | null = defaultStorage()
): Record<string, string> {
  if (!storage) return {}
  const allowed = new Set(allowedKeys)
  try {
    const raw = storage.getItem(filterScopeKey(scope))
    if (!raw) return {}
    const parsed: unknown = JSON.parse(raw)
    if (
      !parsed ||
      typeof parsed !== 'object' ||
      (parsed as { version?: unknown }).version !== STORAGE_VERSION
    ) {
      return {}
    }
    const filters = (parsed as { filters?: unknown }).filters
    if (!filters || typeof filters !== 'object' || Array.isArray(filters)) {
      return {}
    }
    const result: Record<string, string> = {}
    for (const [key, value] of Object.entries(filters)) {
      if (!allowed.has(key)) continue
      if (typeof value !== 'string' || value.length > MAX_VALUE_LENGTH) continue
      if (validate && !validate(key, value)) continue
      if (value !== '') result[key] = value
    }
    return result
  } catch {
    return {}
  }
}

/** Persist the current permitted filters for the exact scope. */
export function persistFilters(
  scope: FilterScope,
  filters: Record<string, string>,
  allowedKeys: readonly string[],
  storage: StorageLike | null = defaultStorage()
): void {
  if (!storage) return
  const allowed = new Set(allowedKeys)
  const clean: Record<string, string> = {}
  for (const [key, value] of Object.entries(filters)) {
    if (!allowed.has(key) || typeof value !== 'string') continue
    if (value === '' || value.length > MAX_VALUE_LENGTH) continue
    clean[key] = value
  }
  try {
    if (Object.keys(clean).length === 0) {
      storage.removeItem(filterScopeKey(scope))
      return
    }
    storage.setItem(
      filterScopeKey(scope),
      JSON.stringify({ version: STORAGE_VERSION, filters: clean })
    )
  } catch {
    // Storage may be unavailable or full; filters still work for this page.
  }
}

/** Remove all persisted filters for one exact scope. */
export function clearPersistedFilters(
  scope: FilterScope,
  storage: StorageLike | null = defaultStorage()
): void {
  if (!storage) return
  try {
    storage.removeItem(filterScopeKey(scope))
  } catch {
    // Ignore unavailable storage.
  }
}
