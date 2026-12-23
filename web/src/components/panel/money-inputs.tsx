import { useId, useState } from 'react'
import { cn } from '@/lib/utils'
import { Input } from '@/components/ui/input'
import {
  formatMoneyDisplay,
  groupThousands,
  isValidMoneyValue,
  parseMoneyInput,
} from '@/shared/money.ts'
import { parseIdentifierDigits, parseIntegerText } from '@/shared/digits.ts'

type ValidityCallback = (valid: boolean, error: string | null) => void

type MoneyInputProps = {
  id?: string
  name?: string
  value: string
  onValueChange: (value: string) => void
  onValidityChange?: ValidityCallback
  resetToken?: string | number
  disabled?: boolean
  required?: boolean
  showErrors?: boolean
  placeholder?: string
  className?: string
  'aria-label'?: string
}

type Draft = {
  baseValue: string
  token: string | number
  text: string
  error: string | null
}

export function MoneyInput({
  id,
  name,
  value,
  onValueChange,
  onValidityChange,
  resetToken = 0,
  disabled,
  required,
  showErrors = false,
  placeholder = '0',
  className,
  'aria-label': ariaLabel,
}: MoneyInputProps) {
  const generatedId = useId()
  const inputId = id ?? generatedId
  const errorId = `${inputId}-error`
  const [draft, setDraft] = useState<Draft | null>(null)
  const active =
    draft && draft.baseValue === value && draft.token === resetToken
      ? draft
      : null
  const display = active
    ? active.text
    : value && isValidMoneyValue(value)
      ? groupThousands(value)
      : ''
  const requiredError =
    showErrors && required && !active && value === ''
      ? 'وارد کردن مبلغ الزامی است.'
      : null
  const error = active?.error ?? requiredError

  return (
    <div className={cn('grid min-w-0 gap-1.5', className)}>
      <div className='relative min-w-0'>
        <Input
          id={inputId}
          name={name}
          type='text'
          dir='ltr'
          inputMode='numeric'
          autoComplete='off'
          required={required}
          disabled={disabled}
          placeholder={placeholder}
          value={display}
          aria-label={ariaLabel}
          aria-invalid={error ? true : undefined}
          aria-describedby={error ? errorId : undefined}
          data-valid={error ? 'false' : 'true'}
          onChange={(event) => {
            const raw = event.target.value
            const parsed = parseMoneyInput(raw)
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
            onValueChange(parsed.value ?? '')
          }}
          className={cn(
            'h-11 pe-14 text-left font-mono',
            error && 'border-destructive aria-invalid:border-destructive'
          )}
        />
        <span
          aria-hidden='true'
          className='text-muted-foreground pointer-events-none absolute inset-y-0 end-3 flex items-center text-xs'
        >
          ریال
        </span>
      </div>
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

export function MoneyDisplay({
  value,
  className,
}: {
  value: string
  className?: string
}) {
  const text = formatMoneyDisplay(value)
  return (
    <span
      dir='ltr'
      data-testid='money-display'
      className={cn('inline-block font-mono whitespace-nowrap', className)}
    >
      {text}
    </span>
  )
}

type NumberInputProps = {
  id?: string
  name?: string
  value: string
  onValueChange: (value: string) => void
  onValidityChange?: ValidityCallback
  resetToken?: string | number
  maxLength?: number
  disabled?: boolean
  required?: boolean
  showErrors?: boolean
  placeholder?: string
  className?: string
  'aria-label'?: string
}

/** Text-like number input that normalizes digits and preserves leading zeros. */
export function NumberInput({
  id,
  name,
  value,
  onValueChange,
  onValidityChange,
  resetToken = 0,
  maxLength = 40,
  disabled,
  required = false,
  showErrors = false,
  placeholder,
  className,
  'aria-label': ariaLabel,
}: NumberInputProps) {
  const generatedId = useId()
  const inputId = id ?? generatedId
  const errorId = `${inputId}-error`
  const [draft, setDraft] = useState<Draft | null>(null)
  const active =
    draft && draft.baseValue === value && draft.token === resetToken
      ? draft
      : null
  const display = active ? active.text : value
  const requiredError =
    showErrors && required && !active && value === ''
      ? 'وارد کردن این مقدار الزامی است.'
      : null
  const error = active?.error ?? requiredError

  return (
    <div className={cn('grid min-w-0 gap-1.5', className)}>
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
        aria-label={ariaLabel}
        aria-invalid={error ? true : undefined}
        aria-describedby={error ? errorId : undefined}
        data-valid={error ? 'false' : 'true'}
        onChange={(event) => {
          const raw = event.target.value
          const parsed = parseIntegerText(raw, { maxLength })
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
          onValueChange(parsed.value ?? '')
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

type IdentifierMode = 'digits' | 'otp' | 'national-id' | 'mobile' | 'card'

type IdentifierInputProps = {
  id?: string
  name?: string
  mode?: IdentifierMode
  value: string
  onValueChange: (value: string) => void
  onValidityChange?: ValidityCallback
  resetToken?: string | number
  maxLength?: number
  disabled?: boolean
  required?: boolean
  showErrors?: boolean
  placeholder?: string
  className?: string
  'aria-label'?: string
}

const identifierRules: Record<
  IdentifierMode,
  { exactLength?: number; maxLength: number; label: string }
> = {
  digits: { maxLength: 40, label: 'شناسه' },
  otp: { exactLength: 6, maxLength: 6, label: 'کد یک‌بارمصرف' },
  'national-id': { exactLength: 10, maxLength: 10, label: 'کد ملی' },
  mobile: { exactLength: 11, maxLength: 11, label: 'شماره موبایل' },
  card: { exactLength: 16, maxLength: 16, label: 'شماره کارت' },
}

/** Digit identifier input; never adds grouping separators and preserves leading zeros. */
export function IdentifierInput({
  id,
  name,
  mode = 'digits',
  value,
  onValueChange,
  onValidityChange,
  resetToken = 0,
  maxLength,
  disabled,
  required = false,
  showErrors = false,
  placeholder,
  className,
  'aria-label': ariaLabel,
}: IdentifierInputProps) {
  const generatedId = useId()
  const inputId = id ?? generatedId
  const errorId = `${inputId}-error`
  const rules = identifierRules[mode]
  const limit = maxLength ?? rules.maxLength
  const [draft, setDraft] = useState<Draft | null>(null)
  const active =
    draft && draft.baseValue === value && draft.token === resetToken
      ? draft
      : null
  const display = active ? active.text : value
  const requiredError =
    showErrors && required && !active && value === ''
      ? 'وارد کردن این مقدار الزامی است.'
      : null
  const error = active?.error ?? requiredError

  return (
    <div className={cn('grid min-w-0 gap-1.5', className)}>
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
        aria-label={ariaLabel}
        aria-invalid={error ? true : undefined}
        aria-describedby={error ? errorId : undefined}
        data-valid={error ? 'false' : 'true'}
        onChange={(event) => {
          const raw = event.target.value
          if (raw.trim() === '') {
            setDraft(null)
            onValidityChange?.(true, null)
            onValueChange('')
            return
          }
          const parsed = parseIdentifierDigits(raw, {
            maxLength: limit,
          })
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
          const digits = parsed.value ?? ''
          if (
            rules.exactLength !== undefined &&
            digits.length !== rules.exactLength
          ) {
            const message = `${rules.label} باید دقیقاً ${rules.exactLength} رقم باشد.`
            setDraft({
              baseValue: value,
              token: resetToken,
              text: digits,
              error: message,
            })
            onValidityChange?.(false, message)
            return
          }
          setDraft({
            baseValue: value,
            token: resetToken,
            text: digits,
            error: null,
          })
          onValidityChange?.(true, null)
          onValueChange(digits)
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
