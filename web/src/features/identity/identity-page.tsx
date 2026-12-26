import { useRef, useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import {
  AlertTriangle,
  CheckCircle2,
  Download,
  FileText,
  RefreshCw,
  Send,
  Upload,
} from 'lucide-react'
import { Link } from '@tanstack/react-router'
import {
  panelRequest,
  panelUpload,
  savePanelFile,
} from '@/stores/auth-store'
import {
  identityDocumentSchema,
  identityProfileSchema,
  type IdentityDocument,
  type IdentityProfile,
} from '@/stores/p3-api'
import { usePanelSession } from '@/features/auth/session-context'
import { ForbiddenCard } from '@/features/p3/forbidden-card'
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Textarea } from '@/components/ui/textarea'
import { Header } from '@/components/layout/header'
import { Main } from '@/components/layout/main'
import { ThemeSwitch } from '@/components/theme-switch'
import { digitsOnly } from '@/shared/digits'
import { formatTehranDateTime } from '@/shared/jalali'
import {
  DOCUMENT_KIND_LABELS,
  documentKindLabel,
  errorStatus,
  formatBytes,
  identityReadiness,
  identityStatusLabel,
  type DocumentKind,
} from '@/shared/p3'

type ProfileForm = {
  first_name: string
  family_name: string
  national_id: string
  birth_certificate_number: string
  address: string
  birth_date: string
  bank_card: string
}

function formFromProfile(profile: IdentityProfile): ProfileForm {
  return {
    first_name: profile.first_name ?? '',
    family_name: profile.family_name ?? '',
    national_id: profile.national_id ?? '',
    birth_certificate_number: profile.birth_certificate_number ?? '',
    address: profile.address ?? '',
    birth_date: profile.birth_date ?? '',
    bank_card: '',
  }
}

function validDateOfBirth(value: string): boolean {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return false
  const parsed = new Date(`${value}T00:00:00Z`)
  if (Number.isNaN(parsed.getTime())) return false
  if (parsed.toISOString().slice(0, 10) !== value) return false
  const today = new Date()
  const latest = new Date(
    Date.UTC(today.getUTCFullYear() - 18, today.getUTCMonth(), today.getUTCDate())
  )
  return value >= '1900-01-01' && value <= latest.toISOString().slice(0, 10)
}

function buildUpdatePayload(
  form: ProfileForm
): { payload: Record<string, string> } | { error: string } {
  const payload: Record<string, string> = {}
  const firstName = form.first_name.trim()
  if (firstName.length > 100) return { error: 'نام حداکثر ۱۰۰ نویسه است.' }
  if (firstName) payload.first_name = firstName
  const familyName = form.family_name.trim()
  if (familyName.length > 100)
    return { error: 'نام خانوادگی حداکثر ۱۰۰ نویسه است.' }
  if (familyName) payload.family_name = familyName
  const address = form.address.trim()
  if (address.length > 500) return { error: 'نشانی حداکثر ۵۰۰ نویسه است.' }
  if (address) payload.address = address

  const nationalId = digitsOnly(form.national_id)
  if (nationalId) {
    if (!/^\d{10}$/.test(nationalId))
      return { error: 'کد ملی باید دقیقاً ۱۰ رقم باشد.' }
    payload.national_id = nationalId
  }
  const birthCertificate = digitsOnly(form.birth_certificate_number)
  if (birthCertificate) {
    if (!/^\d{6,10}$/.test(birthCertificate))
      return { error: 'شماره شناسنامه باید بین ۶ تا ۱۰ رقم باشد.' }
    payload.birth_certificate_number = birthCertificate
  }
  const bankCard = digitsOnly(form.bank_card)
  if (bankCard) {
    if (!/^\d{16}$/.test(bankCard))
      return { error: 'شماره کارت باید دقیقاً ۱۶ رقم باشد.' }
    payload.bank_card = bankCard
  }
  const birthDate = form.birth_date.trim()
  if (birthDate) {
    if (!validDateOfBirth(birthDate))
      return {
        error:
          'تاریخ تولد باید به شکل YYYY-MM-DD، معتبر و با سن حداقل ۱۸ سال باشد.',
      }
    payload.birth_date = birthDate
  }
  if (Object.keys(payload).length === 0)
    return { error: 'حداقل یک مورد از اطلاعات هویتی را وارد کنید.' }
  return { payload }
}

function saveErrorMessage(status: string): string {
  if (status === '409')
    return 'ذخیره ممکن نشد: پرونده در وضعیت «در انتظار بررسی» یا «تأییدشده» قفل است یا کد ملی برای حساب دیگری ثبت شده است.'
  if (status === '422')
    return 'اطلاعات واردشده با قوانین سرور سازگار نیست؛ مقادیر و طول فیلدها را بررسی کنید.'
  if (status === '419')
    return 'نشست منقضی شده است. صفحه را تازه کنید و دوباره تلاش کنید.'
  if (status === '403')
    return 'ویرایش اطلاعات هویتی فقط برای حساب مشتری مجاز است.'
  if (status === '401')
    return 'نشست شما معتبر نیست. دوباره وارد شوید.'
  return 'ذخیرهٔ اطلاعات هویتی ممکن نشد. اتصال به سرور را بررسی کنید.'
}

function uploadErrorMessage(status: string): string {
  if (status === '422')
    return 'فایل باید PDF، PNG یا JPEG معتبر و حداکثر ۵ مگابایت باشد.'
  if (status === '409')
    return 'پس از ارسال یا تأیید پرونده، تغییر مدرک ممکن نیست.'
  if (status === '419')
    return 'نشست منقضی شده است. صفحه را تازه کنید و دوباره تلاش کنید.'
  if (status === '403')
    return 'بارگذاری مدرک فقط برای حساب مشتری مجاز است.'
  return 'بارگذاری مدرک انجام نشد. دوباره تلاش کنید.'
}

function DocumentUploader({
  kind,
  disabled,
  csrf,
  onUploaded,
}: {
  kind: DocumentKind
  disabled: boolean
  csrf: string
  onUploaded: (document: IdentityDocument) => void
}) {
  const inputRef = useRef<HTMLInputElement>(null)
  const [file, setFile] = useState<File | null>(null)
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')

  async function upload(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy || disabled) return
    if (!file) {
      setError('ابتدا فایل مدرک را انتخاب کنید.')
      return
    }
    if (file.size > 5 * 1024 * 1024) {
      setError('حجم فایل باید حداکثر ۵ مگابایت باشد.')
      return
    }
    setBusy(true)
    setError('')
    setMessage('')
    try {
      const form = new FormData()
      form.append('kind', kind)
      form.append('file', file)
      const uploaded = identityDocumentSchema.parse(
        await panelUpload('identity/documents', form, csrf)
      )
      setMessage('مدرک با موفقیت بارگذاری شد.')
      setFile(null)
      if (inputRef.current) inputRef.current.value = ''
      onUploaded(uploaded)
    } catch (err) {
      setError(uploadErrorMessage(errorStatus(err)))
    } finally {
      setBusy(false)
    }
  }

  return (
    <form
      className='grid gap-3 rounded-lg border p-4'
      onSubmit={upload}
      data-testid={`document-upload-${kind}`}
    >
      <div className='flex items-center gap-2 text-sm font-medium'>
        <FileText aria-hidden='true' className='size-4' />
        {DOCUMENT_KIND_LABELS[kind]}
      </div>
      <Input
        ref={inputRef}
        type='file'
        name={`file_${kind}`}
        aria-label={`فایل ${DOCUMENT_KIND_LABELS[kind]}`}
        accept='.pdf,.png,.jpg,.jpeg,application/pdf,image/png,image/jpeg'
        disabled={disabled || busy}
        onChange={(event) => {
          setFile(event.target.files?.[0] ?? null)
          setError('')
          setMessage('')
        }}
      />
      <p className='text-muted-foreground text-xs'>
        PDF، PNG یا JPEG تا ۵ مگابایت؛ بارگذاری دوباره جایگزین مدرک قبلی همین
        نوع می‌شود.
      </p>
      {error && (
        <p role='alert' className='text-destructive text-sm leading-6'>
          {error}
        </p>
      )}
      {message && (
        <p role='status' className='text-sm text-emerald-700 dark:text-emerald-400'>
          {message}
        </p>
      )}
      <Button
        type='submit'
        variant='outline'
        size='sm'
        disabled={disabled || busy || !file}
      >
        <Upload aria-hidden='true' className='size-4' />
        {busy ? 'در حال بارگذاری…' : `بارگذاری ${DOCUMENT_KIND_LABELS[kind]}`}
      </Button>
    </form>
  )
}

function IdentityContent({
  profile,
  allowed,
  csrf,
  onProfileChange,
  onRefetch,
}: {
  profile: IdentityProfile
  allowed: boolean
  csrf: string
  onProfileChange: (profile: IdentityProfile) => void
  onRefetch: () => void
}) {
  const [draft, setDraft] = useState<ProfileForm | null>(null)
  const form = draft ?? formFromProfile(profile)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [submitError, setSubmitError] = useState('')
  const [submitNotice, setSubmitNotice] = useState('')
  const [downloadError, setDownloadError] = useState('')

  const locked = profile.status === 'submitted' || profile.status === 'approved'
  const readiness = identityReadiness(profile)

  function setField(field: keyof ProfileForm, value: string) {
    setDraft((previous) => ({
      ...(previous ?? formFromProfile(profile)),
      [field]: value,
    }))
    setError('')
    setNotice('')
  }

  async function saveProfile(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy || locked || !allowed) return
    setError('')
    setNotice('')
    const built = buildUpdatePayload(form)
    if ('error' in built) {
      setError(built.error)
      return
    }
    setBusy(true)
    try {
      const updated = identityProfileSchema.parse(
        await panelRequest('identity', 'PUT', csrf, built.payload)
      )
      onProfileChange(updated)
      setDraft(null)
      setNotice('اطلاعات هویتی ذخیره شد.')
    } catch (err) {
      setError(saveErrorMessage(errorStatus(err)))
    } finally {
      setBusy(false)
    }
  }

  async function submitProfile() {
    if (busy || locked || !allowed) return
    setBusy(true)
    setSubmitError('')
    setSubmitNotice('')
    try {
      const updated = identityProfileSchema.parse(
        await panelRequest('identity/submit', 'POST', csrf, {})
      )
      onProfileChange(updated)
      setSubmitNotice('پرونده برای بررسی کارشناس ارسال شد.')
    } catch (err) {
      const status = errorStatus(err)
      if (status === '409') {
        setSubmitError(
          'ارسال پرونده ممکن نیست: همهٔ اطلاعات هویتی، تأیید موبایل و هر دو مدرک (کارت ملی و شناسنامه) باید کامل باشند.'
        )
      } else if (status === '403') {
        setSubmitError('ارسال پرونده فقط برای حساب مشتری مجاز است.')
      } else if (status === '419') {
        setSubmitError(
          'نشست منقضی شده است. صفحه را تازه کنید و دوباره تلاش کنید.'
        )
      } else {
        setSubmitError('ارسال پرونده انجام نشد. دوباره تلاش کنید.')
      }
    } finally {
      setBusy(false)
    }
  }

  async function downloadDocument(document: IdentityDocument) {
    setDownloadError('')
    try {
      await savePanelFile(
        `identity/documents/${document.id}`,
        document.original_name || 'identity-document'
      )
    } catch (err) {
      setDownloadError(
        errorStatus(err) === '404'
          ? 'فایل مدرک در دسترس نیست.'
          : 'دریافت مدرک ممکن نشد. دوباره تلاش کنید.'
      )
    }
  }

  return (
    <div className='grid min-w-0 gap-5' data-testid='identity-page'>
      <div className='flex flex-wrap items-start justify-between gap-3'>
        <div className='grid gap-1'>
          <h1 className='text-2xl font-bold tracking-tight'>
            احراز هویت
          </h1>
          <p className='text-muted-foreground text-sm leading-6'>
            اطلاعات هویتی و مدارک خود را تکمیل و برای بررسی ارسال کنید. تأیید
            شماره موبایل جدا از وضعیت احراز هویت است.
          </p>
        </div>
        <Button
          type='button'
          variant='outline'
          onClick={onRefetch}
        >
          <RefreshCw aria-hidden='true' className='size-4' />
          به‌روزرسانی
        </Button>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className='flex flex-wrap items-center gap-2'>
            وضعیت پرونده
            <Badge
              data-testid='identity-status'
              variant={
                profile.status === 'approved'
                  ? 'default'
                  : profile.status === 'rejected'
                    ? 'destructive'
                    : 'secondary'
              }
            >
              {identityStatusLabel(profile.status)}
            </Badge>
          </CardTitle>
          <CardDescription className='leading-6'>
            {profile.status === 'submitted' &&
              'پرونده در انتظار بررسی کارشناس است و تا پایان بررسی قابل ویرایش نیست.'}
            {profile.status === 'approved' &&
              'احراز هویت تأیید شده است؛ اکنون می‌توانید گیرنده بسازید.'}
            {profile.status === 'rejected' &&
              'پرونده رد شده است؛ اطلاعات را اصلاح و دوباره ارسال کنید.'}
            {profile.status === 'incomplete' &&
              'برای استفاده از همهٔ امکانات، اطلاعات و مدارک را کامل کنید.'}
          </CardDescription>
        </CardHeader>
        <CardContent className='grid gap-4'>
          <div className='grid gap-2 text-sm sm:grid-cols-2'>
            <div>
              شماره موبایل:{' '}
              <Badge variant='outline'>
                {profile.mobile_verified ? 'تأییدشده' : 'تأییدنشده'}
              </Badge>
            </div>
            <div>
              {profile.submitted_at
                ? `ارسال: ${formatTehranDateTime(profile.submitted_at, true)}`
                : 'هنوز ارسال نشده است.'}
            </div>
            {profile.reviewed_at && (
              <div>
                آخرین بررسی: {formatTehranDateTime(profile.reviewed_at, true)}
              </div>
            )}
            {profile.bank_card_masked && (
              <div>
                شماره کارت ثبت‌شده:{' '}
                <bdi dir='ltr' className='font-mono'>
                  {profile.bank_card_masked}
                </bdi>
              </div>
            )}
          </div>
          {profile.status === 'rejected' && (
            <Alert variant='destructive'>
              <AlertTriangle aria-hidden='true' />
              <AlertTitle>دلیل رد پرونده</AlertTitle>
              <AlertDescription>
                {profile.rejection_reason || 'دلیلی ثبت نشده است.'}
              </AlertDescription>
            </Alert>
          )}
          {profile.status === 'approved' && (
            <Alert>
              <CheckCircle2 aria-hidden='true' />
              <AlertTitle>احراز هویت تأیید شد</AlertTitle>
              <AlertDescription>
                <Link
                  to='/recipients'
                  className='hover:text-primary underline underline-offset-4'
                >
                  رفتن به ساخت گیرندگان
                </Link>
              </AlertDescription>
            </Alert>
          )}
          <div className='grid gap-2 rounded-lg border p-3 text-sm'>
            <p className='font-medium'>چک‌لیست ارسال پرونده</p>
            <ul className='grid gap-1 sm:grid-cols-2'>
              <li>
                {readiness.fieldsComplete ? '✓' : '•'} اطلاعات هویتی{' '}
                {readiness.fieldsComplete ? 'کامل' : 'ناقص'}
              </li>
              <li>
                {readiness.mobileVerified ? '✓' : '•'} تأیید شماره موبایل
              </li>
              <li>
                {readiness.documentsComplete ? '✓' : '•'} هر دو مدرک بارگذاری
                شده
              </li>
              <li>
                {profile.status === 'incomplete' ||
                profile.status === 'rejected'
                  ? '✓'
                  : '•'}{' '}
                پرونده قابل ارسال/ویرایش
              </li>
            </ul>
          </div>
          {!locked && (
            <div className='grid gap-2'>
              <Button
                type='button'
                className='w-fit'
                disabled={busy || !readiness.ready || !allowed}
                onClick={() => void submitProfile()}
              >
                <Send aria-hidden='true' className='size-4' />
                {busy ? 'در حال ارسال…' : 'ارسال پرونده برای بررسی'}
              </Button>
              {!readiness.ready && (
                <p className='text-muted-foreground text-xs'>
                  تا تکمیل همهٔ اطلاعات و بارگذاری هر دو مدرک، ارسال فعال
                  نمی‌شود.
                </p>
              )}
              {submitError && (
                <p role='alert' className='text-destructive text-sm leading-6'>
                  {submitError}
                </p>
              )}
            </div>
          )}
          {submitNotice && (
            <p role='status' className='text-sm text-emerald-700 dark:text-emerald-400'>
              {submitNotice}
            </p>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>اطلاعات هویتی</CardTitle>
          <CardDescription className='leading-6'>
            تاریخ تولد را به شکل میلادی YYYY-MM-DD وارد کنید. شماره کارت فقط
            برای ثبت جدید لازم است و پس از ذخیره به‌صورت پوشیده نمایش داده
            می‌شود.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form className='grid gap-4' onSubmit={saveProfile} noValidate>
            <div className='grid gap-4 sm:grid-cols-2'>
              <div className='grid gap-2'>
                <Label htmlFor='identity-first-name'>نام</Label>
                <Input
                  id='identity-first-name'
                  name='first_name'
                  maxLength={100}
                  value={form.first_name}
                  disabled={locked || busy}
                  onChange={(event) =>
                    setField('first_name', event.target.value)
                  }
                />
              </div>
              <div className='grid gap-2'>
                <Label htmlFor='identity-family-name'>نام خانوادگی</Label>
                <Input
                  id='identity-family-name'
                  name='family_name'
                  maxLength={100}
                  value={form.family_name}
                  disabled={locked || busy}
                  onChange={(event) =>
                    setField('family_name', event.target.value)
                  }
                />
              </div>
              <div className='grid gap-2'>
                <Label htmlFor='identity-national-id'>کد ملی (۱۰ رقم)</Label>
                <Input
                  id='identity-national-id'
                  name='national_id'
                  dir='ltr'
                  inputMode='numeric'
                  maxLength={14}
                  value={form.national_id}
                  disabled={locked || busy}
                  onChange={(event) =>
                    setField('national_id', event.target.value)
                  }
                />
              </div>
              <div className='grid gap-2'>
                <Label htmlFor='identity-birth-certificate'>
                  شماره شناسنامه (۶ تا ۱۰ رقم)
                </Label>
                <Input
                  id='identity-birth-certificate'
                  name='birth_certificate_number'
                  dir='ltr'
                  inputMode='numeric'
                  maxLength={14}
                  value={form.birth_certificate_number}
                  disabled={locked || busy}
                  onChange={(event) =>
                    setField('birth_certificate_number', event.target.value)
                  }
                />
              </div>
              <div className='grid gap-2'>
                <Label htmlFor='identity-birth-date'>
                  تاریخ تولد (YYYY-MM-DD)
                </Label>
                <Input
                  id='identity-birth-date'
                  name='birth_date'
                  dir='ltr'
                  placeholder='1995-05-10'
                  maxLength={10}
                  value={form.birth_date}
                  disabled={locked || busy}
                  onChange={(event) =>
                    setField('birth_date', event.target.value)
                  }
                />
              </div>
              <div className='grid gap-2'>
                <Label htmlFor='identity-bank-card'>
                  شماره کارت (۱۶ رقم)
                </Label>
                <Input
                  id='identity-bank-card'
                  name='bank_card'
                  dir='ltr'
                  inputMode='numeric'
                  maxLength={19}
                  placeholder={
                    profile.bank_card_masked
                      ? `ثبت‌شده: ${profile.bank_card_masked} — برای تغییر وارد کنید`
                      : 'فقط برای ثبت یا تغییر شماره کارت'
                  }
                  value={form.bank_card}
                  disabled={locked || busy}
                  onChange={(event) =>
                    setField('bank_card', event.target.value)
                  }
                />
              </div>
            </div>
            <div className='grid gap-2'>
              <Label htmlFor='identity-address'>نشانی</Label>
              <Textarea
                id='identity-address'
                name='address'
                maxLength={500}
                rows={3}
                value={form.address}
                disabled={locked || busy}
                onChange={(event) => setField('address', event.target.value)}
              />
            </div>
            {locked && (
              <p className='text-muted-foreground text-sm'>
                در وضعیت فعلی پرونده قابل ویرایش نیست.
              </p>
            )}
            {error && (
              <p role='alert' className='text-destructive text-sm leading-6'>
                {error}
              </p>
            )}
            {notice && (
              <p role='status' className='text-sm text-emerald-700 dark:text-emerald-400'>
                {notice}
              </p>
            )}
            <Button
              type='submit'
              className='w-fit'
              disabled={locked || busy || !allowed}
            >
              {busy ? 'در حال ذخیره…' : 'ذخیرهٔ اطلاعات هویتی'}
            </Button>
          </form>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>مدارک هویتی</CardTitle>
          <CardDescription className='leading-6'>
            هر دو مدرک «تصویر کارت ملی» و «تصویر شناسنامه» برای ارسال پرونده
            الزامی است. فایل‌ها به‌صورت خصوصی نگهداری می‌شوند.
          </CardDescription>
        </CardHeader>
        <CardContent className='grid gap-4'>
          <div className='grid gap-3 sm:grid-cols-2'>
            <DocumentUploader
              kind='national_id_card'
              disabled={locked || !allowed}
              csrf={csrf}
              onUploaded={() => onRefetch()}
            />
            <DocumentUploader
              kind='birth_certificate'
              disabled={locked || !allowed}
              csrf={csrf}
              onUploaded={() => onRefetch()}
            />
          </div>

          {profile.documents.length === 0 ? (
            <p className='text-muted-foreground text-sm' role='status'>
              هنوز مدرکی بارگذاری نشده است.
            </p>
          ) : (
            <ul className='grid gap-2' data-testid='identity-documents'>
              {profile.documents.map((document) => (
                <li
                  key={document.id}
                  className='flex flex-wrap items-center justify-between gap-2 rounded-md border px-3 py-2 text-sm'
                >
                  <div className='grid min-w-0 gap-1'>
                    <span className='font-medium'>
                      {documentKindLabel(document.kind)}
                    </span>
                    <span className='text-muted-foreground break-all text-xs'>
                      {document.original_name} — {document.mime} —{' '}
                      {formatBytes(document.size)}
                      {document.uploaded_at
                        ? ` — ${formatTehranDateTime(document.uploaded_at, true)}`
                        : ''}
                    </span>
                  </div>
                  <Button
                    type='button'
                    variant='outline'
                    size='sm'
                    onClick={() => void downloadDocument(document)}
                  >
                    <Download aria-hidden='true' className='size-4' />
                    دریافت مدرک
                  </Button>
                </li>
              ))}
            </ul>
          )}
          {downloadError && (
            <p role='alert' className='text-destructive text-sm'>
              {downloadError}
            </p>
          )}
        </CardContent>
      </Card>
    </div>
  )
}

export function IdentityPage() {
  const session = usePanelSession()
  const queryClient = useQueryClient()
  const allowed = session.role === 'customer' && session.support_id === null
  const queryKey = [
    'identity-profile',
    session.actor_id,
    session.account_id,
    session.support_id,
  ]

  const profile = useQuery({
    queryKey,
    queryFn: async ({ signal }) =>
      identityProfileSchema.parse(
        await panelRequest(
          'identity',
          'GET',
          undefined,
          undefined,
          session.support_id ?? undefined,
          signal
        )
      ),
    enabled: allowed,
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
        {!allowed ? (
          <ForbiddenCard description='صفحهٔ احراز هویت فقط برای حساب مشتری قابل استفاده است؛ مدیران، پشتیبانی و نشست‌های پشتیبانی به این صفحه دسترسی ندارند.' />
        ) : profile.isPending ? (
          <p role='status' className='text-muted-foreground text-sm'>
            در حال دریافت پروندهٔ هویتی…
          </p>
        ) : profile.isError ? (
          <Card role='alert' className='max-w-xl'>
            <CardHeader>
              <CardTitle>دریافت پرونده ممکن نشد</CardTitle>
              <CardDescription>
                ارتباط با سرور برقرار نشد یا نشست شما معتبر نیست.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <Button type='button' onClick={() => void profile.refetch()}>
                تلاش دوباره
              </Button>
            </CardContent>
          </Card>
        ) : (
          <IdentityContent
            profile={profile.data}
            allowed={allowed}
            csrf={session.csrf}
            onProfileChange={(updated) => {
              queryClient.setQueryData(queryKey, updated)
              void queryClient.invalidateQueries({
                queryKey: ['panel-session'],
              })
            }}
            onRefetch={() => {
              void profile.refetch()
              void queryClient.invalidateQueries({
                queryKey: ['panel-session'],
              })
            }}
          />
        )}
      </Main>
    </>
  )
}
