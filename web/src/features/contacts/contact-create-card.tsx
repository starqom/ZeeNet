import { useState } from 'react'
import { UserPlus } from 'lucide-react'
import {
  panelRequest,
  type PanelSession,
} from '@/stores/auth-store'
import {
  contactCreateResultSchema,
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
import { errorStatus } from '@/shared/p3'

function createErrorMessage(status: string): string {
  if (status === '409')
    return 'مخاطبی با این شماره قبلاً حذف شده است؛ ابتدا آن را بازیابی کنید.'
  if (status === '422')
    return 'اطلاعات مخاطب معتبر نیست؛ شماره موبایل، طول نام‌ها و مقادیر فیلدها را بررسی کنید.'
  if (status === '404')
    return 'دفترچهٔ انتخاب‌شده پیدا نشد یا حذف شده است.'
  if (status === '419')
    return 'نشست منقضی شده است. صفحه را تازه کنید و دوباره تلاش کنید.'
  if (status === '403')
    return 'افزودن مخاطب فقط برای حساب مشتری مجاز است.'
  return 'افزودن مخاطب انجام نشد. اتصال به سرور را بررسی کنید و دوباره تلاش کنید.'
}

export type ContactCreateCardProps = {
  session: PanelSession
  notebooks: readonly Notebook[]
  onCreated: () => void
}

export function ContactCreateCard({
  session,
  notebooks,
  onCreated,
}: ContactCreateCardProps) {
  const [mobile, setMobile] = useState('')
  const [firstName, setFirstName] = useState('')
  const [lastName, setLastName] = useState('')
  const [notebookId, setNotebookId] = useState('')
  const [customValues, setCustomValues] = useState<Record<string, string>>({})
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  const activeNotebooks = notebooks.filter((notebook) => !notebook.deleted_at)
  const selectedNotebook = activeNotebooks.find(
    (notebook) => notebook.id === notebookId
  )
  const fields = selectedNotebook?.fields ?? []

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy) return
    setError('')
    setNotice('')
    const trimmedMobile = mobile.trim()
    if (!trimmedMobile) {
      setError('شماره موبایل را وارد کنید.')
      return
    }
    const first = firstName.trim()
    const last = lastName.trim()
    if (first.length > 100 || last.length > 100) {
      setError('نام و نام خانوادگی هر کدام حداکثر ۱۰۰ نویسه هستند.')
      return
    }
    const customPayload: Record<string, string | null> = {}
    for (const field of fields) {
      const value = (customValues[field.id] ?? '').trim()
      if (value.length > 500) {
        setError(`مقدار «${field.name}» حداکثر ۵۰۰ نویسه است.`)
        return
      }
      if (value !== '') customPayload[field.id] = value
    }
    const payload: Record<string, unknown> = {
      mobile: trimmedMobile,
      first_name: first || null,
      last_name: last || null,
    }
    if (notebookId) payload.notebook_id = notebookId
    if (notebookId && Object.keys(customPayload).length > 0) {
      payload.custom_values = customPayload
    }
    setBusy(true)
    try {
      const result = contactCreateResultSchema.parse(
        await panelRequest('contacts', 'POST', session.csrf, payload)
      )
      if (result.created) {
        setNotice('مخاطب جدید ساخته شد.')
      } else if (notebookId) {
        setNotice(
          'این مخاطب از قبل وجود داشت و به دفترچهٔ انتخاب‌شده متصل شد.'
        )
      } else {
        setNotice('این مخاطب از قبل در فهرست وجود دارد.')
      }
      setMobile('')
      setFirstName('')
      setLastName('')
      setCustomValues({})
      onCreated()
    } catch (err) {
      setError(createErrorMessage(errorStatus(err)))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className='flex items-center gap-2 text-base'>
          <UserPlus aria-hidden='true' className='size-5' />
          افزودن مخاطب
        </CardTitle>
        <CardDescription className='leading-6'>
          هر مخاطب یک پروفایل مشترک دارد و می‌تواند عضو چند دفترچه باشد. شماره
          موبایل را با صفر ابتدایی وارد کنید.
        </CardDescription>
      </CardHeader>
      <CardContent>
        <form
          className='grid min-w-0 gap-4'
          onSubmit={submit}
          noValidate
          data-testid='contact-create-form'
        >
          <div className='grid gap-3 sm:grid-cols-2 lg:grid-cols-3'>
            <div className='grid gap-1'>
              <Label htmlFor='create-contact-mobile'>شماره موبایل</Label>
              <Input
                id='create-contact-mobile'
                name='mobile'
                dir='ltr'
                inputMode='tel'
                autoComplete='off'
                maxLength={25}
                placeholder='۰۹xxxxxxxxx'
                value={mobile}
                disabled={busy}
                onChange={(event) => setMobile(event.target.value)}
              />
            </div>
            <div className='grid gap-1'>
              <Label htmlFor='create-contact-first-name'>نام</Label>
              <Input
                id='create-contact-first-name'
                name='first_name'
                maxLength={100}
                value={firstName}
                disabled={busy}
                onChange={(event) => setFirstName(event.target.value)}
              />
            </div>
            <div className='grid gap-1'>
              <Label htmlFor='create-contact-last-name'>نام خانوادگی</Label>
              <Input
                id='create-contact-last-name'
                name='last_name'
                maxLength={100}
                value={lastName}
                disabled={busy}
                onChange={(event) => setLastName(event.target.value)}
              />
            </div>
          </div>

          <div className='grid gap-1 sm:max-w-sm'>
            <Label htmlFor='create-contact-notebook'>
              دفترچه (اختیاری)
            </Label>
            <select
              id='create-contact-notebook'
              name='notebook_id'
              className='border-input bg-transparent focus-visible:ring-ring h-9 w-full rounded-md border px-3 text-sm shadow-xs focus-visible:ring-[3px] focus-visible:outline-none disabled:opacity-50'
              value={notebookId}
              disabled={busy}
              onChange={(event) => {
                setNotebookId(event.target.value)
                setCustomValues({})
              }}
            >
              <option value=''>بدون دفترچه</option>
              {activeNotebooks.map((notebook) => (
                <option key={notebook.id} value={notebook.id}>
                  {notebook.name}
                </option>
              ))}
            </select>
          </div>

          {selectedNotebook && fields.length > 0 && (
            <fieldset className='grid gap-3 rounded-lg border p-3'>
              <legend className='px-1 text-sm font-medium'>
                فیلدهای سفارشی «{selectedNotebook.name}»
              </legend>
              <div className='grid gap-3 sm:grid-cols-2'>
                {fields.map((field) => (
                  <div key={field.id} className='grid gap-1'>
                    <Label htmlFor={`create-custom-${field.id}`}>
                      {field.name}
                    </Label>
                    <Input
                      id={`create-custom-${field.id}`}
                      name={`custom_${field.id}`}
                      maxLength={500}
                      value={customValues[field.id] ?? ''}
                      disabled={busy}
                      onChange={(event) =>
                        setCustomValues((previous) => ({
                          ...previous,
                          [field.id]: event.target.value,
                        }))
                      }
                    />
                  </div>
                ))}
              </div>
            </fieldset>
          )}

          {error && (
            <p role='alert' className='text-destructive text-sm leading-6'>
              {error}
            </p>
          )}
          {notice && (
            <p
              role='status'
              className='text-sm leading-6 text-emerald-700 dark:text-emerald-400'
            >
              {notice}
            </p>
          )}
          <Button type='submit' className='w-fit' disabled={busy}>
            {busy ? 'در حال افزودن…' : 'افزودن مخاطب'}
          </Button>
        </form>
      </CardContent>
    </Card>
  )
}
