import { useEffect } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { createFileRoute } from '@tanstack/react-router'
import { currentSession } from '@/stores/auth-store'
import { subscribeSession } from '@/stores/session-sync'
import { Button } from '@/components/ui/button'
import { AuthenticatedLayout } from '@/components/layout/authenticated-layout'
import { PanelSessionProvider } from '@/features/auth/session-context'
import { SignIn } from '@/features/auth/sign-in'

export const Route = createFileRoute('/_authenticated')({
  component: SessionGate,
})

function SessionGate() {
  const queryClient = useQueryClient()
  const session = useQuery({
    queryKey: ['panel-session'],
    queryFn: ({ signal }) => currentSession(signal),
    staleTime: 0,
    gcTime: 0,
    retry: false,
    refetchOnWindowFocus: true,
    refetchOnReconnect: true,
  })

  useEffect(() => {
    const unsubscribe = subscribeSession((event) => {
      queryClient.clear()
      if (event.type === 'logout') {
        window.location.replace('/')
      } else {
        window.location.reload()
      }
    })
    const onPageShow = (event: PageTransitionEvent) => {
      if (event.persisted) {
        queryClient.clear()
        window.location.reload()
      }
    }
    window.addEventListener('pageshow', onPageShow)
    return () => {
      unsubscribe()
      window.removeEventListener('pageshow', onPageShow)
    }
  }, [queryClient])

  if (session.isError)
    return (
      <main className='grid min-h-svh place-items-center p-6'>
        <div className='grid max-w-sm gap-3 text-center'>
          <p role='alert'>دریافت وضعیت نشست ممکن نشد.</p>
          <Button onClick={() => session.refetch()}>تلاش دوباره</Button>
        </div>
      </main>
    )
  if (session.isPending)
    return (
      <main className='grid min-h-svh place-items-center p-6'>
        <p role='status'>در حال بررسی نشست…</p>
      </main>
    )
  if (!session.data) return <SignIn />
  return (
    <PanelSessionProvider session={session.data}>
      <AuthenticatedLayout session={session.data} />
    </PanelSessionProvider>
  )
}
