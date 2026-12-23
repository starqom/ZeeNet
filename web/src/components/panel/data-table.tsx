import { type ReactNode } from 'react'
import { ArrowDown, ArrowUp, ArrowUpDown, ShieldAlert } from 'lucide-react'
import { cn } from '@/lib/utils'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'

export type DataTableState = 'ready' | 'loading' | 'error' | 'empty' | 'forbidden'

export type DataTableColumn<T> = {
  id: string
  header: string
  cell: (row: T) => ReactNode
  sortKey?: string
  sortable?: boolean
  headerClassName?: string
  cellClassName?: string
}

export type DataTableProps<T> = {
  columns: readonly DataTableColumn<T>[]
  rows: readonly T[]
  rowKey: (row: T) => string
  caption: string
  state?: DataTableState
  loadingLabel?: string
  stale?: boolean
  staleLabel?: string
  errorTitle?: string
  errorMessage?: string
  onRetry?: () => void
  retryLabel?: string
  emptyTitle?: string
  emptyMessage?: string
  forbiddenTitle?: string
  forbiddenMessage?: string
  sort?: { key: string; dir: 'asc' | 'desc' } | null
  onSortChange?: (key: string) => void
  minTableWidthClass?: string
  footer?: ReactNode
  testId?: string
}

export function DataTable<T>({
  columns,
  rows,
  rowKey,
  caption,
  state,
  loadingLabel = 'در حال دریافت داده‌ها…',
  stale = false,
  staleLabel = 'در حال تازه‌سازی داده‌ها…',
  errorTitle = 'دریافت داده‌ها ممکن نشد',
  errorMessage = 'ارتباط با سرور برقرار نشد یا دریافت داده‌ها ممکن نشد.',
  onRetry,
  retryLabel = 'تلاش دوباره',
  emptyTitle = 'موردی برای نمایش وجود ندارد',
  emptyMessage = 'با فیلترهای فعلی ردیفی یافت نشد.',
  forbiddenTitle = 'دسترسی مجاز نیست',
  forbiddenMessage = 'نمایش این فهرست برای نقش فعلی مجاز نیست.',
  sort,
  onSortChange,
  minTableWidthClass = 'min-w-[720px]',
  footer,
  testId = 'data-table',
}: DataTableProps<T>) {
  const resolvedState: DataTableState =
    state ?? (rows.length === 0 ? 'empty' : 'ready')

  if (resolvedState === 'loading') {
    return (
      <Card data-testid={testId} data-table-state='loading'>
        <CardContent className='p-4'>
          <p role='status' className='text-muted-foreground text-sm'>
            {loadingLabel}
          </p>
        </CardContent>
      </Card>
    )
  }

  if (resolvedState === 'forbidden') {
    return (
      <Card
        role='alert'
        data-testid={testId}
        data-table-state='forbidden'
        className='max-w-xl'
      >
        <CardHeader>
          <CardTitle className='flex items-center gap-2'>
            <ShieldAlert aria-hidden='true' className='size-5' />
            {forbiddenTitle}
          </CardTitle>
          <CardDescription>{forbiddenMessage}</CardDescription>
        </CardHeader>
      </Card>
    )
  }

  if (resolvedState === 'error') {
    return (
      <Card
        role='alert'
        data-testid={testId}
        data-table-state='error'
        className='max-w-xl'
      >
        <CardHeader>
          <CardTitle>{errorTitle}</CardTitle>
          <CardDescription>{errorMessage}</CardDescription>
        </CardHeader>
        {onRetry && (
          <CardContent>
            <Button type='button' onClick={onRetry}>
              {retryLabel}
            </Button>
          </CardContent>
        )}
      </Card>
    )
  }

  if (resolvedState === 'empty') {
    return (
      <Card role='status' data-testid={testId} data-table-state='empty'>
        <CardHeader>
          <CardTitle>{emptyTitle}</CardTitle>
          <CardDescription>{emptyMessage}</CardDescription>
        </CardHeader>
      </Card>
    )
  }

  return (
    <div className='grid min-w-0 gap-2' data-testid={testId} data-table-state='ready'>
      {stale && (
        <p role='status' className='text-muted-foreground text-xs'>
          {staleLabel}
        </p>
      )}
      <Card className='min-w-0 overflow-hidden'>
        <CardContent className='min-w-0 p-0'>
          <div
            role='region'
            aria-label={`${caption} — ناحیهٔ اسکرول افقی`}
            tabIndex={0}
            data-testid='table-scroll-region'
            aria-busy={stale || undefined}
            className='max-w-full min-w-0 overflow-x-auto focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none [&_[data-slot=table-container]]:overflow-x-visible'
          >
            <Table
              aria-label={caption}
              className={cn(minTableWidthClass, '[&_td]:py-1.5')}
            >
              <TableHeader>
                <TableRow>
                  {columns.map((column) => {
                    const activeSort =
                      column.sortKey && sort?.key === column.sortKey
                    const nextDir =
                      activeSort && sort?.dir === 'asc' ? 'desc' : 'asc'
                    return (
                      <TableHead
                        key={column.id}
                        scope='col'
                        aria-sort={
                          column.sortable && column.sortKey
                            ? activeSort
                              ? sort?.dir === 'asc'
                                ? 'ascending'
                                : 'descending'
                              : 'none'
                            : undefined
                        }
                        data-column={column.id}
                        className={cn(
                          'whitespace-nowrap',
                          column.headerClassName
                        )}
                      >
                        {column.sortable && column.sortKey && onSortChange ? (
                          <button
                            type='button'
                            className='focus-visible:ring-ring inline-flex min-h-9 items-center gap-1 rounded-sm whitespace-nowrap focus-visible:ring-2 focus-visible:outline-none'
                            onClick={() => onSortChange(column.sortKey!)}
                            aria-label={`مرتب‌سازی بر اساس ${column.header} (${
                              nextDir === 'asc' ? 'صعودی' : 'نزولی'
                            })`}
                          >
                            <span>{column.header}</span>
                            {activeSort ? (
                              sort?.dir === 'asc' ? (
                                <ArrowUp
                                  aria-hidden='true'
                                  className='size-3.5'
                                />
                              ) : (
                                <ArrowDown
                                  aria-hidden='true'
                                  className='size-3.5'
                                />
                              )
                            ) : (
                              <ArrowUpDown
                                aria-hidden='true'
                                className='text-muted-foreground size-3.5'
                              />
                            )}
                          </button>
                        ) : (
                          column.header
                        )}
                      </TableHead>
                    )
                  })}
                </TableRow>
              </TableHeader>
              <TableBody>
                {rows.map((row) => (
                  <TableRow
                    key={rowKey(row)}
                    data-row-key={rowKey(row)}
                    className='[&>td]:whitespace-nowrap'
                  >
                    {columns.map((column) => (
                      <TableCell
                        key={column.id}
                        data-column={column.id}
                        className={cn('whitespace-nowrap', column.cellClassName)}
                      >
                        {column.cell(row)}
                      </TableCell>
                    ))}
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </div>
        </CardContent>
      </Card>
      {footer}
    </div>
  )
}

type TablePaginationProps = {
  page: number
  totalPages: number
  total: number
  perPage: number
  onPageChange: (page: number) => void
  onPerPageChange?: (perPage: number) => void
  disabled?: boolean
  perPageOptions?: readonly number[]
}

export function TablePagination({
  page,
  totalPages,
  total,
  perPage,
  onPageChange,
  onPerPageChange,
  disabled = false,
  perPageOptions = [10, 20, 50],
}: TablePaginationProps) {
  const safeTotalPages = Math.max(1, totalPages)
  return (
    <nav
      aria-label='صفحه‌بندی فهرست'
      data-testid='table-pagination'
      className='flex min-w-0 flex-wrap items-center justify-between gap-2 text-sm'
    >
      <p className='text-muted-foreground whitespace-nowrap' role='status'>
        صفحهٔ {page} از {safeTotalPages} — {total} ردیف
      </p>
      <div className='flex min-w-0 flex-wrap items-center gap-2'>
        {onPerPageChange && (
          <label className='flex items-center gap-2 whitespace-nowrap'>
            <span className='text-muted-foreground text-xs'>در هر صفحه</span>
            <select
              aria-label='تعداد ردیف در هر صفحه'
              className='bg-background focus-visible:ring-ring h-11 rounded-md border px-2 text-sm focus-visible:ring-2 focus-visible:outline-none disabled:opacity-50'
              value={String(perPage)}
              disabled={disabled}
              onChange={(event) => onPerPageChange(Number(event.target.value))}
            >
              {perPageOptions.map((option) => (
                <option key={option} value={option}>
                  {option}
                </option>
              ))}
            </select>
          </label>
        )}
        <Button
          type='button'
          variant='outline'
          className='min-h-11 sm:min-h-9'
          disabled={disabled || page <= 1}
          onClick={() => onPageChange(Math.max(1, page - 1))}
        >
          صفحهٔ قبل
        </Button>
        <Button
          type='button'
          variant='outline'
          className='min-h-11 sm:min-h-9'
          disabled={disabled || page >= safeTotalPages}
          onClick={() => onPageChange(Math.min(safeTotalPages, page + 1))}
        >
          صفحهٔ بعد
        </Button>
      </div>
    </nav>
  )
}
