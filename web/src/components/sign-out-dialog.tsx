import { useState } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { logout } from '@/stores/auth-store'
import { broadcastSession } from '@/stores/session-sync'
import { usePanelSession } from '@/features/auth/session-context'
import { ConfirmDialog } from '@/components/confirm-dialog'

interface SignOutDialogProps {
  open: boolean
  onOpenChange: (open: boolean) => void
  returnFocusRef?: React.RefObject<HTMLElement | null>
}

export function SignOutDialog({
  open,
  onOpenChange,
  returnFocusRef,
}: SignOutDialogProps) {
  const session = usePanelSession()
  const queryClient = useQueryClient()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function handleSignOut() {
    if (busy) return
    setBusy(true)
    setError('')
    try {
      await logout(session.csrf)
      sessionStorage.removeItem('zeenet_support_return')
      queryClient.clear()
      broadcastSession({ type: 'logout' })
      window.location.replace('/')
    } catch (err) {
      const status = err instanceof Error ? err.message : ''
      setError(
        status === '419'
          ? 'نشست منقضی شده است. صفحه را تازه کنید و دوباره تلاش کنید.'
          : 'خروج از حساب انجام نشد. اتصال شبکه یا وضعیت نشست را بررسی کنید.'
      )
      setBusy(false)
    }
  }

  return (
    <ConfirmDialog
      open={open}
      onOpenChange={(next) => {
        if (busy) return
        if (!next) {
          setError('')
          setBusy(false)
        }
        onOpenChange(next)
      }}
      title='خروج از حساب'
      desc='آیا از حساب خارج می‌شوید؟ نشست فعلی روی سرور پایان می‌یابد و برای ورود دوباره باید شماره موبایل، رمز عبور و کد پیامکی را تأیید کنید.'
      confirmText={busy ? 'در حال خروج…' : 'خروج از حساب'}
      cancelBtnText='انصراف'
      destructive
      disabled={busy}
      isLoading={busy}
      handleConfirm={() => void handleSignOut()}
      returnFocusRef={returnFocusRef}
      className='sm:max-w-sm'
    >
      {error && (
        <p role='alert' className='text-destructive text-sm'>
          {error}
        </p>
      )}
    </ConfirmDialog>
  )
}
