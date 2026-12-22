import { useState } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { LogOut } from 'lucide-react'
import {
  maskAccountId,
  panelRequest,
  sessionSchema,
  type PanelSession,
} from '@/stores/auth-store'
import { broadcastSession } from '@/stores/session-sync'
import { Button } from '@/components/ui/button'

function returnPath() {
  try {
    const stored = sessionStorage.getItem('zeenet_support_return')
    if (stored && /^\/users(?:\?.*)?$/.test(stored)) return stored
  } catch {
    // Storage can be unavailable; fall back to the admin list.
  }
  return '/users'
}

export function SupportBanner({ session }: { session: PanelSession }) {
  const queryClient = useQueryClient()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  if (!session.support_id) return null

  async function endSupport() {
    if (busy || !session.support_id) return
    setBusy(true)
    setError('')
    try {
      sessionSchema.parse(
        await panelRequest(
          'support',
          'DELETE',
          session.csrf,
          undefined,
          session.support_id
        )
      )
      try {
        sessionStorage.removeItem('zeenet_support_return')
      } catch {
        // Ignore unavailable tab storage.
      }
      queryClient.clear()
      broadcastSession({ type: 'session-change' })
      window.location.replace(returnPath())
    } catch (err) {
      const status = err instanceof Error ? err.message : ''
      setError(
        status === '419'
          ? 'نشست منقضی شده است. صفحه را تازه کنید و دوباره تلاش کنید.'
          : status === '404' || status === '403'
            ? 'پایان پشتیبانی ممکن نشد؛ دسترسی یا زمینهٔ پشتیبانی تغییر کرده است. صفحه را تازه کنید.'
            : 'پایان پشتیبانی انجام نشد. اتصال به سرور را بررسی کنید و دوباره تلاش کنید.'
      )
      setBusy(false)
    }
  }

  return (
    <div
      data-testid='support-banner'
      role='status'
      aria-live='polite'
      className='bg-amber-50 text-amber-950 dark:bg-amber-950/40 dark:text-amber-50 sticky top-0 z-40 flex flex-wrap items-center justify-center gap-2 border-b border-amber-300 px-3 py-2 text-sm dark:border-amber-800'
    >
      <strong className='inline-flex min-w-0 flex-wrap items-center gap-1'>
        <span>حالت پشتیبانی فعال است — حساب</span>
        <bdi dir='ltr' className='break-all'>
          {maskAccountId(session.account_id ?? session.actor_id)}
        </bdi>
      </strong>
      <Button
        type='button'
        size='sm'
        variant='outline'
        disabled={busy}
        aria-busy={busy}
        onClick={() => void endSupport()}
      >
        {busy ? (
          'در حال پایان پشتیبانی…'
        ) : (
          <>
            <LogOut aria-hidden='true' className='size-4' />
            پایان پشتیبانی
          </>
        )}
      </Button>
      {error && (
        <span role='alert' className='w-full text-center text-xs text-red-700 dark:text-red-300'>
          {error}
        </span>
      )}
    </div>
  )
}
