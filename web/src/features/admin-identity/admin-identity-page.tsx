import { useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { RefreshCw } from 'lucide-react'
import { panelRequest, type PanelSession } from '@/stores/auth-store'
import { identityReviewQueueSchema } from '@/stores/p3-api'
import { usePanelSession } from '@/features/auth/session-context'
import { ForbiddenCard } from '@/features/p3/forbidden-card'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { Header } from '@/components/layout/header'
import { Main } from '@/components/layout/main'
import { ThemeSwitch } from '@/components/theme-switch'
import {
  canReviewIdentity,
  errorStatus,
  identityDecisionResultMessage,
  identityStatusLabel,
} from '@/shared/p3'
import { ReviewItemCard } from './review-item-card'

const REVIEW_STATUSES = [
  'submitted',
  'incomplete',
  'approved',
  'rejected',
] as const

type ReviewStatus = (typeof REVIEW_STATUSES)[number]

function reviewsErrorMessage(status: string): string {
  if (status === '403')
    return 'مجوز «بررسی احراز هویت» برای این نشست فعال نیست یا نشست پشتیبانی اجازهٔ این عملیات را ندارد.'
  if (status === '422')
    return 'وضعیت انتخاب‌شده برای فیلتر معتبر نیست؛ دوباره تلاش کنید.'
  if (status === '419')
    return 'نشست منقضی شده است. صفحه را تازه کنید و دوباره تلاش کنید.'
  return 'دریافت صف بررسی احراز هویت ممکن نشد. اتصال به سرور را بررسی کنید.'
}

function AdminIdentityContent({ session }: { session: PanelSession }) {
  const queryClient = useQueryClient()
  const [status, setStatus] = useState<ReviewStatus>('submitted')
  const [notice, setNotice] = useState('')

  const reviews = useQuery({
    queryKey: [
      'p3-admin-identity-reviews',
      session.actor_id,
      session.support_id,
      status,
    ],
    queryFn: async ({ signal }) =>
      identityReviewQueueSchema.parse(
        await panelRequest(
          `admin/identity/reviews?status=${status}`,
          'GET',
          undefined,
          undefined,
          undefined,
          signal
        )
      ),
    retry: false,
    gcTime: 0,
    staleTime: 0,
  })

  const items = reviews.data?.items ?? []

  function refreshList() {
    void queryClient.invalidateQueries({
      queryKey: ['p3-admin-identity-reviews'],
    })
  }

  return (
    <>
      <Header>
        <div className='ms-auto'>
          <ThemeSwitch />
        </div>
      </Header>
      <Main className='grid min-w-0 gap-5'>
        <div className='grid gap-2'>
          <h1 className='text-2xl font-bold tracking-tight'>
            بررسی احراز هویت
          </h1>
          <p className='text-muted-foreground text-sm leading-6'>
            پرونده‌های ارسال‌شده را بررسی کنید، مدارک را دریافت کنید و دربارهٔ
            تأیید یا رد تصمیم بگیرید. اطلاعات این صفحه محرمانه است و نباید در
            گزارش‌ها یا پیام‌ها بازنشر شود.
          </p>
        </div>

        <div
          className='flex min-w-0 flex-wrap items-center gap-2'
          role='group'
          aria-label='فیلتر وضعیت پرونده‌های احراز هویت'
        >
          {REVIEW_STATUSES.map((value) => (
            <Button
              key={value}
              type='button'
              size='sm'
              variant={status === value ? 'default' : 'outline'}
              aria-pressed={status === value}
              data-status={value}
              onClick={() => {
                setStatus(value)
                setNotice('')
              }}
            >
              {identityStatusLabel(value)}
            </Button>
          ))}
          <Button
            type='button'
            size='sm'
            variant='outline'
            disabled={reviews.isFetching}
            onClick={() => void reviews.refetch()}
          >
            <RefreshCw
              aria-hidden='true'
              className={
                reviews.isFetching
                  ? 'size-4 motion-safe:animate-spin'
                  : 'size-4'
              }
            />
            به‌روزرسانی
          </Button>
        </div>

        {notice && (
          <Alert
            role='status'
            data-testid='decision-result'
            className='max-w-3xl'
          >
            <AlertDescription>{notice}</AlertDescription>
          </Alert>
        )}

        {reviews.isPending && (
          <Card>
            <CardContent className='p-4'>
              <p role='status' className='text-muted-foreground text-sm'>
                در حال دریافت صف بررسی…
              </p>
            </CardContent>
          </Card>
        )}

        {reviews.isError && (
          <Card role='alert' className='max-w-xl'>
            <CardHeader>
              <CardTitle>دریافت صف بررسی ممکن نشد</CardTitle>
              <CardDescription className='leading-6'>
                {reviewsErrorMessage(errorStatus(reviews.error))}
              </CardDescription>
            </CardHeader>
            <CardContent>
              <Button type='button' onClick={() => void reviews.refetch()}>
                تلاش دوباره
              </Button>
            </CardContent>
          </Card>
        )}

        {reviews.data && items.length === 0 && (
          <Card role='status' data-testid='identity-review-empty' className='max-w-xl'>
            <CardHeader>
              <CardTitle>پرونده‌ای برای نمایش نیست</CardTitle>
              <CardDescription className='leading-6'>
                در وضعیت «{identityStatusLabel(status)}» هیچ پرونده‌ای وجود ندارد.
              </CardDescription>
            </CardHeader>
          </Card>
        )}

        {reviews.data && items.length > 0 && (
          <div className='grid min-w-0 gap-4' data-testid='identity-review-list'>
            <p role='status' className='text-muted-foreground text-sm'>
              {items.length} پرونده در وضعیت «{identityStatusLabel(status)}»
            </p>
            {items.map((item) => (
              <ReviewItemCard
                key={item.account_id}
                item={item}
                csrf={session.csrf}
                onDecided={(_accountId, decision, result) => {
                  setNotice(identityDecisionResultMessage(decision, result))
                  refreshList()
                }}
                onStale={() => {
                  setNotice(
                    'وضعیت صف تازه شد؛ این پرونده دیگر در انتظار بررسی نیست.'
                  )
                  refreshList()
                }}
              />
            ))}
          </div>
        )}
      </Main>
    </>
  )
}

export function AdminIdentityPage() {
  const session = usePanelSession()
  const allowed = canReviewIdentity(session)

  return (
    <>
      <Header>
        <div className='ms-auto'>
          <ThemeSwitch />
        </div>
      </Header>
      <Main>
        {!allowed ? (
          <ForbiddenCard
            title='دسترسی به بررسی احراز هویت مجاز نیست'
            description='این صفحه فقط برای مدیر دارای مجوز «بررسی احراز هویت» و بدون نشست پشتیبانی قابل استفاده است.'
          />
        ) : (
          <AdminIdentityContent
            key={`${session.actor_id}:${session.support_id ?? ''}:${session.admin_permissions.join(',')}`}
            session={session}
          />
        )}
      </Main>
    </>
  )
}
