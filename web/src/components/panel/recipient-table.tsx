import { useState } from 'react'
import { formatTehranDateTime } from '@/shared/jalali.ts'
import { cn } from '@/lib/utils'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'

export type RecipientDeliveryStatus =
  | 'delivered'
  | 'failed'
  | 'awaiting'
  | 'unknown'
  | 'not_sent'

export type RecipientRow = {
  id: string
  /** Full recipient number; synthetic in local tests only. */
  recipient: string
  status: RecipientDeliveryStatus
  /** UTC ISO instant of the last valid report, or null. */
  lastReport: string | null
}

const statusLabels: Record<RecipientDeliveryStatus, string> = {
  delivered: 'تحویل موفق',
  failed: 'ناموفق قطعی',
  awaiting: 'در انتظار گزارش',
  unknown: 'نامشخص / در بررسی',
  not_sent: 'ارسال‌نشده',
}

/**
 * Campaign recipient table exception (UI-F04): exactly three columns
 * (recipient, delivery status, last report) and never a details/eye column.
 * Every cell is single-line; the table scrolls horizontally independently.
 */
export function RecipientTable({
  rows,
  onCopy,
  className,
}: {
  rows: readonly RecipientRow[]
  onCopy?: (value: string) => void
  className?: string
}) {
  const [lastCopied, setLastCopied] = useState<string>('')

  async function copyRecipient(value: string) {
    setLastCopied(value)
    if (onCopy) {
      onCopy(value)
      return
    }
    try {
      await navigator.clipboard?.writeText(value)
    } catch {
      // Clipboard permission may be unavailable; the visible number remains.
    }
  }

  return (
    <div
      className={cn(
        'max-w-full min-w-0 overflow-x-auto rounded-md border focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none [&_[data-slot=table-container]]:overflow-x-visible',
        className
      )}
      role='region'
      aria-label='جدول گیرندگان کمپین — ناحیهٔ اسکرول افقی'
      tabIndex={0}
      data-testid='recipient-table-scroll'
    >
      <Table
        aria-label='جدول گیرندگان کمپین'
        data-testid='recipient-table'
        className='min-w-[640px]'
      >
        <TableHeader>
          <TableRow>
            <TableHead scope='col' data-column='recipient'>
              گیرنده
            </TableHead>
            <TableHead scope='col' data-column='status'>
              وضعیت تحویل
            </TableHead>
            <TableHead scope='col' data-column='last_report'>
              آخرین گزارش
            </TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {rows.map((row) => (
            <TableRow key={row.id} data-row-key={row.id}>
              <TableCell
                data-column='recipient'
                className='whitespace-nowrap'
              >
                <button
                  type='button'
                  dir='ltr'
                  onClick={() => void copyRecipient(row.recipient)}
                  className='focus-visible:ring-ring inline-flex min-h-11 items-center rounded-sm font-mono text-sm whitespace-nowrap focus-visible:ring-2 focus-visible:outline-none sm:min-h-8'
                  aria-label={`کپی شمارهٔ گیرنده ${row.recipient}`}
                  title='برای کپی لمس یا کلیک کنید'
                >
                  {row.recipient}
                </button>
              </TableCell>
              <TableCell data-column='status' className='whitespace-nowrap'>
                {statusLabels[row.status]}
              </TableCell>
              <TableCell
                data-column='last_report'
                className='whitespace-nowrap'
              >
                {row.lastReport ? (
                  <time
                    dateTime={row.lastReport}
                    dir='ltr'
                    className='inline-block font-mono whitespace-nowrap'
                  >
                    {formatTehranDateTime(row.lastReport, true)}
                  </time>
                ) : (
                  <span className='text-muted-foreground whitespace-nowrap'>
                    گزارش نشده
                  </span>
                )}
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
      <p className='sr-only' role='status' aria-live='polite'>
        {lastCopied
          ? `شمارهٔ ${lastCopied} برای کپی انتخاب شد.`
          : ''}
      </p>
    </div>
  )
}
