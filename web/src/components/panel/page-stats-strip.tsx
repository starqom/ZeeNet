import { RefreshCw } from 'lucide-react'
import { cn } from '@/lib/utils'
import { Button } from '@/components/ui/button'

export type PageStatCard = {
  id: string
  label: string
  value: string
  hint: string
  onClick?: () => void
  active?: boolean
}

type PageStatsStripProps = {
  cards: readonly PageStatCard[]
  loading?: boolean
  error?: string | null
  onRetry?: () => void
  stale?: boolean
  ariaLabel?: string
}

/**
 * Shared five-card horizontal strip. Cards never wrap or stack vertically,
 * and the strip always renders exactly the supplied cards (five for P2-09)
 * even while loading or after an error so layout and card count stay stable.
 */
export function PageStatsStrip({
  cards,
  loading = false,
  error = null,
  onRetry,
  stale = false,
  ariaLabel = 'کارت‌های آماری صفحه',
}: PageStatsStripProps) {
  const state = error ? 'error' : loading ? 'loading' : 'ready'
  return (
    <div className='grid min-w-0 gap-2' data-testid='page-stats-wrapper'>
      <div
        role='region'
        aria-label={ariaLabel}
        aria-busy={loading || stale || undefined}
        data-testid='page-stats-strip'
        data-strip-state={state}
        data-card-count={cards.length}
        tabIndex={0}
        className='flex max-w-full min-w-0 flex-nowrap gap-3 overflow-x-auto pb-2 focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none'
      >
        {cards.map((card) => {
          const interactive =
            Boolean(card.onClick) && !loading && !error && !stale
          const content = (
            <div className='grid min-w-0 gap-1 text-start'>
              <span className='text-muted-foreground text-sm whitespace-nowrap'>
                {card.label}
              </span>
              <span
                className='font-mono text-2xl font-bold whitespace-nowrap'
                data-stat-value
              >
                {loading ? '…' : error ? '—' : card.value}
              </span>
              <span className='text-muted-foreground text-xs whitespace-nowrap'>
                {loading
                  ? 'در حال دریافت…'
                  : error
                    ? 'آمار در دسترس نیست'
                    : card.hint}
              </span>
            </div>
          )
          const shell = cn(
            'min-w-[220px] max-w-[82vw] shrink-0 rounded-xl border bg-card p-4 text-start shadow-sm whitespace-nowrap sm:min-w-[235px]',
            card.onClick &&
              'focus-visible:ring-ring focus-visible:ring-2 focus-visible:outline-none',
            interactive &&
              'hover:bg-accent cursor-pointer transition-colors',
            card.active && 'border-primary bg-muted',
            (loading || error) && card.onClick && 'cursor-default opacity-70'
          )
          return card.onClick ? (
            <button
              key={card.id}
              type='button'
              data-stat-id={card.id}
              data-stat-active={card.active ? 'true' : 'false'}
              aria-pressed={Boolean(card.active)}
              aria-label={`${card.label}: ${
                loading
                  ? 'در حال دریافت'
                  : error
                    ? 'در دسترس نیست'
                    : card.value
              }`}
              disabled={!interactive}
              onClick={card.onClick}
              className={shell}
            >
              {content}
            </button>
          ) : (
            <div
              key={card.id}
              data-stat-id={card.id}
              data-stat-active='false'
              className={shell}
            >
              {content}
            </div>
          )
        })}
      </div>
      {error ? (
        <div
          role='alert'
          className='text-destructive flex flex-wrap items-center gap-2 text-xs'
        >
          <span>{error}</span>
          {onRetry && (
            <Button
              type='button'
              variant='outline'
              size='sm'
              className='min-h-11 sm:min-h-8'
              onClick={onRetry}
            >
              <RefreshCw aria-hidden='true' className='size-4' />
              تلاش دوباره برای آمار
            </Button>
          )}
        </div>
      ) : (
        stale &&
        !loading && (
          <p role='status' className='text-muted-foreground text-xs'>
            در حال به‌روزرسانی آمار…
          </p>
        )
      )}
    </div>
  )
}
