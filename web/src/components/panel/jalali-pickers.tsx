import { useId, useState } from 'react'
import { cn } from '@/lib/utils'
import { Input } from '@/components/ui/input'
import {
  formatJalaliDate,
  formatTehranDate,
  formatTehranDateTime,
  jalaliDayStartUtc,
  jalaliNextDayStartUtc,
  parseJalaliDate,
  parseJalaliDateTimeInput,
} from '@/shared/jalali.ts'

type ValidityCallback = (valid: boolean, error: string | null) => void

type Draft = {
  baseValue: string | null
  token: string | number
  text: string
  error: string | null
}

type SinglePickerProps = {
  id?: string
  name?: string
  label?: string
  value: string | null
  onChange: (utcIso: string | null) => void
  onValidityChange?: ValidityCallback
  resetToken?: string | number
  disabled?: boolean
  required?: boolean
  placeholder?: string
  className?: string
}

function safeTehranDate(value: string | null): string {
  if (!value) return ''
  const time = new Date(value).getTime()
  if (Number.isNaN(time)) return ''
  return formatTehranDate(value)
}

function safeTehranDateTime(value: string | null): string {
  if (!value) return ''
  const time = new Date(value).getTime()
  if (Number.isNaN(time)) return ''
  return formatTehranDateTime(value, true)
}

const DATE_ERROR = 'تاریخ شمسی معتبر نیست؛ نمونهٔ درست: ۱۴۰۳/۱۲/۳۰'
const DATETIME_ERROR =
  'تاریخ و ساعت شمسی معتبر نیست؛ نمونهٔ درست: ۱۴۰۵/۰۹/۳۰ ۱۳:۳۰'

function parseDateField(raw: string): {
  utcStart: string | null
  display: string
  error: string | null
} {
  if (raw.trim() === '') return { utcStart: null, display: '', error: null }
  const parsed = parseJalaliDate(raw)
  if (!parsed) return { utcStart: null, display: raw, error: DATE_ERROR }
  const utcStart = jalaliDayStartUtc(parsed.jy, parsed.jm, parsed.jd)
  if (!utcStart) return { utcStart: null, display: raw, error: DATE_ERROR }
  return { utcStart, display: formatJalaliDate(parsed), error: null }
}

/**
 * Jalali date-only picker. The value is the UTC instant of Tehran local
 * midnight for the chosen day, so date-only semantics never shift a day.
 */
export function JalaliDatePicker({
  id,
  name,
  label,
  value,
  onChange,
  onValidityChange,
  resetToken = 0,
  disabled,
  required,
  placeholder = '1403/12/30',
  className,
}: SinglePickerProps) {
  const generatedId = useId()
  const inputId = id ?? generatedId
  const errorId = `${inputId}-error`
  const [draft, setDraft] = useState<Draft | null>(null)
  const active =
    draft && draft.baseValue === value && draft.token === resetToken
      ? draft
      : null
  const display = active ? active.text : safeTehranDate(value)
  const error = active?.error ?? null

  return (
    <div className={cn('grid min-w-0 gap-1.5', className)}>
      {label && (
        <label htmlFor={inputId} className='text-sm font-medium'>
          {label}
        </label>
      )}
      <Input
        id={inputId}
        name={name}
        type='text'
        dir='ltr'
        inputMode='numeric'
        autoComplete='off'
        disabled={disabled}
        required={required}
        placeholder={placeholder}
        value={display}
        aria-label={label ? undefined : 'تاریخ شمسی'}
        aria-invalid={error ? true : undefined}
        aria-describedby={error ? errorId : undefined}
        data-valid={error ? 'false' : 'true'}
        onChange={(event) => {
          const raw = event.target.value
          const parsed = parseDateField(raw)
          if (parsed.error) {
            setDraft({
              baseValue: value,
              token: resetToken,
              text: raw,
              error: parsed.error,
            })
            onValidityChange?.(false, parsed.error)
            return
          }
          setDraft({
            baseValue: value,
            token: resetToken,
            text: parsed.display,
            error: null,
          })
          onValidityChange?.(true, null)
          onChange(parsed.utcStart)
        }}
        className={cn(
          'h-11 text-left font-mono',
          error && 'border-destructive'
        )}
      />
      {error && (
        <p
          id={errorId}
          role='alert'
          className='text-destructive text-xs leading-5'
        >
          {error}
        </p>
      )}
    </div>
  )
}

/** Jalali date+time picker storing an exact UTC instant and displaying Tehran time. */
export function JalaliDateTimePicker({
  id,
  name,
  label,
  value,
  onChange,
  onValidityChange,
  resetToken = 0,
  disabled,
  required,
  placeholder = '1405/09/30 13:30',
  className,
}: SinglePickerProps) {
  const generatedId = useId()
  const inputId = id ?? generatedId
  const errorId = `${inputId}-error`
  const [draft, setDraft] = useState<Draft | null>(null)
  const active =
    draft && draft.baseValue === value && draft.token === resetToken
      ? draft
      : null
  const display = active ? active.text : safeTehranDateTime(value)
  const error = active?.error ?? null

  return (
    <div className={cn('grid min-w-0 gap-1.5', className)}>
      {label && (
        <label htmlFor={inputId} className='text-sm font-medium'>
          {label}
        </label>
      )}
      <Input
        id={inputId}
        name={name}
        type='text'
        dir='ltr'
        inputMode='numeric'
        autoComplete='off'
        disabled={disabled}
        required={required}
        placeholder={placeholder}
        value={display}
        aria-label={label ? undefined : 'تاریخ و ساعت شمسی'}
        aria-invalid={error ? true : undefined}
        aria-describedby={error ? errorId : undefined}
        data-valid={error ? 'false' : 'true'}
        onChange={(event) => {
          const raw = event.target.value
          if (raw.trim() === '') {
            setDraft({
              baseValue: value,
              token: resetToken,
              text: '',
              error: null,
            })
            onValidityChange?.(true, null)
            onChange(null)
            return
          }
          const parsed = parseJalaliDateTimeInput(raw)
          if (parsed.error || !parsed.utc) {
            const message = parsed.error ?? DATETIME_ERROR
            setDraft({
              baseValue: value,
              token: resetToken,
              text: raw,
              error: message,
            })
            onValidityChange?.(false, message)
            return
          }
          const normalized = safeTehranDateTime(parsed.utc)
          setDraft({
            baseValue: value,
            token: resetToken,
            text: normalized,
            error: null,
          })
          onValidityChange?.(true, null)
          onChange(parsed.utc)
        }}
        className={cn(
          'h-11 text-left font-mono',
          error && 'border-destructive'
        )}
      />
      {error && (
        <p
          id={errorId}
          role='alert'
          className='text-destructive text-xs leading-5'
        >
          {error}
        </p>
      )}
    </div>
  )
}

export type DateRangeValue = {
  /** Inclusive UTC instant at the start of the first Tehran day. */
  from: string | null
  /** Exclusive UTC instant at the start of the day after the last Tehran day. */
  to: string | null
}

type RangeDraft = {
  baseFrom: string | null
  baseTo: string | null
  token: string | number
  fromText: string
  toText: string
  fromUtc: string | null
  toExclusiveUtc: string | null
  fromError: string | null
  toError: string | null
  rangeError: string | null
}

type RangePickerProps = {
  id?: string
  fromLabel?: string
  toLabel?: string
  value: DateRangeValue
  onChange: (value: DateRangeValue) => void
  onValidityChange?: ValidityCallback
  resetToken?: string | number
  disabled?: boolean
  className?: string
}

const RANGE_ERROR = 'تاریخ پایان نباید پیش از تاریخ شروع باشد.'

/** Inclusive Tehran date range picker with UTC half-open API semantics. */
export function JalaliDateRangePicker({
  id,
  fromLabel = 'از تاریخ',
  toLabel = 'تا تاریخ',
  value,
  onChange,
  onValidityChange,
  resetToken = 0,
  disabled,
  className,
}: RangePickerProps) {
  const generatedId = useId()
  const baseId = id ?? generatedId
  const fromId = `${baseId}-from`
  const toId = `${baseId}-to`
  const [draft, setDraft] = useState<RangeDraft | null>(null)
  const active =
    draft &&
    draft.baseFrom === value.from &&
    draft.baseTo === value.to &&
    draft.token === resetToken
      ? draft
      : null

  const propFromText = safeTehranDate(value.from)
  const propToText = (() => {
    if (!value.to) return ''
    const t = new Date(value.to).getTime()
    if (Number.isNaN(t)) return ''
    return safeTehranDate(new Date(t - 1).toISOString())
  })()

  const fromText = active ? active.fromText : propFromText
  const toText = active ? active.toText : propToText
  const fromError = active?.fromError ?? null
  const toError = active?.toError ?? null
  const rangeError = active?.rangeError ?? null

  function commit(next: {
    fromText: string
    toText: string
    fromUtc: string | null
    toExclusiveUtc: string | null
    fromError: string | null
    toError: string | null
  }) {
    let rangeErrorNext: string | null = null
    if (
      !next.fromError &&
      !next.toError &&
      next.fromUtc &&
      next.toExclusiveUtc &&
      new Date(next.fromUtc).getTime() >= new Date(next.toExclusiveUtc).getTime()
    ) {
      rangeErrorNext = RANGE_ERROR
    }
    setDraft({
      baseFrom: value.from,
      baseTo: value.to,
      token: resetToken,
      fromText: next.fromText,
      toText: next.toText,
      fromUtc: next.fromUtc,
      toExclusiveUtc: next.toExclusiveUtc,
      fromError: next.fromError,
      toError: next.toError,
      rangeError: rangeErrorNext,
    })
    const firstError =
      next.fromError ?? next.toError ?? rangeErrorNext ?? null
    onValidityChange?.(firstError === null, firstError)
    if (firstError === null) {
      onChange({ from: next.fromUtc, to: next.toExclusiveUtc })
    }
  }

  function currentFromUtc(): string | null {
    if (active) return active.fromUtc
    return value.from
  }
  function currentToUtc(): string | null {
    if (active) return active.toExclusiveUtc
    return value.to
  }

  return (
    <div className={cn('grid min-w-0 gap-1.5', className)}>
      <div className='grid min-w-0 gap-2 sm:grid-cols-2'>
        <div className='grid min-w-0 gap-1'>
          <label htmlFor={fromId} className='text-sm font-medium'>
            {fromLabel}
          </label>
          <Input
            id={fromId}
            name={`${baseId}-from`}
            type='text'
            dir='ltr'
            inputMode='numeric'
            autoComplete='off'
            disabled={disabled}
            placeholder='1403/01/01'
            value={fromText}
            aria-invalid={Boolean(fromError || rangeError)}
            aria-describedby={fromError ? `${fromId}-error` : undefined}
            data-valid={fromError || rangeError ? 'false' : 'true'}
            onChange={(event) => {
              const raw = event.target.value
              const parsed = parseDateField(raw)
              const toExclusiveUtc = currentToUtc()
              const nextFromUtc = parsed.error ? currentFromUtc() : parsed.utcStart
              const next = {
                fromText: parsed.error ? raw : raw.trim() === '' ? '' : parsed.display,
                toText: active ? active.toText : propToText,
                fromUtc: nextFromUtc,
                toExclusiveUtc,
                fromError: parsed.error,
                toError: active?.toError ?? null,
              }
              if (parsed.error) {
                commit(next)
                return
              }
              commit(next)
            }}
            className={cn(
              'h-11 text-left font-mono',
              (fromError || rangeError) && 'border-destructive'
            )}
          />
          {fromError && (
            <p
              id={`${fromId}-error`}
              role='alert'
              className='text-destructive text-xs leading-5'
            >
              {fromError}
            </p>
          )}
        </div>
        <div className='grid min-w-0 gap-1'>
          <label htmlFor={toId} className='text-sm font-medium'>
            {toLabel}
          </label>
          <Input
            id={toId}
            name={`${baseId}-to`}
            type='text'
            dir='ltr'
            inputMode='numeric'
            autoComplete='off'
            disabled={disabled}
            placeholder='1403/01/31'
            value={toText}
            aria-invalid={Boolean(toError || rangeError)}
            aria-describedby={toError ? `${toId}-error` : undefined}
            data-valid={toError || rangeError ? 'false' : 'true'}
            onChange={(event) => {
              const raw = event.target.value
              let toErrorNext: string | null = null
              let toExclusiveUtc: string | null = null
              let toTextNext = raw
              if (raw.trim() === '') {
                toTextNext = ''
              } else {
                const parsed = parseJalaliDate(raw)
                if (!parsed) {
                  toErrorNext = DATE_ERROR
                  toTextNext = raw
                } else {
                  const nextStart = jalaliNextDayStartUtc(
                    parsed.jy,
                    parsed.jm,
                    parsed.jd
                  )
                  if (!nextStart) {
                    toErrorNext = DATE_ERROR
                  } else {
                    toExclusiveUtc = nextStart
                    toTextNext = formatJalaliDate(parsed)
                  }
                }
              }
              const next = {
                fromText: active ? active.fromText : propFromText,
                toText: toTextNext,
                fromUtc: currentFromUtc(),
                toExclusiveUtc,
                fromError: active?.fromError ?? null,
                toError: toErrorNext,
              }
              commit(next)
            }}
            className={cn(
              'h-11 text-left font-mono',
              (toError || rangeError) && 'border-destructive'
            )}
          />
          {toError && (
            <p
              id={`${toId}-error`}
              role='alert'
              className='text-destructive text-xs leading-5'
            >
              {toError}
            </p>
          )}
        </div>
      </div>
      {rangeError && (
        <p role='alert' className='text-destructive text-xs leading-5'>
          {rangeError}
        </p>
      )}
    </div>
  )
}
