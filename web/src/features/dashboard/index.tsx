import { z } from 'zod'
import { useQuery } from '@tanstack/react-query'
import { Activity, Database, RefreshCw, Server, Timer } from 'lucide-react'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { ConfigDrawer } from '@/components/config-drawer'
import { Header } from '@/components/layout/header'
import { Main } from '@/components/layout/main'
import { Search } from '@/components/search'
import { ThemeSwitch } from '@/components/theme-switch'
import { Overview } from './components/overview'

const checks = z.object({
  observed_at: z.iso.datetime(),
  postgres: z.boolean(),
  redis: z.boolean(),
})
const dashboard = checks.extend({
  revision: z.string().min(1),
  observations: z
    .array(checks.extend({ latency_ms: z.int().nonnegative() }))
    .max(24),
})
type Snapshot = z.infer<typeof dashboard>
const digits = new Intl.NumberFormat('fa-IR', { maximumFractionDigits: 1 })
const clock = new Intl.DateTimeFormat('fa-IR-u-ca-persian', {
  timeZone: 'Asia/Tehran',
  timeStyle: 'short',
  hourCycle: 'h23',
})
const calendar = new Intl.DateTimeFormat('fa-IR-u-ca-persian', {
  timeZone: 'Asia/Tehran',
  dateStyle: 'medium',
  timeStyle: 'short',
  hourCycle: 'h23',
})

function History({ rows }: { rows: Snapshot['observations'] }) {
  return (
    <Table aria-label='تاریخچهٔ سنجش اتصال به وقت تهران'>
      <TableHeader>
        <TableRow>
          <TableHead scope='col'>زمان</TableHead>
          <TableHead scope='col'>وضعیت</TableHead>
          <TableHead scope='col'>میلی‌ثانیه</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {rows.map((row) => (
          <TableRow key={row.observed_at}>
            <TableCell>
              <time
                dateTime={row.observed_at}
                title={calendar.format(new Date(row.observed_at))}
              >
                {clock.format(new Date(row.observed_at))}
              </time>
            </TableCell>
            <TableCell className='whitespace-normal'>
              {!row.postgres
                ? 'قطع پایگاه داده'
                : row.redis
                  ? 'متصل'
                  : 'قطع ردیس'}
            </TableCell>
            <TableCell>{digits.format(row.latency_ms)}</TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  )
}

function DashboardContent({ data }: { data: Snapshot }) {
  const rows = data.observations
  const stats = [
    {
      title: 'پایگاه داده',
      icon: Database,
      value: data.postgres ? 'متصل' : 'قطع',
      detail: 'PostgreSQL',
    },
    {
      title: 'حافظهٔ موقت',
      icon: Server,
      value: data.redis ? 'متصل' : 'قطع',
      detail: 'Redis',
    },
    {
      title: 'سنجش‌های ثبت‌شده',
      icon: Activity,
      value: digits.format(rows.length),
      detail: 'حداکثر ۲۴ سنجش اخیر',
    },
    {
      title: 'میانگین زمان پاسخ',
      icon: Timer,
      value: rows.length
        ? digits.format(
            rows.reduce((sum, item) => sum + item.latency_ms, 0) / rows.length
          )
        : '—',
      detail: 'میلی‌ثانیه',
    },
  ]
  return (
    <div data-api-state='ready' className='space-y-4'>
      <div className='text-muted-foreground flex flex-wrap items-center justify-between gap-2 text-sm'>
        <span role='status'>
          {data.redis && data.postgres
            ? 'ارتباط با سرور برقرار است'
            : 'اختلال در اتصال سرویس‌ها'}
          {' · '}
          <time dateTime={data.observed_at}>
            {calendar.format(new Date(data.observed_at))}
          </time>
          {' به وقت تهران'}
        </span>
        <span>
          نسخهٔ محلی{' '}
          <bdi dir='ltr' title={data.revision}>
            {data.revision === 'unknown'
              ? 'نامشخص'
              : data.revision.split('-')[0].slice(0, 12)}
          </bdi>
          {data.revision.endsWith('-modified') && ' (تغییریافته)'}
        </span>
      </div>
      <Tabs defaultValue='overview' className='space-y-4'>
        <div className='w-full overflow-x-auto pb-2'>
          <TabsList aria-label='گزارش اتصال'>
            <TabsTrigger value='overview'>نمای کلی</TabsTrigger>
            <TabsTrigger value='history'>تاریخچهٔ سنجش‌ها</TabsTrigger>
          </TabsList>
        </div>
        <TabsContent value='overview' className='space-y-4'>
          <div className='grid gap-4 sm:grid-cols-2 lg:grid-cols-4'>
            {stats.map(({ title, icon: Icon, value, detail }) => (
              <Card key={title}>
                <CardHeader className='flex flex-row items-center justify-between space-y-0 pb-2'>
                  <CardTitle className='text-sm font-medium'>{title}</CardTitle>
                  <Icon
                    aria-hidden='true'
                    className='text-muted-foreground h-4 w-4'
                  />
                </CardHeader>
                <CardContent>
                  <div className='text-2xl font-bold'>{value}</div>
                  <p className='text-muted-foreground text-xs'>{detail}</p>
                </CardContent>
              </Card>
            ))}
          </div>
          {rows.length > 0 && (
            <div className='grid grid-cols-1 gap-4 lg:grid-cols-7'>
              <Card className='col-span-1 min-w-0 lg:col-span-4'>
                <CardHeader>
                  <CardTitle>زمان پاسخ سرویس‌ها</CardTitle>
                  <CardDescription>
                    مدت بررسی اتصال بر حسب میلی‌ثانیه
                  </CardDescription>
                </CardHeader>
                <CardContent className='ps-2'>
                  <Overview
                    data={rows
                      .slice()
                      .reverse()
                      .map((row) => ({
                        name: clock.format(new Date(row.observed_at)),
                        total: row.latency_ms,
                      }))}
                  />
                </CardContent>
              </Card>
              <Card className='col-span-1 min-w-0 lg:col-span-3'>
                <CardHeader>
                  <CardTitle>آخرین سنجش‌ها</CardTitle>
                  <CardDescription>به‌ترتیب از جدیدترین سنجش</CardDescription>
                </CardHeader>
                <CardContent>
                  <History rows={rows.slice(0, 6)} />
                </CardContent>
              </Card>
            </div>
          )}
        </TabsContent>
        <TabsContent value='history'>
          {rows.length > 0 && (
            <Card>
              <CardHeader>
                <CardTitle>تاریخچهٔ سنجش‌ها</CardTitle>
                <CardDescription>
                  حداکثر ۲۴ سنجش از ۲۴ ساعت گذشته به وقت تهران
                </CardDescription>
              </CardHeader>
              <CardContent>
                <History rows={rows} />
              </CardContent>
            </Card>
          )}
        </TabsContent>
      </Tabs>
      {rows.length === 0 && (
        <Card role='status'>
          <CardHeader>
            <CardTitle>هنوز سنجشی ثبت نشده است</CardTitle>
            <CardDescription>
              پس از نخستین سنجش، نمودار و تاریخچه اینجا نمایش داده می‌شوند.
            </CardDescription>
          </CardHeader>
        </Card>
      )}
    </div>
  )
}

export function Dashboard() {
  const query = useQuery({
    queryKey: ['dashboard', 'readiness'],
    queryFn: async ({ signal }) => {
      const response = await fetch('/api/v1/dashboard', {
        headers: { Accept: 'application/json' },
        cache: 'no-store',
        signal: AbortSignal.any([signal, AbortSignal.timeout(30000)]),
      })
      if (!response.ok) throw new Error('Dashboard unavailable')
      return dashboard.parse(await response.json())
    },
    retry: false,
    refetchInterval: 60_000,
    networkMode: 'always',
  })
  return (
    <>
      <Header>
        <div className='ms-auto flex min-w-0 items-center space-x-4'>
          <Search />
          <ThemeSwitch />
          <ConfigDrawer />
        </div>
      </Header>
      <Main>
        <div className='mb-2 flex flex-wrap items-center justify-between gap-2'>
          <h1 className='text-2xl font-bold tracking-tight'>داشبورد</h1>
          <Button
            type='button'
            disabled={query.isFetching}
            onClick={() => void query.refetch()}
          >
            <RefreshCw
              aria-hidden='true'
              className={query.isFetching ? 'motion-safe:animate-spin' : ''}
            />
            {query.isError ? 'تلاش دوباره' : 'به‌روزرسانی'}
          </Button>
        </div>
        {query.isPending ? (
          <p role='status' data-api-state='loading'>
            در حال دریافت وضعیت سرویس‌ها…
          </p>
        ) : query.isError ? (
          <Card role='alert' data-api-state='error'>
            <CardHeader>
              <CardTitle>دریافت وضعیت سرویس‌ها ممکن نشد</CardTitle>
              <CardDescription>
                اتصال به سرور را بررسی کنید و دوباره تلاش کنید.
              </CardDescription>
            </CardHeader>
          </Card>
        ) : (
          <DashboardContent data={query.data} />
        )}
      </Main>
    </>
  )
}
