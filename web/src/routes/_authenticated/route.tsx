import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { createFileRoute } from '@tanstack/react-router'
import {
  currentSession,
  logout,
  panelRequest,
  sessionSchema,
  type PanelSession,
} from '@/stores/auth-store'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { AuthenticatedLayout } from '@/components/layout/authenticated-layout'
import { OtpSettings } from '@/features/auth/otp-settings'
import { SignIn } from '@/features/auth/sign-in'

export const Route = createFileRoute('/_authenticated')({
  component: SessionGate,
})

function SessionGate() {
  const session = useQuery({
    queryKey: ['panel-session'],
    queryFn: currentSession,
    staleTime: 0,
    retry: false,
  })
  if (session.isError)
    return (
      <main className='grid min-h-svh place-items-center'>
        <Button onClick={() => session.refetch()}>
          تلاش دوباره برای بررسی نشست
        </Button>
      </main>
    )
  if (session.isPending)
    return (
      <p role='status' className='p-8'>
        در حال بررسی نشست…
      </p>
    )
  if (!session.data) return <SignIn />
  return (
    <>
      <SessionBar
        key={session.data.support_id ?? session.data.actor_id}
        session={session.data}
      />
      <AuthenticatedLayout />
    </>
  )
}

function SessionBar({ session }: { session: PanelSession }) {
  const [failed, setFailed] = useState(false)
  const [busy, setBusy] = useState(false)
  const [settings, setSettings] = useState(false)
  const config = useQuery({
    queryKey: ['otp-settings', session.actor_id],
    queryFn: () => panelRequest('settings/otp'),
    enabled: settings && session.can_configure,
    retry: false,
    gcTime: 0,
  })
  const support = session.support_id
  async function change(path: string, method: string, data?: object) {
    setBusy(true)
    try {
      sessionSchema.parse(
        await panelRequest(
          path,
          method,
          session.csrf,
          data,
          support ?? undefined
        )
      )
      window.location.replace('/')
    } catch {
      setFailed(true)
      setBusy(false)
    }
  }
  return (
    <header className='bg-muted sticky top-0 z-50 flex flex-wrap items-center justify-center gap-3 border-b p-3 text-sm'>
      {support ? (
        <>
          <strong role='status'>
            حالت پشتیبانی مدیر برای حساب{' '}
            <bdi className='break-all'>{session.account_id}</bdi>
          </strong>
          <Button
            size='sm'
            disabled={busy}
            onClick={() => change('support', 'DELETE')}
          >
            پایان پشتیبانی
          </Button>
        </>
      ) : (
        session.role === 'admin' && (
          <form
            className='flex flex-wrap gap-2'
            onSubmit={(event) => {
              event.preventDefault()
              const fields = new FormData(event.currentTarget)
              const target = String(fields.get('account'))
              if (!/^[a-f0-9-]{36}$/i.test(target)) return setFailed(true)
              void change('accounts/' + target + '/support', 'POST', {
                reason: fields.get('reason'),
              })
            }}
          >
            <Input
              className='w-48'
              name='account'
              aria-label='شناسه حساب'
              placeholder='شناسه حساب'
              required
            />
            <Input
              className='w-48'
              name='reason'
              aria-label='دلیل پشتیبانی'
              placeholder='دلیل پشتیبانی'
              required
              maxLength={160}
            />
            <Button disabled={busy} size='sm'>
              ورود به پنل کاربر
            </Button>
          </form>
        )
      )}
      <Button
        size='sm'
        variant='outline'
        onClick={() => logout().catch(() => setFailed(true))}
      >
        خروج از حساب
      </Button>
      {session.can_configure && (
        <Button
          variant='outline'
          size='sm'
          onClick={() => setSettings(!settings)}
        >
          {settings ? 'بستن تنظیمات' : 'تنظیمات پیامک ورود'}
        </Button>
      )}
      {settings && session.can_configure && (
        <div className='bg-background max-h-[75svh] w-full max-w-md overflow-y-auto rounded-xl border p-5'>
          {config.isPending ? (
            'در حال دریافت…'
          ) : config.isError ? (
            'دریافت تنظیمات ممکن نیست'
          ) : (
            <OtpSettings initial={config.data} csrf={session.csrf} />
          )}
        </div>
      )}
      {failed && (
        <span role='alert'>
          درخواست انجام نشد. دسترسی و وضعیت نشست را بررسی کنید.
        </span>
      )}
    </header>
  )
}
