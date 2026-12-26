import { useState } from 'react'
import {
  AlertTriangle,
  CheckCircle2,
  Download,
  FileText,
} from 'lucide-react'
import { panelRequest, savePanelFile } from '@/stores/auth-store'
import {
  identityDecisionResultSchema,
  type IdentityDecisionResult,
  type IdentityDocument,
  type IdentityReviewItem,
} from '@/stores/p3-api'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { Textarea } from '@/components/ui/textarea'
import { Label } from '@/components/ui/label'
import { formatTehranDateTime } from '@/shared/jalali'
import {
  documentKindLabel,
  errorStatus,
  formatBytes,
  identityStatusLabel,
} from '@/shared/p3'

function decisionErrorMessage(status: string): string {
  if (status === '409')
    return 'این پرونده دیگر در وضعیت «در انتظار بررسی» نیست؛ فهرست تازه می‌شود.'
  if (status === '404')
    return 'پرونده یا سند پیدا نشد؛ ممکن است حساب حذف شده باشد.'
  if (status === '422')
    return 'اطلاعات تصمیم معتبر نیست؛ برای رد پرونده دلیل غیرخالی و حداکثر ۵۰۰ نویسه وارد کنید.'
  if (status === '403')
    return 'مجوز «بررسی احراز هویت» برای این نشست فعال نیست.'
  if (status === '419')
    return 'نشست منقضی شده است. صفحه را تازه کنید و دوباره تلاش کنید.'
  return 'ثبت تصمیم انجام نشد. اتصال به سرور را بررسی کنید و دوباره تلاش کنید.'
}

function IdentityDocumentRow({
  document,
  admin = false,
}: {
  document: IdentityDocument
  admin?: boolean
}) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const path = admin
    ? `admin/identity/documents/${document.id}`
    : `identity/documents/${document.id}`

  async function download() {
    if (busy) return
    setBusy(true)
    setError('')
    setNotice('')
    try {
      await savePanelFile(path, document.original_name)
      setNotice('دریافت سند آغاز شد.')
    } catch (err) {
      const status = errorStatus(err)
      setError(
        status === '404'
          ? 'فایل سند پیدا نشد.'
          : status === '403'
            ? 'دسترسی به این سند مجاز نیست.'
            : 'دریافت سند ممکن نشد. دوباره تلاش کنید.'
      )
    } finally {
      setBusy(false)
    }
  }

  return (
    <li
      className='grid gap-2 rounded-lg border p-3 text-sm'
      data-testid='identity-document-row'
      data-kind={document.kind}
    >
      <div className='flex flex-wrap items-start justify-between gap-2'>
        <div className='grid gap-1'>
          <span className='flex items-center gap-2 font-medium'>
            <FileText aria-hidden='true' className='size-4' />
            {documentKindLabel(document.kind)}
          </span>
          <span className='text-muted-foreground text-xs'>
            <bdi dir='ltr' className='font-mono break-all'>
              {document.original_name}
            </bdi>
          </span>
          <span className='text-muted-foreground text-xs'>
            {document.mime} — {formatBytes(document.size)}
            {document.uploaded_at
              ? ` — ${formatTehranDateTime(document.uploaded_at, true)}`
              : ''}
          </span>
        </div>
        <Button
          type='button'
          size='sm'
          variant='outline'
          disabled={busy}
          aria-label={`دریافت ${documentKindLabel(document.kind)}`}
          onClick={() => void download()}
        >
          <Download aria-hidden='true' className='size-4' />
          {busy ? 'در حال دریافت…' : 'دریافت سند'}
        </Button>
      </div>
      {error && (
        <p role='alert' className='text-destructive text-xs leading-5'>
          {error}
        </p>
      )}
      {notice && (
        <p
          role='status'
          className='text-xs leading-5 text-emerald-700 dark:text-emerald-400'
        >
          {notice}
        </p>
      )}
    </li>
  )
}

export type ReviewItemCardProps = {
  item: IdentityReviewItem
  csrf: string
  onDecided: (
    accountId: string,
    decision: 'approve' | 'reject',
    result: IdentityDecisionResult
  ) => void
  onStale?: () => void
}

export function ReviewItemCard({
  item,
  csrf,
  onDecided,
  onStale,
}: ReviewItemCardProps) {
  const [reason, setReason] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function decide(decision: 'approve' | 'reject') {
    if (busy) return
    setError('')
    const trimmedReason = reason.trim()
    if (decision === 'reject') {
      if (!trimmedReason) {
        setError('برای رد پرونده، وارد کردن دلیل الزامی است.')
        return
      }
      if (trimmedReason.length > 500) {
        setError('دلیل رد پرونده حداکثر ۵۰۰ نویسه است.')
        return
      }
    }
    setBusy(true)
    try {
      const payload =
        decision === 'reject'
          ? { decision, reason: trimmedReason }
          : { decision }
      const result = identityDecisionResultSchema.parse(
        await panelRequest(
          `admin/identity/reviews/${item.account_id}/decision`,
          'POST',
          csrf,
          payload
        )
      )
      setReason('')
      onDecided(item.account_id, decision, result)
    } catch (err) {
      const status = errorStatus(err)
      setError(decisionErrorMessage(status))
      if (status === '409' || status === '404') onStale?.()
    } finally {
      setBusy(false)
    }
  }

  const submitted = item.status === 'submitted'
  const documentErrors = item.documents.length === 0

  return (
    <Card
      data-testid='identity-review-item'
      data-account-id={item.account_id}
      data-status={item.status}
      className='min-w-0'
    >
      <CardHeader className='gap-2'>
        <div className='flex flex-wrap items-start justify-between gap-2'>
          <div className='grid gap-1'>
            <CardTitle className='text-base'>
              {[item.first_name, item.family_name]
                .filter((value): value is string => Boolean(value))
                .join(' ') || 'بدون نام'}
            </CardTitle>
            <p className='text-muted-foreground text-xs'>
              شناسهٔ حساب:{' '}
              <bdi dir='ltr' className='font-mono break-all'>
                {item.account_id}
              </bdi>
            </p>
          </div>
          <div className='flex flex-wrap items-center gap-2'>
            <Badge variant='outline'>{identityStatusLabel(item.status)}</Badge>
            <Badge
              variant={item.mobile_verified ? 'secondary' : 'destructive'}
            >
              {item.mobile_verified ? 'موبایل تأییدشده' : 'موبایل تأیید نشده'}
            </Badge>
          </div>
        </div>
      </CardHeader>
      <CardContent className='grid min-w-0 gap-4'>
        <dl className='grid gap-3 text-sm sm:grid-cols-2'>
          <div>
            <dt className='text-muted-foreground'>نام</dt>
            <dd>{item.first_name || '—'}</dd>
          </div>
          <div>
            <dt className='text-muted-foreground'>نام خانوادگی</dt>
            <dd>{item.family_name || '—'}</dd>
          </div>
          <div>
            <dt className='text-muted-foreground'>کد ملی</dt>
            <dd>
              <bdi dir='ltr' className='font-mono'>
                {item.national_id || '—'}
              </bdi>
            </dd>
          </div>
          <div>
            <dt className='text-muted-foreground'>شماره شناسنامه</dt>
            <dd>
              <bdi dir='ltr' className='font-mono'>
                {item.birth_certificate_number || '—'}
              </bdi>
            </dd>
          </div>
          <div>
            <dt className='text-muted-foreground'>تاریخ تولد</dt>
            <dd>
              <bdi dir='ltr' className='font-mono'>
                {item.birth_date || '—'}
              </bdi>
            </dd>
          </div>
          <div>
            <dt className='text-muted-foreground'>شماره کارت (پوشیده)</dt>
            <dd>
              <bdi dir='ltr' className='font-mono'>
                {item.bank_card_masked || '—'}
              </bdi>
            </dd>
          </div>
          <div className='sm:col-span-2'>
            <dt className='text-muted-foreground'>نشانی</dt>
            <dd className='leading-6'>{item.address || '—'}</dd>
          </div>
          {item.submitted_at && (
            <div>
              <dt className='text-muted-foreground'>زمان ارسال</dt>
              <dd>{formatTehranDateTime(item.submitted_at, true)}</dd>
            </div>
          )}
          {item.reviewed_at && (
            <div>
              <dt className='text-muted-foreground'>زمان بررسی</dt>
              <dd>{formatTehranDateTime(item.reviewed_at, true)}</dd>
            </div>
          )}
          {item.rejection_reason && (
            <div className='sm:col-span-2'>
              <dt className='text-muted-foreground'>دلیل رد</dt>
              <dd className='leading-6'>{item.rejection_reason}</dd>
            </div>
          )}
        </dl>

        <section className='grid gap-2' aria-label='مدارک هویتی'>
          <h3 className='text-sm font-semibold'>مدارک بارگذاری‌شده</h3>
          {documentErrors ? (
            <p className='text-muted-foreground text-sm'>
              برای این پرونده مدرکی بارگذاری نشده است.
            </p>
          ) : (
            <ul className='grid gap-2'>
              {item.documents.map((document) => (
                <IdentityDocumentRow
                  key={document.id}
                  document={document}
                  admin
                />
              ))}
            </ul>
          )}
        </section>

        {submitted && (
          <div className='grid gap-3 rounded-lg border p-3'>
            <div className='grid gap-1'>
              <Label htmlFor={`rejection-reason-${item.account_id}`}>
                دلیل رد (فقط هنگام رد پرونده الزامی است)
              </Label>
              <Textarea
                id={`rejection-reason-${item.account_id}`}
                name='reason'
                maxLength={500}
                rows={2}
                value={reason}
                disabled={busy}
                placeholder='مثلاً: تصویر کارت ملی ناخوانا است.'
                onChange={(event) => setReason(event.target.value)}
              />
              <p className='text-muted-foreground text-xs'>
                حداکثر ۵۰۰ نویسه؛ دلیل برای مشتری نمایش داده می‌شود.
              </p>
            </div>
            <div className='flex flex-wrap gap-2'>
              <Button
                type='button'
                size='sm'
                data-testid={`approve-${item.account_id}`}
                disabled={busy}
                onClick={() => void decide('approve')}
              >
                <CheckCircle2 aria-hidden='true' className='size-4' />
                {busy ? 'در حال ثبت…' : 'تأیید پرونده'}
              </Button>
              <Button
                type='button'
                size='sm'
                variant='destructive'
                data-testid={`reject-${item.account_id}`}
                disabled={busy}
                onClick={() => void decide('reject')}
              >
                <AlertTriangle aria-hidden='true' className='size-4' />
                رد پرونده
              </Button>
            </div>
            {error && (
              <p role='alert' className='text-destructive text-sm leading-6'>
                {error}
              </p>
            )}
          </div>
        )}
      </CardContent>
    </Card>
  )
}
