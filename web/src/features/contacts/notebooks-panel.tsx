import { useState } from 'react'
import {
  BookUser,
  Pencil,
  Plus,
  RefreshCw,
  RotateCcw,
  Trash2,
  X,
} from 'lucide-react'
import {
  panelRequest,
  type PanelSession,
} from '@/stores/auth-store'
import {
  notebookFieldSchema,
  notebookSchema,
  type Notebook,
} from '@/stores/p3-api'
import { Alert, AlertDescription } from '@/components/ui/alert'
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
import { errorStatus } from '@/shared/p3'

function notebookErrorMessage(status: string): string {
  if (status === '409') return 'فیلدی با همین نام در این دفترچه وجود دارد.'
  if (status === '422')
    return 'نام دفترچه حداکثر ۱۰۰ و نام فیلد حداکثر ۶۰ نویسه است و هر دفترچه حداکثر ۲۰ فیلد دارد.'
  if (status === '404')
    return 'دفترچه پیدا نشد یا به حساب دیگری تعلق دارد. فهرست را تازه کنید.'
  if (status === '419')
    return 'نشست منقضی شده است. صفحه را تازه کنید و دوباره تلاش کنید.'
  if (status === '403') return 'این عملیات فقط برای حساب مشتری مجاز است.'
  return 'عملیات انجام نشد. اتصال به سرور را بررسی کنید و دوباره تلاش کنید.'
}

function NotebookCard({
  session,
  notebook,
  canWrite,
  onChanged,
}: {
  session: PanelSession
  notebook: Notebook
  canWrite: boolean
  onChanged: () => void
}) {
  const [name, setName] = useState(notebook.name)
  const [fieldName, setFieldName] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  const deleted = Boolean(notebook.deleted_at)
  const editable = canWrite && !deleted

  async function run(action: () => Promise<void>) {
    if (busy) return
    setBusy(true)
    setError('')
    setNotice('')
    try {
      await action()
    } catch (err) {
      setError(notebookErrorMessage(errorStatus(err)))
    } finally {
      setBusy(false)
    }
  }

  async function rename(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const trimmed = name.trim()
    if (!trimmed) {
      setError('نام دفترچه را وارد کنید.')
      return
    }
    if (trimmed.length > 100) {
      setError('نام دفترچه حداکثر ۱۰۰ نویسه است.')
      return
    }
    await run(async () => {
      const updated = notebookSchema.parse(
        await panelRequest(
          `notebooks/${notebook.id}`,
          'PATCH',
          session.csrf,
          { name: trimmed }
        )
      )
      setName(updated.name)
      setNotice('نام دفترچه ذخیره شد.')
      onChanged()
    })
  }

  async function deleteNotebook() {
    await run(async () => {
      await panelRequest(
        `notebooks/${notebook.id}`,
        'DELETE',
        session.csrf,
        undefined
      )
      setNotice('دفترچه حذف شد.')
      onChanged()
    })
  }

  async function restoreNotebook() {
    await run(async () => {
      notebookSchema.parse(
        await panelRequest(
          `notebooks/${notebook.id}/restore`,
          'POST',
          session.csrf,
          {}
        )
      )
      setNotice('دفترچه بازیابی شد.')
      onChanged()
    })
  }

  async function addField(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const trimmed = fieldName.trim()
    if (!trimmed) {
      setError('نام فیلد را وارد کنید.')
      return
    }
    if (trimmed.length > 60) {
      setError('نام فیلد حداکثر ۶۰ نویسه است.')
      return
    }
    await run(async () => {
      notebookFieldSchema.parse(
        await panelRequest(
          `notebooks/${notebook.id}/fields`,
          'POST',
          session.csrf,
          { name: trimmed }
        )
      )
      setFieldName('')
      setNotice('فیلد سفارشی افزوده شد.')
      onChanged()
    })
  }

  async function deleteField(fieldId: string) {
    await run(async () => {
      await panelRequest(
        `notebooks/${notebook.id}/fields/${fieldId}`,
        'DELETE',
        session.csrf,
        undefined
      )
      setNotice('فیلد سفارشی حذف شد.')
      onChanged()
    })
  }

  const fields = notebook.fields

  return (
    <Card data-testid={`notebook-card-${notebook.id}`} className='min-w-0'>
      <CardHeader className='gap-2'>
        <div className='flex flex-wrap items-start justify-between gap-2'>
          <CardTitle className='flex min-w-0 flex-wrap items-center gap-2 text-base'>
            <BookUser aria-hidden='true' className='size-4 shrink-0' />
            <span className='break-words'>{notebook.name}</span>
            {deleted && <Badge variant='secondary'>حذف‌شده</Badge>}
          </CardTitle>
          <Badge variant='outline' data-testid='notebook-contact-count'>
            {notebook.contact_count.toLocaleString('fa-IR')} مخاطب
          </Badge>
        </div>
        <CardDescription className='text-xs leading-5'>
          {notebook.fields
            ? `${(notebook.fields ?? []).length.toLocaleString('fa-IR')} فیلد سفارشی`
            : 'نمای پشتیبانی: نام و شمارهٔ مخاطبین پوشیده و فقط‌خواندنی است.'}
        </CardDescription>
      </CardHeader>
      <CardContent className='grid gap-4'>
        {canWrite && !deleted && (
          <form
            className='flex min-w-0 flex-wrap items-end gap-2'
            onSubmit={rename}
            noValidate
          >
            <div className='grid min-w-[180px] flex-1 gap-1'>
              <Label htmlFor={`notebook-name-${notebook.id}`}>
                تغییر نام دفترچه
              </Label>
              <Input
                id={`notebook-name-${notebook.id}`}
                name='notebook_name'
                maxLength={100}
                value={name}
                disabled={busy}
                onChange={(event) => setName(event.target.value)}
              />
            </div>
            <Button
              type='submit'
              variant='outline'
              size='sm'
              disabled={busy}
            >
              <Pencil aria-hidden='true' className='size-4' />
              ذخیرهٔ نام
            </Button>
          </form>
        )}

        {fields !== undefined && (
          <div className='grid gap-2'>
            <p className='text-sm font-medium'>فیلدهای سفارشی</p>
            {fields.length === 0 ? (
              <p className='text-muted-foreground text-xs'>
                هنوز فیلد سفارشی تعریف نشده است.
              </p>
            ) : (
              <ul className='flex min-w-0 flex-wrap gap-2'>
                {fields.map((field) => (
                  <li
                    key={field.id}
                    className='bg-muted inline-flex max-w-full items-center gap-1 rounded-full border ps-3 pe-1 text-xs'
                  >
                    <span className='truncate'>{field.name}</span>
                    {editable && (
                      <button
                        type='button'
                        aria-label={`حذف فیلد ${field.name}`}
                        disabled={busy}
                        onClick={() => void deleteField(field.id)}
                        className='focus-visible:ring-ring inline-flex size-7 items-center justify-center rounded-full hover:bg-background focus-visible:ring-2 focus-visible:outline-none disabled:opacity-50'
                      >
                        <X aria-hidden='true' className='size-3.5' />
                      </button>
                    )}
                  </li>
                ))}
              </ul>
            )}
            {editable && fields.length < 20 && (
              <form
                className='flex min-w-0 flex-wrap items-end gap-2'
                onSubmit={addField}
                noValidate
              >
                <div className='grid min-w-[160px] flex-1 gap-1'>
                  <Label htmlFor={`new-field-${notebook.id}`}>
                    نام فیلد جدید (حداکثر ۶۰ نویسه)
                  </Label>
                  <Input
                    id={`new-field-${notebook.id}`}
                    name='field_name'
                    maxLength={60}
                    value={fieldName}
                    disabled={busy}
                    onChange={(event) => setFieldName(event.target.value)}
                  />
                </div>
                <Button
                  type='submit'
                  variant='outline'
                  size='sm'
                  disabled={busy || fieldName.trim() === ''}
                >
                  <Plus aria-hidden='true' className='size-4' />
                  افزودن فیلد
                </Button>
              </form>
            )}
            {editable && fields.length >= 20 && (
              <p className='text-muted-foreground text-xs'>
                هر دفترچه حداکثر ۲۰ فیلد سفارشی می‌پذیرد.
              </p>
            )}
          </div>
        )}

        {error && (
          <Alert variant='destructive'>
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        )}
        {notice && (
          <p
            role='status'
            className='text-sm text-emerald-700 dark:text-emerald-400'
          >
            {notice}
          </p>
        )}

        {canWrite && (
          <div className='flex flex-wrap gap-2'>
            {deleted ? (
              <Button
                type='button'
                variant='outline'
                size='sm'
                disabled={busy}
                onClick={() => void restoreNotebook()}
              >
                <RotateCcw aria-hidden='true' className='size-4' />
                بازیابی دفترچه
              </Button>
            ) : (
              <Button
                type='button'
                variant='destructive'
                size='sm'
                disabled={busy}
                onClick={() => void deleteNotebook()}
              >
                <Trash2 aria-hidden='true' className='size-4' />
                حذف دفترچه
              </Button>
            )}
          </div>
        )}
      </CardContent>
    </Card>
  )
}

export type NotebooksPanelProps = {
  session: PanelSession
  canWrite: boolean
  notebooks: readonly Notebook[]
  loading: boolean
  fetching: boolean
  error: string | null
  includeDeleted: boolean
  onIncludeDeletedChange: (value: boolean) => void
  onRetry: () => void
  onChanged: () => void
}

export function NotebooksPanel({
  session,
  canWrite,
  notebooks,
  loading,
  fetching,
  error,
  includeDeleted,
  onIncludeDeletedChange,
  onRetry,
  onChanged,
}: NotebooksPanelProps) {
  const [newName, setNewName] = useState('')
  const [busy, setBusy] = useState(false)
  const [createError, setCreateError] = useState('')
  const [createNotice, setCreateNotice] = useState('')

  async function createNotebook(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy) return
    const trimmed = newName.trim()
    setCreateError('')
    setCreateNotice('')
    if (!trimmed) {
      setCreateError('نام دفترچه را وارد کنید.')
      return
    }
    if (trimmed.length > 100) {
      setCreateError('نام دفترچه حداکثر ۱۰۰ نویسه است.')
      return
    }
    setBusy(true)
    try {
      notebookSchema.parse(
        await panelRequest('notebooks', 'POST', session.csrf, { name: trimmed })
      )
      setNewName('')
      setCreateNotice('دفترچه ساخته شد.')
      onChanged()
    } catch (err) {
      setCreateError(notebookErrorMessage(errorStatus(err)))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className='grid min-w-0 gap-4' data-testid='notebooks-panel'>
      <div className='flex flex-wrap items-start justify-between gap-3'>
        <div className='grid gap-1'>
          <h2 className='text-lg font-semibold'>دفترچه‌ها و فیلدهای سفارشی</h2>
          <p className='text-muted-foreground text-sm leading-6'>
            مخاطبین بین دفترچه‌ها مشترک‌اند و هر عضویت می‌تواند مقادیر سفارشی
            مستقل داشته باشد.
          </p>
        </div>
        <div className='flex flex-wrap items-center gap-2'>
          <label className='flex items-center gap-2 text-sm'>
            <input
              type='checkbox'
              checked={includeDeleted}
              onChange={(event) => onIncludeDeletedChange(event.target.checked)}
            />
            نمایش دفترچه‌های حذف‌شده
          </label>
          <Button
            type='button'
            variant='outline'
            size='sm'
            disabled={fetching}
            onClick={onRetry}
          >
            <RefreshCw
              aria-hidden='true'
              className={fetching ? 'size-4 motion-safe:animate-spin' : 'size-4'}
            />
            به‌روزرسانی
          </Button>
        </div>
      </div>

      {canWrite && (
        <Card>
          <CardHeader>
            <CardTitle className='text-base'>ساخت دفترچهٔ جدید</CardTitle>
            <CardDescription className='leading-6'>
              نام دفترچه حداکثر ۱۰۰ نویسه است.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form
              className='flex min-w-0 flex-wrap items-end gap-2'
              onSubmit={createNotebook}
              noValidate
            >
              <div className='grid min-w-[200px] flex-1 gap-2'>
                <Label htmlFor='new-notebook-name'>نام دفترچه</Label>
                <Input
                  id='new-notebook-name'
                  name='notebook_name'
                  maxLength={100}
                  value={newName}
                  disabled={busy}
                  onChange={(event) => setNewName(event.target.value)}
                />
              </div>
              <Button type='submit' disabled={busy}>
                <Plus aria-hidden='true' className='size-4' />
                {busy ? 'در حال ساخت…' : 'ساخت دفترچه'}
              </Button>
            </form>
            {createError && (
              <p role='alert' className='text-destructive mt-3 text-sm'>
                {createError}
              </p>
            )}
            {createNotice && (
              <p
                role='status'
                className='mt-3 text-sm text-emerald-700 dark:text-emerald-400'
              >
                {createNotice}
              </p>
            )}
          </CardContent>
        </Card>
      )}

      {loading ? (
        <p role='status' className='text-muted-foreground text-sm'>
          در حال دریافت دفترچه‌ها…
        </p>
      ) : error ? (
        <Alert variant='destructive'>
          <AlertDescription className='flex flex-wrap items-center gap-3'>
            <span>{error}</span>
            <Button type='button' size='sm' variant='outline' onClick={onRetry}>
              تلاش دوباره
            </Button>
          </AlertDescription>
        </Alert>
      ) : notebooks.length === 0 ? (
        <Card role='status'>
          <CardHeader>
            <CardTitle className='text-base'>دفترچه‌ای وجود ندارد</CardTitle>
            <CardDescription>
              {canWrite
                ? 'نخستین دفترچه را برای دسته‌بندی مخاطبین بسازید.'
                : 'برای این حساب دفترچه‌ای یافت نشد.'}
            </CardDescription>
          </CardHeader>
        </Card>
      ) : (
        <div className='grid min-w-0 gap-3'>
          {notebooks.map((notebook) => (
            <NotebookCard
              key={notebook.id}
              session={session}
              notebook={notebook}
              canWrite={canWrite}
              onChanged={onChanged}
            />
          ))}
        </div>
      )}
    </div>
  )
}
