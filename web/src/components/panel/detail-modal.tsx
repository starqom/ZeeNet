import { type ReactNode, type RefObject } from 'react'
import { RefreshCw } from 'lucide-react'
import { Button } from '@/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'

type DetailModalProps = {
  open: boolean
  onOpenChange: (open: boolean) => void
  title: string
  description?: string
  children?: ReactNode
  footer?: ReactNode
  returnFocusRef?: RefObject<HTMLElement | null>
  loading?: boolean
  loadingLabel?: string
  error?: string | null
  offline?: boolean
  empty?: boolean
  emptyLabel?: string
  onRetry?: () => void
  className?: string
}

/**
 * Shared details modal: Radix traps focus, Escape closes, and focus returns
 * to the triggering control. Loading, offline, error, empty and ready states
 * are explicit and never present stale content as current.
 */
export function DetailModal({
  open,
  onOpenChange,
  title,
  description,
  children,
  footer,
  returnFocusRef,
  loading = false,
  loadingLabel = 'در حال دریافت جزئیات…',
  error = null,
  offline = false,
  empty = false,
  emptyLabel = 'جزئیاتی برای نمایش وجود ندارد.',
  onRetry,
  className,
}: DetailModalProps) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent
        data-testid='detail-modal'
        className={
          className ??
          'max-h-[85svh] overflow-y-auto sm:max-w-md'
        }
        onCloseAutoFocus={(event) => {
          const target = returnFocusRef?.current
          if (target && target.isConnected) {
            event.preventDefault()
            target.focus()
          }
        }}
      >
        <DialogHeader>
          <DialogTitle>{title}</DialogTitle>
          <DialogDescription>
            {description ??
              'این اطلاعات فقط از مسیر مجاز سرور خوانده شده و دادهٔ خصوصی یا زمینهٔ ورود به حساب نیست.'}
          </DialogDescription>
        </DialogHeader>
        {loading ? (
          <p role='status' className='text-muted-foreground text-sm'>
            {loadingLabel}
          </p>
        ) : offline ? (
          <p role='alert' className='text-destructive text-sm leading-6'>
            اتصال به سرور برقرار نیست؛ برای مشاهدهٔ جزئیات، اتصال را بررسی کنید
            و دوباره تلاش کنید.
          </p>
        ) : error ? (
          <div role='alert' className='grid gap-3'>
            <p className='text-destructive text-sm leading-6'>{error}</p>
            {onRetry && (
              <Button
                type='button'
                variant='outline'
                className='min-h-11 w-fit sm:min-h-9'
                onClick={onRetry}
              >
                <RefreshCw aria-hidden='true' className='size-4' />
                تلاش دوباره
              </Button>
            )}
          </div>
        ) : empty ? (
          <p role='status' className='text-muted-foreground text-sm'>
            {emptyLabel}
          </p>
        ) : (
          <div className='text-sm leading-7'>{children}</div>
        )}
        {footer && <DialogFooter>{footer}</DialogFooter>}
      </DialogContent>
    </Dialog>
  )
}
