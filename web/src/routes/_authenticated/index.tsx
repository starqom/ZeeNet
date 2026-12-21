import { useQuery } from '@tanstack/react-query'
import { createFileRoute } from '@tanstack/react-router'
import {
  currentSession,
  panelRequest,
  type PanelSession,
} from '@/stores/auth-store'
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
  const session = useQuery({
    queryKey: ['panel-session'],
    queryFn: currentSession,
    refetchOnMount: false,
  })
  if (!session.data) return null
  if (session.data.diagnostics && !session.data.account_id) return <Dashboard />
  return (
    <AccountOverview
      key={session.data.support_id ?? session.data.actor_id}
      session={session.data}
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
    queryFn: () =>
      panelRequest(
        'accounts/' + session.account_id,
        'GET',
        undefined,
        undefined,
        session.support_id ?? undefined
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
                <Button onClick={() => window.location.reload()}>
                  بررسی دوبارهٔ دسترسی
                </Button>
              ) : account.isPending ? (
                'در حال دریافت حساب…'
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
                    برای تغییر خط فرستنده، الگو یا توکن از «تنظیمات پیامک ورود»
                    استفاده کنید.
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
