import { useQuery } from '@tanstack/react-query'
import { createFileRoute } from '@tanstack/react-router'
import { panelRequest, type PanelSession } from '@/stores/auth-store'
import { usePanelSession } from '@/features/auth/session-context'
import { Button } from '@/components/ui/button'
import { Card, CardHeader, CardTitle, CardContent } from '@/components/ui/card'
import { Header } from '@/components/layout/header'
import { Main } from '@/components/layout/main'
import { ThemeSwitch } from '@/components/theme-switch'
import { Dashboard } from '@/features/dashboard'

export const Route = createFileRoute('/_authenticated/')({
  component: PanelHome,
})

function PanelHome() {
  const session = usePanelSession()
  if (session.diagnostics && !session.account_id) return <Dashboard />
  return (
    <AccountOverview
      key={session.support_id ?? session.actor_id}
      session={session}
    />
  )
}

function AccountOverview({ session }: { session: PanelSession }) {
  const account = useQuery({
    queryKey: [
      'account',
      session.actor_id,
      session.account_id,
      session.support_id,
    ],
    enabled: Boolean(session.account_id),
    queryFn: ({ signal }) =>
      panelRequest(
        'accounts/' + session.account_id,
        'GET',
        undefined,
        undefined,
        session.support_id ?? undefined,
        signal
      ),
    retry: false,
    gcTime: 0,
    staleTime: 0,
  })
  return (
    <>
      <Header>
        <div className='ms-auto'>
          <ThemeSwitch />
        </div>
      </Header>
      <Main>
        <h1 className='mb-5 text-2xl font-bold'>
          داشبورد {session.account_id ? 'حساب' : 'مدیریت'}
        </h1>
        <Card className='max-w-xl'>
          <CardHeader>
            <CardTitle>
              {session.account_id ? 'اطلاعات حساب' : 'امنیت ورود'}
            </CardTitle>
          </CardHeader>
          <CardContent className='grid gap-3 text-sm leading-7'>
            {session.account_id ? (
              account.isError ? (
                <div className='grid gap-3'>
                  <p role='alert'>
                    دریافت اطلاعات این حساب ممکن نشد یا دسترسی به آن تغییر کرده
                    است.
                  </p>
                  <Button onClick={() => void account.refetch()}>
                    بررسی دوبارهٔ دسترسی
                  </Button>
                </div>
              ) : account.isPending ? (
                <p role='status'>در حال دریافت حساب…</p>
              ) : (
                <>
                  <p>شناسه حساب</p>
                  <bdi className='break-all'>{account.data.id}</bdi>
                  {account.data.created_at && (
                    <p>
                      تاریخ ایجاد حساب{' '}
                      {new Date(account.data.created_at).toLocaleDateString(
                        'fa-IR',
                        { timeZone: 'Asia/Tehran' }
                      )}
                    </p>
                  )}
                </>
              )
            ) : (
              <>
                <p>ورود دومرحله‌ای با رمز عبور و پیامک تأیید شد.</p>
                {session.can_configure && (
                  <p>
                    برای تغییر خط فرستنده، الگو یا توکن، از مسیر «مدیریت ←
                    تنظیمات ← پیامک ورود» استفاده کنید.
                  </p>
                )}
              </>
            )}
          </CardContent>
        </Card>
      </Main>
    </>
  )
}
