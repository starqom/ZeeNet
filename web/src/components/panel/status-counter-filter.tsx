import { cn } from '@/lib/utils'

export type StatusCounterValue = '' | 'new' | 'established' | 'unknown'

export type StatusFacetCounts = {
  all: number
  new: number
  established: number
  unknown: number
}

type StatusCounterFilterProps = {
  value: StatusCounterValue
  facets: StatusFacetCounts
  onChange: (value: StatusCounterValue) => void
  labels?: Partial<Record<StatusCounterValue, string>>
  disabled?: boolean
}

const defaultLabels: Record<StatusCounterValue, string> = {
  '': 'همه',
  new: 'جدید',
  established: 'قدیمی‌تر',
  unknown: 'نامشخص',
}

/** Server-facet status counters; selecting a counter sets only the status filter. */
export function StatusCounterFilter({
  value,
  facets,
  onChange,
  labels,
  disabled = false,
}: StatusCounterFilterProps) {
  const entries: { key: StatusCounterValue; count: number }[] = [
    { key: '', count: facets.all },
    { key: 'new', count: facets.new },
    { key: 'established', count: facets.established },
    { key: 'unknown', count: facets.unknown },
  ]
  return (
    <div
      role='group'
      aria-label='شمارنده‌های وضعیت'
      data-testid='status-counter-filter'
      className='flex max-w-full min-w-0 flex-nowrap gap-2 overflow-x-auto pb-1'
    >
      {entries.map(({ key, count }) => {
        const label = labels?.[key] ?? defaultLabels[key]
        const active = value === key
        const accessibleName = `${label} (${count})`
        return (
          <button
            key={key || 'all'}
            type='button'
            data-status-key={key || 'all'}
            aria-pressed={active}
            disabled={disabled}
            aria-label={accessibleName}
            onClick={() => onChange(active && key !== '' ? '' : key)}
            className={cn(
              'focus-visible:ring-ring inline-flex min-h-11 shrink-0 items-center gap-2 rounded-full border px-4 text-sm whitespace-nowrap transition-colors focus-visible:ring-2 focus-visible:outline-none sm:min-h-9',
              active
                ? 'border-primary bg-primary text-primary-foreground'
                : 'bg-background hover:bg-accent',
              disabled && 'pointer-events-none opacity-50'
            )}
          >
            <span>{label}</span>
            <span
              className='font-mono text-xs tabular-nums'
              data-status-count={key || 'all'}
            >
              {count}
            </span>
          </button>
        )
      })}
    </div>
  )
}
