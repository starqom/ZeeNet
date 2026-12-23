import { useEffect, useId, useRef, useState } from 'react'
import { RotateCcw, SearchIcon, X } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { MoneyInput, NumberInput } from '@/components/panel/money-inputs.tsx'
import { JalaliDateRangePicker } from '@/components/panel/jalali-pickers.tsx'
import { type TableRegistry } from '@/shared/table-registry.ts'

export type FilterValues = Record<string, string>
type InvalidMap = Record<string, string>

export const SEARCH_DEBOUNCE_MS = 300

function emptyDraft(registry: TableRegistry): FilterValues {
  const draft: FilterValues = {}
  for (const field of registry.filters) {
    for (const key of field.keys) draft[key] = ''
  }
  return draft
}

function initialDraft(
  registry: TableRegistry,
  values: FilterValues
): FilterValues {
  const draft = emptyDraft(registry)
  for (const key of Object.keys(draft)) {
    const value = values[key]
    if (typeof value === 'string') draft[key] = value
  }
  return draft
}

function collectValues(
  registry: TableRegistry,
  draft: FilterValues
): FilterValues {
  const result: FilterValues = {}
  for (const field of registry.filters) {
    for (const key of field.keys) {
      const raw = draft[key] ?? ''
      result[key] =
        field.type === 'search' || key === 'q' ? raw.trim() : raw
    }
  }
  return result
}

type UniversalAdvancedFilterProps = {
  registry: TableRegistry
  values: FilterValues
  onApply: (values: FilterValues) => void
  onSearch?: (q: string) => void
  onReset: () => void
  loading?: boolean
  disabled?: boolean
}

/**
 * Fixed registry-driven advanced filter form. Mount with a new React key when
 * an external action (stat card, chip deletion, reset) changes filters.
 */
export function UniversalAdvancedFilter({
  registry,
  values,
  onApply,
  onSearch,
  onReset,
  loading = false,
  disabled = false,
}: UniversalAdvancedFilterProps) {
  const baseId = useId().replace(/:/g, '')
  const [draft, setDraft] = useState<FilterValues>(() =>
    initialDraft(registry, values)
  )
  const [invalid, setInvalid] = useState<InvalidMap>({})
  const [resetCounter, setResetCounter] = useState(0)

  const draftRef = useRef(draft)
  const callbacksRef = useRef({ onApply, onSearch, onReset, registry })

  useEffect(() => {
    draftRef.current = draft
    callbacksRef.current = { onApply, onSearch, onReset, registry }
  })

  const searchField = registry.filters.find((field) => field.type === 'search')
  const searchKey = searchField?.keys[0] ?? 'q'
  const trimmedQ = (draft[searchKey] ?? '').trim()
  const lastLiveQ = useRef((values[searchKey] ?? '').trim())
  const hasSearch = Boolean(searchField)

  useEffect(() => {
    if (!hasSearch) return
    if (trimmedQ === lastLiveQ.current) return
    const timer = window.setTimeout(() => {
      if (trimmedQ === lastLiveQ.current) return
      lastLiveQ.current = trimmedQ
      const current = callbacksRef.current
      if (current.onSearch) {
        current.onSearch(trimmedQ)
      } else {
        current.onApply(collectValues(current.registry, draftRef.current))
      }
    }, SEARCH_DEBOUNCE_MS)
    return () => window.clearTimeout(timer)
  }, [trimmedQ, hasSearch])

  const updateDraft = (key: string, value: string) => {
    setDraft((previous) => ({ ...previous, [key]: value }))
  }

  const setFieldValidity = (key: string, valid: boolean, error: string | null) => {
    setInvalid((previous) => {
      if (valid) {
        if (!(key in previous)) return previous
        const next = { ...previous }
        delete next[key]
        return next
      }
      const message = error ?? 'مقدار واردشده معتبر نیست.'
      if (previous[key] === message) return previous
      return { ...previous, [key]: message }
    })
  }

  const invalidMessages = Object.values(invalid)
  const hasInvalid = invalidMessages.length > 0

  function handleApply() {
    if (hasInvalid) return
    const next = collectValues(registry, draft)
    lastLiveQ.current = (next[searchKey] ?? '').trim()
    onApply(next)
  }

  function handleReset() {
    setDraft(emptyDraft(registry))
    setInvalid({})
    setResetCounter((value) => value + 1)
    lastLiveQ.current = ''
    onReset()
  }

  return (
    <Card data-testid='universal-advanced-filter' className='min-w-0 max-w-full'>
      <CardHeader className='flex flex-row flex-wrap items-center justify-between gap-2 p-4 pb-2'>
        <CardTitle className='text-base'>فیلتر پیشرفته</CardTitle>
        <Button
          type='button'
          variant='ghost'
          size='sm'
          disabled={disabled}
          onClick={handleReset}
          className='min-h-11 gap-1 sm:min-h-8'
          aria-label='پاک‌سازی همهٔ فیلترها'
        >
          <X aria-hidden='true' className='size-4' />
          پاک‌سازی
        </Button>
      </CardHeader>
      <CardContent className='p-4 pt-2'>
        <form
          className='grid min-w-0 gap-4'
          noValidate
          onSubmit={(event) => {
            event.preventDefault()
            if (hasInvalid) return
            handleApply()
          }}
        >
          <div className='grid min-w-0 gap-3 md:grid-cols-2 xl:grid-cols-4'>
            {registry.filters.map((field) => {
              if (field.type === 'search') {
                const key = field.keys[0] ?? 'q'
                const fieldId = `${baseId}-${field.id}`
                return (
                  <div
                    key={field.id}
                    className='grid min-w-0 gap-1.5 md:col-span-2 xl:col-span-2'
                  >
                    <label htmlFor={fieldId} className='text-sm font-medium'>
                      {field.label}
                    </label>
                    <div className='relative min-w-0'>
                      <SearchIcon
                        aria-hidden='true'
                        className='text-muted-foreground pointer-events-none absolute start-3 top-1/2 size-4 -translate-y-1/2'
                      />
                      <Input
                        id={fieldId}
                        name='q'
                        type='text'
                        autoComplete='off'
                        dir='rtl'
                        maxLength={field.maxLength ?? 100}
                        disabled={disabled}
                        value={draft[key] ?? ''}
                        placeholder={field.placeholder}
                        onChange={(event) => updateDraft(key, event.target.value)}
                        className='h-11 ps-9'
                      />
                    </div>
                    <p className='text-muted-foreground text-xs leading-5'>
                      جستجو در همهٔ ستون‌های مجاز، بدون حساسیت به ارقام و فاصله؛
                      تاریخ شمسی هم قابل جستجو است.
                    </p>
                  </div>
                )
              }
              if (field.type === 'select') {
                const key = field.keys[0] ?? field.id
                const fieldId = `${baseId}-${field.id}`
                return (
                  <div key={field.id} className='grid min-w-0 gap-1.5'>
                    <label htmlFor={fieldId} className='text-sm font-medium'>
                      {field.label}
                    </label>
                    <select
                      id={fieldId}
                      name={key}
                      disabled={disabled}
                      value={draft[key] ?? ''}
                      onChange={(event) => updateDraft(key, event.target.value)}
                      className='bg-background focus-visible:ring-ring h-11 w-full min-w-0 rounded-md border px-3 text-sm focus-visible:ring-2 focus-visible:outline-none disabled:opacity-50'
                    >
                      <option value=''>همه</option>
                      {(field.options ?? []).map((option) => (
                        <option key={option.value} value={option.value}>
                          {option.label}
                        </option>
                      ))}
                    </select>
                  </div>
                )
              }
              if (field.type === 'dateRange') {
                const minKey = field.minKey ?? field.keys[0]
                const maxKey = field.maxKey ?? field.keys[1]
                const fieldId = `${baseId}-${field.id}`
                return (
                  <fieldset
                    key={field.id}
                    className='grid min-w-0 gap-1.5 md:col-span-2 xl:col-span-2'
                  >
                    <legend className='mb-1 text-sm font-medium'>
                      {field.label}
                    </legend>
                    <JalaliDateRangePicker
                      id={fieldId}
                      fromLabel='از تاریخ'
                      toLabel='تا تاریخ'
                      disabled={disabled}
                      resetToken={resetCounter}
                      value={{
                        from: draft[minKey] || null,
                        to: draft[maxKey] || null,
                      }}
                      onValidityChange={(valid, error) =>
                        setFieldValidity(field.id, valid, error)
                      }
                      onChange={(range) => {
                        setDraft((previous) => ({
                          ...previous,
                          [minKey]: range.from ?? '',
                          [maxKey]: range.to ?? '',
                        }))
                      }}
                    />
                  </fieldset>
                )
              }
              if (field.type === 'moneyRange' || field.type === 'numberRange') {
                const minKey = field.minKey ?? field.keys[0]
                const maxKey = field.maxKey ?? field.keys[1]
                const fieldId = `${baseId}-${field.id}`
                return (
                  <fieldset
                    key={field.id}
                    className='grid min-w-0 gap-1.5 md:col-span-2'
                  >
                    <legend className='mb-1 text-sm font-medium'>
                      {field.label}
                    </legend>
                    <div className='grid min-w-0 gap-2 sm:grid-cols-2'>
                      <div className='grid min-w-0 gap-1'>
                        <label
                          htmlFor={`${fieldId}-min`}
                          className='text-muted-foreground text-xs'
                        >
                          حداقل
                        </label>
                        {field.type === 'moneyRange' ? (
                          <MoneyInput
                            id={`${fieldId}-min`}
                            name={minKey}
                            disabled={disabled}
                            resetToken={resetCounter}
                            value={draft[minKey] ?? ''}
                            onValueChange={(next) => updateDraft(minKey, next)}
                            onValidityChange={(valid, error) =>
                              setFieldValidity(minKey, valid, error)
                            }
                          />
                        ) : (
                          <NumberInput
                            id={`${fieldId}-min`}
                            name={minKey}
                            disabled={disabled}
                            resetToken={resetCounter}
                            value={draft[minKey] ?? ''}
                            onValueChange={(next) => updateDraft(minKey, next)}
                            onValidityChange={(valid, error) =>
                              setFieldValidity(minKey, valid, error)
                            }
                          />
                        )}
                      </div>
                      <div className='grid min-w-0 gap-1'>
                        <label
                          htmlFor={`${fieldId}-max`}
                          className='text-muted-foreground text-xs'
                        >
                          حداکثر
                        </label>
                        {field.type === 'moneyRange' ? (
                          <MoneyInput
                            id={`${fieldId}-max`}
                            name={maxKey}
                            disabled={disabled}
                            resetToken={resetCounter}
                            value={draft[maxKey] ?? ''}
                            onValueChange={(next) => updateDraft(maxKey, next)}
                            onValidityChange={(valid, error) =>
                              setFieldValidity(maxKey, valid, error)
                            }
                          />
                        ) : (
                          <NumberInput
                            id={`${fieldId}-max`}
                            name={maxKey}
                            disabled={disabled}
                            resetToken={resetCounter}
                            value={draft[maxKey] ?? ''}
                            onValueChange={(next) => updateDraft(maxKey, next)}
                            onValidityChange={(valid, error) =>
                              setFieldValidity(maxKey, valid, error)
                            }
                          />
                        )}
                      </div>
                    </div>
                  </fieldset>
                )
              }
              return null
            })}
          </div>
          {hasInvalid && (
            <p role='alert' className='text-destructive text-xs'>
              برخی فیلترها نامعتبر هستند؛ تا اصلاح آن‌ها اعمال فیلتر ممکن نیست.
            </p>
          )}
          <div className='flex flex-wrap items-center gap-2'>
            <Button
              type='submit'
              className='min-h-11 sm:min-h-9'
              disabled={disabled || loading || hasInvalid}
            >
              اعمال فیلتر
            </Button>
            <Button
              type='button'
              variant='outline'
              className='min-h-11 gap-1 sm:min-h-9'
              disabled={disabled}
              onClick={handleReset}
            >
              <RotateCcw aria-hidden='true' className='size-4' />
              بازنشانی
            </Button>
            {loading && (
              <span role='status' className='text-muted-foreground text-xs'>
                در حال اعمال فیلتر…
              </span>
            )}
          </div>
        </form>
      </CardContent>
    </Card>
  )
}
