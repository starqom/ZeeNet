import { useEffect, useRef, useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import {
  Eye,
  RefreshCw,
  ShieldAlert,
  UserRoundCog,
  UsersRound,
} from 'lucide-react'
import {
  panelRequest,
  sessionSchema,
  supportTargetsSchema,
  type SupportTarget,
} from '@/stores/auth-store'
import { broadcastSession } from '@/stores/session-sync'
import { usePanelSession } from '@/features/auth/session-context'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from '@/components/ui/tooltip'
import { Header } from '@/components/layout/header'
import { Main } from '@/components/layout/main'
import { ThemeSwitch } from '@/components/theme-switch'
import { ConfirmDialog } from '@/components/confirm-dialog'

function listErrorMessage(error: unknown) {
  const status = error instanceof Error ? error.message : ''
  if (status === '403')
    return 'دسترسی به فهرست کاربران برای این نشست مجاز نیست.'
  if (status === '419')
    return 'نشست منقضی شده است. صفحه را تازه کنید و دوباره تلاش کنید.'
  if (status === '401')
    return 'نشست شما منقضی شده است. دوباره وارد شوید.'
  return 'ارتباط با سرور برقرار نشد یا دریافت فهرست کاربران ممکن نشد.'
}

function supportErrorMessage(error: unknown) {
  const status = error instanceof Error ? error.message : ''
  if (status === '422')
    return 'دلیل پشتیبانی معتبر نیست؛ متن غیرخالی و حداکثر ۱۶۰ نویسه وارد کنید.'
  if (status === '403' || status === '404')
    return 'ورود به پشتیبانی این حساب مجاز نیست یا حساب دیگر فعال نیست.'
  if (status === '419')
    return 'نشست منقضی شده است. صفحه را تازه کنید و دوباره تلاش کنید.'
  if (status === '429')
    return 'تعداد درخواست‌ها زیاد است. کمی بعد دوباره تلاش کنید.'
  return 'ورود به حالت پشتیبانی انجام نشد. اتصال به سرور را بررسی کنید و دوباره تلاش کنید.'
}

export function PanelUsersPage() {
  const session = usePanelSession()
  const queryClient = useQueryClient()
  const isAdmin = session.role === 'admin'
  const inSupport = Boolean(session.support_id)
  const allowed = isAdmin && !inSupport

  const [selected, setSelected] = useState<SupportTarget | null>(null)
  const [details, setDetails] = useState<SupportTarget | null>(null)
  const [reason, setReason] = useState('')
  const [busy, setBusy] = useState(false)
  const [dialogError, setDialogError] = useState('')
  const requestSeq = useRef(0)
  const controllerRef = useRef<AbortController | null>(null)
  const detailsTriggerRef = useRef<HTMLButtonElement>(null)
  const supportTriggerRef = useRef<HTMLButtonElement>(null)

  const targets = useQuery({
    queryKey: [
      'support-targets',
      session.actor_id,
      session.support_id,
      session.csrf,
    ],
    queryFn: async ({ signal }) =>
      supportTargetsSchema.parse(
        await panelRequest(
          'admin/support-targets',
          'GET',
          undefined,
          undefined,
          undefined,
          signal
        )
      ).targets,
    enabled: allowed,
    retry: false,
    gcTime: 0,
    staleTime: 0,
  })

  useEffect(
    () => () => {
      controllerRef.current?.abort()
    },
    []
  )

  function openSupport(target: SupportTarget) {
    requestSeq.current += 1
    controllerRef.current?.abort()
    controllerRef.current = null
    setSelected(target)
    setReason('')
    setDialogError('')
    setBusy(false)
  }

  function closeSupportDialog() {
    requestSeq.current += 1
    controllerRef.current?.abort()
    controllerRef.current = null
    setSelected(null)
    setReason('')
    setDialogError('')
    setBusy(false)
  }

  async function submitSupport() {
    if (!selected || busy) return
    const trimmed = reason.trim()
    if (trimmed === '') {
      setDialogError('وارد کردن دلیل پشتیبانی الزامی است.')
      return
    }
    if (trimmed.length > 160) {
      setDialogError('دلیل پشتیبانی حداکثر ۱۶۰ نویسه است.')
      return
    }
    setBusy(true)
    setDialogError('')
    const seq = ++requestSeq.current
    controllerRef.current?.abort()
    const controller = new AbortController()
    controllerRef.current = controller
    const targetId = selected.account_id
    try {
      const result = sessionSchema.parse(
        await panelRequest(
          `accounts/${targetId}/support`,
          'POST',
          session.csrf,
          { reason: trimmed },
          undefined,
          controller.signal
        )
      )
      if (controller.signal.aborted || seq !== requestSeq.current) return
      if (result.account_id !== targetId || !result.support_id) {
        setDialogError(
          'پاسخ سرور با حساب انتخاب‌شده مطابقت نداشت؛ عملیات متوقف شد.'
        )
        setBusy(false)
        return
      }
      try {
        sessionStorage.setItem('zeenet_support_return', '/users')
      } catch {
        // Storage can be unavailable; the banner falls back to /users.
      }
      queryClient.clear()
      broadcastSession({ type: 'session-change' })
      window.location.replace('/')
    } catch (error) {
      if (controller.signal.aborted || seq !== requestSeq.current) return
      setDialogError(supportErrorMessage(error))
      setBusy(false)
    }
  }

  return (
    <>
      <Header>
        <div className='ms-auto'>
          <ThemeSwitch />
        </div>
      </Header>
      <Main>
        <div className='mb-5 flex flex-wrap items-start justify-between gap-3'>
          <div className='grid gap-1'>
            <h1 className='text-2xl font-bold tracking-tight'>
              فهرست کاربران
            </h1>
            <p className='text-muted-foreground text-sm'>
              حساب‌های فعالی که مجوز بازبینی و پشتیبانی دارند.
            </p>
          </div>
          {allowed && (
            <Button
              type='button'
              variant='outline'
              disabled={targets.isFetching}
              onClick={() => void targets.refetch()}
            >
              <RefreshCw
                aria-hidden='true'
                className={targets.isFetching ? 'motion-safe:animate-spin' : ''}
              />
              به‌روزرسانی
            </Button>
          )}
        </div>

        {!isAdmin ? (
          <Card role='alert' className='max-w-xl'>
            <CardHeader>
              <CardTitle className='flex items-center gap-2'>
                <ShieldAlert aria-hidden='true' className='size-5' />
                دسترسی مجاز نیست
              </CardTitle>
              <CardDescription>
                فهرست کاربران و ورود به پنل آنان فقط برای مدیر دارای مجوز
                پشتیبانی قابل استفاده است.
              </CardDescription>
            </CardHeader>
          </Card>
        ) : inSupport ? (
          <Card role='status' className='max-w-xl'>
            <CardHeader>
              <CardTitle className='flex items-center gap-2'>
                <UsersRound aria-hidden='true' className='size-5' />
                حالت پشتیبانی فعال است
              </CardTitle>
              <CardDescription>
                برای مشاهدهٔ فهرست کاربران و ورود به حساب دیگر، ابتدا از نوار
                بالای صفحه «پایان پشتیبانی» را بزنید تا به همین فهرست بازگردید.
              </CardDescription>
            </CardHeader>
          </Card>
        ) : targets.isPending ? (
          <p role='status' className='text-muted-foreground text-sm'>
            در حال دریافت فهرست کاربران…
          </p>
        ) : targets.isError ? (
          <Card role='alert' className='max-w-xl'>
            <CardHeader>
              <CardTitle>دریافت فهرست کاربران ممکن نشد</CardTitle>
              <CardDescription>
                {listErrorMessage(targets.error)}
              </CardDescription>
            </CardHeader>
            <CardContent>
              <Button onClick={() => void targets.refetch()}>
                تلاش دوباره
              </Button>
            </CardContent>
          </Card>
        ) : targets.data.length === 0 ? (
          <Card role='status' className='max-w-xl'>
            <CardHeader>
              <CardTitle>کاربری برای نمایش وجود ندارد</CardTitle>
              <CardDescription>
                در حال حاضر هیچ حساب فعالی با مجوز کامل پشتیبانی برای شما ثبت
                نشده است.
              </CardDescription>
            </CardHeader>
          </Card>
        ) : (
          <Card>
            <CardContent className='p-0'>
              <div className='overflow-x-auto'>
                <Table
                  className='min-w-[560px]'
                  aria-label='فهرست کاربران دارای مجوز پشتیبانی'
                >
                  <TableHeader>
                    <TableRow>
                      <TableHead scope='col'>کاربر</TableHead>
                      <TableHead scope='col'>شناسهٔ ماسک‌شده</TableHead>
                      <TableHead scope='col'>عملیات</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {targets.data.map((target) => (
                      <TableRow key={target.account_id}>
                        <TableCell className='font-medium'>
                          {target.label}
                        </TableCell>
                        <TableCell>
                          <bdi dir='ltr' className='font-mono text-xs'>
                            {target.masked_id}
                          </bdi>
                        </TableCell>
                        <TableCell>
                          <div className='flex items-center gap-2'>
                            <Tooltip>
                              <TooltipTrigger asChild>
                                <Button
                                  type='button'
                                  size='icon'
                                  variant='outline'
                                  aria-label='مشاهده جزئیات کاربر'
                                  onClick={(event) => {
                                    detailsTriggerRef.current = event.currentTarget
                                    setDetails(target)
                                  }}
                                >
                                  <Eye aria-hidden='true' className='size-4' />
                                </Button>
                              </TooltipTrigger>
                              <TooltipContent>جزئیات کاربر</TooltipContent>
                            </Tooltip>
                            <Tooltip>
                              <TooltipTrigger asChild>
                                <Button
                                  type='button'
                                  size='icon'
                                  variant='outline'
                                  aria-label='ورود به پنل این کاربر'
                                  onClick={(event) => {
                                    supportTriggerRef.current = event.currentTarget
                                    openSupport(target)
                                  }}
                                >
                                  <UserRoundCog
                                    aria-hidden='true'
                                    className='size-4'
                                  />
                                </Button>
                              </TooltipTrigger>
                              <TooltipContent>
                                ورود به پنل این کاربر
                              </TooltipContent>
                            </Tooltip>
                          </div>
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </div>
            </CardContent>
          </Card>
        )}

        <Dialog
          open={Boolean(details)}
          onOpenChange={(open) => {
            if (!open) setDetails(null)
          }}
        >
          <DialogContent
            className='sm:max-w-md'
            onCloseAutoFocus={(event) => {
              event.preventDefault()
              detailsTriggerRef.current?.focus()
            }}
          >
            <DialogHeader>
              <DialogTitle>جزئیات کاربر</DialogTitle>
              <DialogDescription>
                این اطلاعات فقط از فهرست مجاز سرور خوانده شده و شامل دادهٔ
                خصوصی یا زمینهٔ ورود به حساب نیست.
              </DialogDescription>
            </DialogHeader>
            {details && (
              <dl className='grid gap-3 text-sm'>
                <div className='grid gap-1'>
                  <dt className='text-muted-foreground'>کاربر</dt>
                  <dd className='font-medium'>{details.label}</dd>
                </div>
                <div className='grid gap-1'>
                  <dt className='text-muted-foreground'>شناسهٔ ماسک‌شده</dt>
                  <dd>
                    <bdi dir='ltr' className='font-mono'>
                      {details.masked_id}
                    </bdi>
                  </dd>
                </div>
              </dl>
            )}
          </DialogContent>
        </Dialog>

        <ConfirmDialog
          open={Boolean(selected)}
          onOpenChange={(open) => {
            if (!open) closeSupportDialog()
          }}
          title='ورود به پنل این کاربر'
          desc={
            selected ? (
              <span className='grid gap-1'>
                <span>
                  ورود به حالت پشتیبانی برای{' '}
                  <strong>{selected.label}</strong>
                </span>
                <span>
                  شناسهٔ ماسک‌شده:{' '}
                  <bdi dir='ltr' className='font-mono'>
                    {selected.masked_id}
                  </bdi>
                </span>
                <span>
                  نشست مدیر حفظ می‌شود، اما تا پایان پشتیبانی دسترسی مدیریتی
                  محدود است.
                </span>
              </span>
            ) : (
              ''
            )
          }
          confirmText={
            busy ? 'در حال ورود به پشتیبانی…' : 'تأیید و ورود به پشتیبانی'
          }
          cancelBtnText='انصراف'
          disabled={busy}
          isLoading={busy}
          handleConfirm={() => void submitSupport()}
          returnFocusRef={supportTriggerRef}
          className='sm:max-w-lg'
        >
          <div className='grid gap-2'>
            <label htmlFor='support-reason' className='text-sm font-medium'>
              دلیل پشتیبانی
            </label>
            <textarea
              id='support-reason'
              name='reason'
              required
              maxLength={160}
              rows={3}
              disabled={busy}
              value={reason}
              onChange={(event) => {
                setReason(event.target.value)
                if (dialogError) setDialogError('')
              }}
              placeholder='مثلاً: بررسی درخواست پشتیبانی مشتری با شمارهٔ تیکت…'
              className='bg-background focus-visible:border-ring focus-visible:ring-ring/50 aria-invalid:ring-destructive/20 min-h-20 w-full rounded-md border px-3 py-2 text-sm outline-none focus-visible:ring-[3px] disabled:opacity-50'
            />
            <div className='text-muted-foreground flex items-center justify-between text-xs'>
              <span>دلیل برای ممیزی ذخیره می‌شود و باید غیرخالی باشد.</span>
              <span>{reason.length} از ۱۶۰</span>
            </div>
            {selected && (
              <p className='text-muted-foreground text-xs'>
                پر کردن شناسهٔ دستی لازم نیست؛ هدف از همین ردیف انتخاب شده است.
              </p>
            )}
            {dialogError && (
              <p role='alert' className='text-destructive text-sm'>
                {dialogError}
              </p>
            )}
          </div>
        </ConfirmDialog>
      </Main>
    </>
  )
}
