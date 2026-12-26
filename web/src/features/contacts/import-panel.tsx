import { useState } from 'react'
import {
  Download,
  FileSpreadsheet,
  RefreshCw,
  Upload,
} from 'lucide-react'
import {
  panelRequest,
  panelUpload,
  savePanelFile,
  type PanelSession,
} from '@/stores/auth-store'
import {
  importCommitResultSchema,
  importReportSchema,
  type ImportCommitResult,
  type ImportReport,
  type ImportRow,
  type Notebook,
} from '@/stores/p3-api'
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
import {
  DataTable,
  type DataTableColumn,
} from '@/components/panel/data-table'
import { formatTehranDateTime } from '@/shared/jalali'
import {
  IMPORT_STRATEGY_LABELS,
  errorStatus,
  importMappingFromInput,
  importRowStatusLabel,
  type ImportMappingInput,
  type ImportStrategy,
} from '@/shared/p3'

const STRATEGIES: readonly ImportStrategy[] = [
  'keep_existing',
  'fill_empty',
  'replace',
]

function importErrorMessage(status: string): string {
  if (status === '413')
    return 'حجم فایل برای بارگذاری بیش از حد مجاز است؛ فایل کوچک‌تری انتخاب کنید.'
  if (status === '422')
    return 'فایل یا نگاشت ستون‌ها معتبر نیست: نوع فایل (CSV/TXT/XLSX)، سرستون‌ها، نگاشت و اندازهٔ فایل (حداکثر ۱۰ مگابایت) را بررسی کنید.'
  if (status === '404')
    return 'دفترچه انتخاب‌شده پیدا نشد یا حذف شده است.'
  if (status === '409')
    return 'این پیش‌نمایش قبلاً نهایی شده است؛ گزارش را تازه کنید.'
  if (status === '419')
    return 'نشست منقضی شده است. صفحه را تازه کنید و دوباره تلاش کنید.'
  if (status === '403') return 'ورود مخاطبین فقط برای حساب مشتری مجاز است.'
  return 'عملیات ورود مخاطبین انجام نشد. اتصال به سرور را بررسی کنید و دوباره تلاش کنید.'
}

const importColumns: readonly DataTableColumn<ImportRow>[] = [
  {
    id: 'row_number',
    header: 'ردیف',
    cell: (row) => (
      <span className='font-mono text-xs'>{row.row_number.toLocaleString('fa-IR')}</span>
    ),
  },
  {
    id: 'status',
    header: 'وضعیت',
    cell: (row) => (
      <span className='whitespace-nowrap'>{importRowStatusLabel(row.status)}</span>
    ),
  },
  {
    id: 'mobile',
    header: 'موبایل',
    cell: (row) => (
      <bdi dir='ltr' className='font-mono text-xs'>
        {row.mobile || '—'}
      </bdi>
    ),
  },
  {
    id: 'first_name',
    header: 'نام',
    cell: (row) => row.first_name || '—',
  },
  {
    id: 'last_name',
    header: 'نام خانوادگی',
    cell: (row) => row.last_name || '—',
  },
  {
    id: 'message',
    header: 'پیام',
    cell: (row) => row.message || '—',
  },
]

export function ImportPanel({
  session,
  notebooks,
  onImported,
}: {
  session: PanelSession
  notebooks: readonly Notebook[]
  onImported: () => void
}) {
  const [notebookId, setNotebookId] = useState('')
  const [file, setFile] = useState<File | null>(null)
  const [mappingInput, setMappingInput] = useState<ImportMappingInput>({})
  const [report, setReport] = useState<ImportReport | null>(null)
  const [strategy, setStrategy] = useState<ImportStrategy>('keep_existing')
  const [confirmReplace, setConfirmReplace] = useState(false)
  const [commitResult, setCommitResult] = useState<ImportCommitResult | null>(
    null
  )
  const [busy, setBusy] = useState(false)
  const [refreshing, setRefreshing] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [downloadError, setDownloadError] = useState('')

  async function downloadSample() {
    setDownloadError('')
    try {
      await savePanelFile('contacts/imports/sample', 'contacts-sample.csv')
    } catch {
      setDownloadError('دریافت فایل نمونه ممکن نشد. دوباره تلاش کنید.')
    }
  }

  async function previewImport(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy) return
    setError('')
    setNotice('')
    setCommitResult(null)
    if (!notebookId) {
      setError('دفترچهٔ مقصد را انتخاب کنید.')
      return
    }
    if (!file) {
      setError('فایل CSV، TXT یا XLSX را انتخاب کنید.')
      return
    }
    const form = new FormData()
    form.append('notebook_id', notebookId)
    form.append('file', file)
    const mapping = importMappingFromInput(mappingInput)
    if (mapping) form.append('mapping', JSON.stringify(mapping))
    setBusy(true)
    try {
      const result = importReportSchema.parse(
        await panelUpload('contacts/imports', form, session.csrf)
      )
      setReport(result)
      setStrategy('keep_existing')
      setConfirmReplace(false)
      setNotice('پیش‌نمایش آماده شد؛ هنوز هیچ مخاطبی ساخته نشده است.')
    } catch (err) {
      setError(importErrorMessage(errorStatus(err)))
    } finally {
      setBusy(false)
    }
  }

  async function refreshReport() {
    if (!report || refreshing) return
    setRefreshing(true)
    setError('')
    try {
      setReport(
        importReportSchema.parse(
          await panelRequest(`contacts/imports/${report.id}`, 'GET')
        )
      )
    } catch (err) {
      setError(importErrorMessage(errorStatus(err)))
    } finally {
      setRefreshing(false)
    }
  }

  async function downloadErrors() {
    if (!report) return
    setDownloadError('')
    try {
      await savePanelFile(
        `contacts/imports/${report.id}/errors.csv`,
        `import-${report.id}-errors.csv`
      )
    } catch {
      setDownloadError('دریافت فایل خطاها ممکن نشد. دوباره تلاش کنید.')
    }
  }

  async function commitImport(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!report || busy) return
    setError('')
    setNotice('')
    if (strategy === 'replace' && !confirmReplace) {
      setError('برای استراتژی جایگزینی باید تأیید صریح را فعال کنید.')
      return
    }
    setBusy(true)
    try {
      const body: { strategy: ImportStrategy; confirm_replace?: boolean } = {
        strategy,
      }
      if (strategy === 'replace') body.confirm_replace = true
      const result = importCommitResultSchema.parse(
        await panelRequest(
          `contacts/imports/${report.id}/commit`,
          'POST',
          session.csrf,
          body
        )
      )
      setCommitResult(result)
      setReport(
        importReportSchema.parse(
          await panelRequest(`contacts/imports/${report.id}`, 'GET')
        )
      )
      setNotice('ورود مخاطبین نهایی شد.')
      onImported()
    } catch (err) {
      setError(importErrorMessage(errorStatus(err)))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className='grid min-w-0 gap-4' data-testid='import-panel'>
      <Card>
        <CardHeader>
          <CardTitle className='flex items-center gap-2 text-base'>
            <FileSpreadsheet aria-hidden='true' className='size-5' />
            ورود مخاطبین از فایل
          </CardTitle>
          <CardDescription className='leading-6'>
            فایل CSV، TXT یا XLSX تا ۱۰ مگابایت و حداکثر ۱۰۰٬۰۰۰ ردیف داده.
            ابتدا پیش‌نمایش ساخته می‌شود و تا زمان نهایی‌سازی هیچ مخاطبی ثبت
            نمی‌شود.
          </CardDescription>
        </CardHeader>
        <CardContent className='grid gap-4'>
          <div className='flex flex-wrap items-center gap-2'>
            <Button
              type='button'
              variant='outline'
              size='sm'
              onClick={() => void downloadSample()}
            >
              <Download aria-hidden='true' className='size-4' />
              دریافت فایل نمونه CSV
            </Button>
            {downloadError && (
              <span role='alert' className='text-destructive text-sm'>
                {downloadError}
              </span>
            )}
          </div>

          <form className='grid gap-4' onSubmit={previewImport} noValidate>
            <div className='grid gap-4 sm:grid-cols-2'>
              <div className='grid gap-2'>
                <Label htmlFor='import-notebook'>دفترچهٔ مقصد</Label>
                <select
                  id='import-notebook'
                  name='notebook_id'
                  className='border-input bg-transparent focus-visible:ring-ring h-9 w-full rounded-md border px-3 text-sm shadow-xs focus-visible:ring-[3px] focus-visible:outline-none disabled:opacity-50'
                  value={notebookId}
                  disabled={busy}
                  onChange={(event) => setNotebookId(event.target.value)}
                >
                  <option value=''>انتخاب دفترچه…</option>
                  {notebooks
                    .filter((notebook) => !notebook.deleted_at)
                    .map((notebook) => (
                      <option key={notebook.id} value={notebook.id}>
                        {notebook.name}
                      </option>
                    ))}
                </select>
              </div>
              <div className='grid gap-2'>
                <Label htmlFor='import-file'>فایل مخاطبین</Label>
                <Input
                  id='import-file'
                  type='file'
                  name='file'
                  accept='.csv,.txt,.xlsx,text/csv,text/plain,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
                  disabled={busy}
                  onChange={(event) => {
                    setFile(event.target.files?.[0] ?? null)
                    setError('')
                  }}
                />
              </div>
            </div>

            <fieldset className='grid gap-3 rounded-lg border p-3'>
              <legend className='px-1 text-sm font-medium'>
                نگاشت اختیاری ستون‌ها (نام دقیق سرستون در فایل)
              </legend>
              <div className='grid gap-3 sm:grid-cols-3'>
                <div className='grid gap-1'>
                  <Label htmlFor='mapping-mobile'>ستون موبایل</Label>
                  <Input
                    id='mapping-mobile'
                    name='mapping_mobile'
                    dir='ltr'
                    maxLength={120}
                    placeholder='mobile'
                    value={mappingInput.mobile ?? ''}
                    disabled={busy}
                    onChange={(event) =>
                      setMappingInput((previous) => ({
                        ...previous,
                        mobile: event.target.value,
                      }))
                    }
                  />
                </div>
                <div className='grid gap-1'>
                  <Label htmlFor='mapping-first-name'>ستون نام</Label>
                  <Input
                    id='mapping-first-name'
                    name='mapping_first_name'
                    dir='ltr'
                    maxLength={120}
                    placeholder='first_name'
                    value={mappingInput.first_name ?? ''}
                    disabled={busy}
                    onChange={(event) =>
                      setMappingInput((previous) => ({
                        ...previous,
                        first_name: event.target.value,
                      }))
                    }
                  />
                </div>
                <div className='grid gap-1'>
                  <Label htmlFor='mapping-last-name'>ستون نام خانوادگی</Label>
                  <Input
                    id='mapping-last-name'
                    name='mapping_last_name'
                    dir='ltr'
                    maxLength={120}
                    placeholder='last_name'
                    value={mappingInput.last_name ?? ''}
                    disabled={busy}
                    onChange={(event) =>
                      setMappingInput((previous) => ({
                        ...previous,
                        last_name: event.target.value,
                      }))
                    }
                  />
                </div>
              </div>
              <p className='text-muted-foreground text-xs leading-5'>
                اگر خالی بماند، سرستون‌های هم‌نام (mobile، first_name، last_name)
                به‌صورت خودکار تشخیص داده می‌شوند.
              </p>
            </fieldset>

            {error && (
              <p role='alert' className='text-destructive text-sm leading-6'>
                {error}
              </p>
            )}
            {notice && (
              <p
                role='status'
                className='text-sm text-emerald-700 dark:text-emerald-400'
              >
                {notice}
              </p>
            )}
            <Button type='submit' className='w-fit' disabled={busy}>
              <Upload aria-hidden='true' className='size-4' />
              {busy ? 'در حال ساخت پیش‌نمایش…' : 'ساخت پیش‌نمایش'}
            </Button>
          </form>
        </CardContent>
      </Card>

      {report && (
        <Card data-testid='import-report'>
          <CardHeader>
            <div className='flex flex-wrap items-start justify-between gap-2'>
              <div className='grid gap-1'>
                <CardTitle className='text-base'>گزارش پیش‌نمایش</CardTitle>
                <CardDescription>
                  وضعیت:{' '}
                  {report.status === 'committed'
                    ? 'نهایی‌شده'
                    : 'پیش‌نمایش (بدون تغییر در مخاطبین)'}
                </CardDescription>
              </div>
              <div className='flex flex-wrap gap-2'>
                <Button
                  type='button'
                  variant='outline'
                  size='sm'
                  disabled={refreshing}
                  onClick={() => void refreshReport()}
                >
                  <RefreshCw
                    aria-hidden='true'
                    className={
                      refreshing
                        ? 'size-4 motion-safe:animate-spin'
                        : 'size-4'
                    }
                  />
                  تازه‌سازی گزارش
                </Button>
                <Button
                  type='button'
                  variant='outline'
                  size='sm'
                  onClick={() => void downloadErrors()}
                >
                  <Download aria-hidden='true' className='size-4' />
                  دانلود خطاها (CSV)
                </Button>
              </div>
            </div>
          </CardHeader>
          <CardContent className='grid min-w-0 gap-4'>
            <dl className='grid grid-cols-2 gap-2 text-sm sm:grid-cols-5'>
              <div className='rounded-lg border p-2'>
                <dt className='text-muted-foreground text-xs'>کل ردیف‌ها</dt>
                <dd className='font-mono text-lg font-semibold'>
                  {report.summary.total.toLocaleString('fa-IR')}
                </dd>
              </div>
              <div className='rounded-lg border p-2'>
                <dt className='text-muted-foreground text-xs'>معتبر</dt>
                <dd className='font-mono text-lg font-semibold'>
                  {report.summary.valid.toLocaleString('fa-IR')}
                </dd>
              </div>
              <div className='rounded-lg border p-2'>
                <dt className='text-muted-foreground text-xs'>نامعتبر</dt>
                <dd className='font-mono text-lg font-semibold'>
                  {report.summary.invalid.toLocaleString('fa-IR')}
                </dd>
              </div>
              <div className='rounded-lg border p-2'>
                <dt className='text-muted-foreground text-xs'>تکراری</dt>
                <dd className='font-mono text-lg font-semibold'>
                  {report.summary.duplicate.toLocaleString('fa-IR')}
                </dd>
              </div>
              <div className='rounded-lg border p-2'>
                <dt className='text-muted-foreground text-xs'>موجود در مخاطبین</dt>
                <dd className='font-mono text-lg font-semibold'>
                  {report.summary.conflict.toLocaleString('fa-IR')}
                </dd>
              </div>
            </dl>

            <div className='grid gap-1 text-xs'>
              <p>
                <span className='text-muted-foreground'>سرستون‌ها: </span>
                {report.columns.join('، ')}
              </p>
              <p>
                <span className='text-muted-foreground'>نگاشت: </span>
                {Object.keys(report.mapping).length === 0
                  ? '—'
                  : Object.entries(report.mapping)
                      .map(([field, column]) => `${field} ← ${column}`)
                      .join('، ')}
              </p>
            </div>

            <DataTable
              testId='import-rows-table'
              columns={importColumns}
              rows={report.rows}
              rowKey={(row) => `${row.row_number}-${row.status}`}
              caption='ردیف‌های گزارش پیش‌نمایش ورود مخاطبین'
              state={report.rows.length === 0 ? 'empty' : 'ready'}
              emptyTitle='ردیف داده‌ای وجود ندارد'
              emptyMessage='فایل فقط سرستون دارد و ردیف داده‌ای در آن یافت نشد.'
              minTableWidthClass='min-w-[820px]'
            />

            {report.status === 'previewed' ? (
              <form
                className='grid gap-3 rounded-lg border p-3'
                onSubmit={commitImport}
                noValidate
              >
                <h3 className='text-sm font-semibold'>نهایی‌سازی ورود</h3>
                <div className='grid gap-2 sm:grid-cols-2'>
                  <div className='grid gap-2'>
                    <Label htmlFor='import-strategy'>
                      راهبرد برخورد با مخاطبین موجود
                    </Label>
                    <select
                      id='import-strategy'
                      name='strategy'
                      className='border-input bg-transparent focus-visible:ring-ring h-9 w-full rounded-md border px-3 text-sm shadow-xs focus-visible:ring-[3px] focus-visible:outline-none disabled:opacity-50'
                      value={strategy}
                      disabled={busy}
                      onChange={(event) =>
                        setStrategy(event.target.value as ImportStrategy)
                      }
                    >
                      {STRATEGIES.map((item) => (
                        <option key={item} value={item}>
                          {IMPORT_STRATEGY_LABELS[item]}
                        </option>
                      ))}
                    </select>
                  </div>
                </div>
                {strategy === 'replace' && (
                  <label className='flex items-start gap-2 text-sm leading-6'>
                    <input
                      type='checkbox'
                      name='confirm_replace'
                      className='mt-1'
                      checked={confirmReplace}
                      disabled={busy}
                      onChange={(event) =>
                        setConfirmReplace(event.target.checked)
                      }
                    />
                    جایگزینی اطلاعات مخاطبین موجود را تأیید می‌کنم.
                  </label>
                )}
                {error && (
                  <p role='alert' className='text-destructive text-sm leading-6'>
                    {error}
                  </p>
                )}
                <Button
                  type='submit'
                  className='w-fit'
                  disabled={
                    busy || (strategy === 'replace' && !confirmReplace)
                  }
                >
                  {busy ? 'در حال نهایی‌سازی…' : 'نهایی‌سازی ورود مخاطبین'}
                </Button>
              </form>
            ) : (
              <div className='grid gap-2'>
                {error && (
                  <p role='alert' className='text-destructive text-sm leading-6'>
                    {error}
                  </p>
                )}
                {commitResult && (
                  <div
                    role='status'
                    data-testid='import-commit-result'
                    className='grid gap-2 rounded-lg border border-emerald-300 bg-emerald-50 p-3 text-sm text-emerald-950 dark:border-emerald-800 dark:bg-emerald-950/30 dark:text-emerald-100'
                  >
                    <p className='font-medium'>ورود مخاطبین نهایی شد.</p>
                    <ul className='grid gap-1 sm:grid-cols-5'>
                      <li>
                        ساخته‌شده:{' '}
                        {commitResult.committed.created.toLocaleString('fa-IR')}
                      </li>
                      <li>
                        متصل‌شده:{' '}
                        {commitResult.committed.attached.toLocaleString('fa-IR')}
                      </li>
                      <li>
                        به‌روزرسانی:{' '}
                        {commitResult.committed.updated.toLocaleString('fa-IR')}
                      </li>
                      <li>
                        ردشده:{' '}
                        {commitResult.committed.rejected.toLocaleString('fa-IR')}
                      </li>
                      <li>
                        نادیده‌گرفته‌شده:{' '}
                        {commitResult.committed.skipped.toLocaleString('fa-IR')}
                      </li>
                    </ul>
                  </div>
                )}
                {!commitResult && (
                  <p className='text-muted-foreground text-sm'>
                    این ورود قبلاً نهایی شده است. برای تغییر، فایل تازه‌ای
                    بارگذاری کنید.
                  </p>
                )}
                {commitResult && report.status === 'committed' && (
                  <p className='text-muted-foreground text-xs'>
                    زمان نهایی‌سازی:{' '}
                    {formatTehranDateTime(new Date().toISOString(), true)}
                  </p>
                )}
              </div>
            )}
          </CardContent>
        </Card>
      )}
    </div>
  )
}
