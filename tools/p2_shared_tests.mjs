import assert from 'node:assert/strict'
import {
  digitsOnly,
  normalizeDigits,
  normalizeSearchText,
  parseIdentifierDigits,
  parseIntegerText,
} from '../web/src/shared/digits.ts'
import {
  formatMoneyDisplay,
  groupThousands,
  isValidMoneyValue,
  parseMoneyInput,
} from '../web/src/shared/money.ts'
import {
  formatTehranDate,
  formatTehranDateTime,
  isLeapJalaliYear,
  isValidJalaliDate,
  jalaliDayRangeUtc,
  jalaliDayStartUtc,
  parseJalaliDate,
  parseJalaliDateTimeInput,
  tehranJalaliParts,
  toGregorian,
  toJalali,
} from '../web/src/shared/jalali.ts'
import {
  clearPersistedFilters,
  filterScopeKey,
  loadPersistedFilters,
  persistFilters,
} from '../web/src/shared/filter-persistence.ts'
import {
  defaultUsersFilterState,
  recipientTableRegistry,
  registryHasValidDetailsColumn,
  usersFilterToPersisted,
  usersFilterToQuery,
  usersStateFromPersisted,
  usersTableRegistry,
  validateUsersFilterValue,
} from '../web/src/shared/table-registry.ts'
import {
  ADMIN_PERMISSION_LABELS,
  IDENTITY_STATUS_LABELS,
  adminPermissionLabel,
  buildRecipientPayload,
  canReviewIdentity,
  contactDisplayName,
  contactsQuery,
  documentKindLabel,
  errorStatus,
  formatBytes,
  giftStatusLabel,
  identityDecisionResultMessage,
  identityReadiness,
  identityStatusLabel,
  importMappingFromInput,
  importRowStatusLabel,
  importStrategyLabel,
  parseManualRecipients,
  recipientSourceLabel,
} from '../web/src/shared/p3.ts'
import {
  authErrorMessage,
  formatCountdown,
  remainingSeconds,
} from '../web/src/shared/auth.ts'
import * as authShared from '../web/src/shared/auth.ts'
import { otpSettingsSchema } from '../web/src/stores/auth-store.ts'

function memoryStorage() {
  const map = new Map()
  return {
    getItem: (key) => (map.has(key) ? map.get(key) : null),
    setItem: (key, value) => map.set(key, String(value)),
    removeItem: (key) => map.delete(key),
    dump: () => new Map(map),
  }
}

// P2-06: digits normalization, leading zeros, exact integer strings.
assert.equal(normalizeDigits('۰۱۲۳۴۵۶۷۸۹ ٠١٢٣٤٥٦٧٨٩ 0123456789'), '0123456789 0123456789 0123456789')
assert.equal(digitsOnly('۰۰۴۲'), '0042')
assert.equal(parseIntegerText('۰۰۴۲').value, '0042')
assert.equal(parseIntegerText('-120').value, null)
assert.ok(parseIntegerText('-120').error)
assert.equal(parseIntegerText('12.3').value, null)
assert.equal(parseIntegerText('12a').value, null)
assert.equal(parseIntegerText('1 234_567').value, '1234567')
assert.equal(parseIdentifierDigits('۰۰۱۲۳۴').value, '001234')
assert.equal(parseIdentifierDigits('001234').value, '001234')
assert.equal(parseIdentifierDigits('12ab').value, null)
assert.ok(parseIdentifierDigits('12ab').error)
assert.equal(parseIdentifierDigits('123456', { exactLength: 4 }).value, null)
assert.equal(normalizeSearchText('  علي\u200cرضا  كاظمي  '), 'علی رضا کاظمی')
assert.equal(normalizeSearchText('۱۲۳ ۴۵۶'), '123 456')

assert.equal(groupThousands('1234567'), '1,234,567')
assert.equal(groupThousands('123'), '123')
assert.deepEqual(parseMoneyInput('۱۲۳۴۵۶۷'), {
  value: '1234567',
  display: '1,234,567',
  error: null,
})
assert.deepEqual(parseMoneyInput('١٬٢٣٤٬٥٦٧ ریال'), {
  value: null,
  display: '١٬٢٣٤٬٥٦٧ ریال',
  error: 'مبلغ باید عدد صحیح ریالی بدون اعشار یا علامت باشد.',
})
assert.equal(parseMoneyInput('1,234,567 ریال').value, null)
assert.equal(parseMoneyInput(' 1,234,567 ').value, '1234567')
assert.equal(parseMoneyInput('١٢٣،٤٥٦').display, '123,456')
const huge = '1234567890123456789012345'
assert.equal(parseMoneyInput(huge).value, huge)
assert.equal(parseMoneyInput(huge).display, '1,234,567,890,123,456,789,012,345')
assert.equal(parseMoneyInput('12.5').value, null)
assert.ok(parseMoneyInput('12.5').error)
assert.equal(parseMoneyInput('-120').value, null)
assert.equal(parseMoneyInput('12a').value, null)
assert.equal(parseMoneyInput('').value, null)
assert.equal(parseMoneyInput('0').value, '0')
assert.equal(formatMoneyDisplay('001234567'), '1,234,567 ریال')
assert.equal(formatMoneyDisplay(huge), '1,234,567,890,123,456,789,012,345 ریال')
assert.equal(formatMoneyDisplay('abc'), '—')
assert.equal(isValidMoneyValue('1234567'), true)
// deletion through formatting: removing one digit from grouped input stays exact.
const deletion = parseMoneyInput('1,234,567'.slice(0, -1))
assert.equal(deletion.value, '123456')

// P2-07: Jalali leap year, midnight, Tehran display, UTC storage, date-only range.
assert.equal(isLeapJalaliYear(1403), true)
assert.equal(isLeapJalaliYear(1402), false)
assert.equal(isLeapJalaliYear(1404), false)
assert.equal(isValidJalaliDate(1403, 12, 30), true)
assert.equal(isValidJalaliDate(1402, 12, 30), false)
assert.equal(isValidJalaliDate(1405, 12, 30), false)
// Cycle-end years must apply the 33-year drag adjustment (1209 non-leap, 1210 leap).
assert.equal(isLeapJalaliYear(1209), false)
assert.equal(isLeapJalaliYear(1210), true)
assert.equal(isValidJalaliDate(1209, 12, 30), false)
assert.equal(isValidJalaliDate(1210, 12, 30), true)
for (let jy = 1200; jy <= 1500; jy += 1) {
  const leap = isLeapJalaliYear(jy)
  assert.equal(isValidJalaliDate(jy, 12, 30), leap, `leap validity ${jy}`)
  for (const jd of [1, leap ? 30 : 29]) {
    const g = toGregorian(jy, 12, jd)
    assert.deepEqual(toJalali(g.gy, g.gm, g.gd), { jy, jm: 12, jd })
  }
  const gEnd = toGregorian(jy, 12, leap ? 30 : 29)
  const next = new Date(Date.UTC(gEnd.gy, gEnd.gm - 1, gEnd.gd + 1))
  assert.deepEqual(
    toJalali(next.getUTCFullYear(), next.getUTCMonth() + 1, next.getUTCDate()),
    { jy: jy + 1, jm: 1, jd: 1 },
    `next Nowruz ${jy}`
  )
}
assert.deepEqual(parseJalaliDate('۱۴۰۳/۱۲/۳۰'), { jy: 1403, jm: 12, jd: 30 })
assert.deepEqual(parseJalaliDate('١٤٠٣-٠١-٠١'), { jy: 1403, jm: 1, jd: 1 })
assert.equal(parseJalaliDate('1402/12/30'), null)
assert.equal(parseJalaliDate('1403/13/01'), null)
assert.deepEqual(toGregorian(1403, 12, 30), { gy: 2025, gm: 3, gd: 20 })
assert.deepEqual(toJalali(2025, 3, 20), { jy: 1403, jm: 12, jd: 30 })
assert.deepEqual(toGregorian(1403, 1, 1), { gy: 2024, gm: 3, gd: 20 })
assert.deepEqual(toGregorian(1405, 1, 1), { gy: 2026, gm: 3, gd: 21 })

assert.equal(jalaliDayStartUtc(1403, 1, 1), '2024-03-19T20:30:00.000Z')
assert.deepEqual(jalaliDayRangeUtc(1403, 1, 1), {
  start: '2024-03-19T20:30:00.000Z',
  end: '2024-03-20T20:30:00.000Z',
})
// Tehran midnight is still the previous UTC Gregorian/Jalali day; display must not shift.
assert.equal(formatTehranDate('2024-03-19T20:30:00.000Z'), '1403/01/01')
assert.equal(formatTehranDateTime('2024-03-19T20:30:00.000Z'), '1403/01/01 00:00:00')
assert.equal(formatTehranDate('2024-03-20T00:00:00.000Z'), '1403/01/01')
assert.equal(formatTehranDateTime('2024-03-20T00:00:00.000Z'), '1403/01/01 03:30:00')
assert.equal(formatTehranDate('2026-12-21T10:00:00.000Z'), '1405/09/30')
assert.equal(tehranJalaliParts('2026-12-21T10:00:00.000Z').hour, 13)
assert.equal(tehranJalaliParts('2026-12-21T10:00:00.000Z').minute, 30)
assert.deepEqual(parseJalaliDateTimeInput('۱۴۰۵/۰۹/۳۰ ۱۳:۳۰'), {
  utc: '2026-12-21T10:00:00.000Z',
  error: null,
})
assert.deepEqual(parseJalaliDateTimeInput('١٤٠٣/٠١/٠١ ٠٠:٠٠:٠٠'), {
  utc: '2024-03-19T20:30:00.000Z',
  error: null,
})
assert.equal(parseJalaliDateTimeInput('1403/01/01 24:00:00').utc, null)
assert.ok(parseJalaliDateTimeInput('1403/01/01 24:00:00').error)
assert.equal(parseJalaliDateTimeInput('1402/12/30 10:00:00').utc, null)
assert.equal(parseJalaliDateTimeInput('1403/01/01').utc, null)

// P2-08: scoped filter persistence and validation.
const baseScope = {
  actorId: 'actor-1',
  accountId: 'account-1',
  supportId: null,
  role: 'admin',
  tableId: 'admin-users',
  generation: 'abc123',
}
const allowed = usersTableRegistry.allowedPersistenceKeys
const storage = memoryStorage()
persistFilters(
  baseScope,
  { q: '۱۲۳', status: 'new', page: '3', evil: 'x', dir: '' },
  allowed,
  storage
)
assert.deepEqual(loadPersistedFilters(baseScope, allowed, undefined, storage), {
  q: '۱۲۳',
  status: 'new',
})
assert.deepEqual(
  loadPersistedFilters(
    { ...baseScope, generation: 'other' },
    allowed,
    undefined,
    storage
  ),
  {}
)
assert.deepEqual(
  loadPersistedFilters(
    { ...baseScope, actorId: 'actor-2' },
    allowed,
    undefined,
    storage
  ),
  {}
)
assert.deepEqual(
  loadPersistedFilters(
    { ...baseScope, accountId: 'account-2' },
    allowed,
    undefined,
    storage
  ),
  {}
)
assert.deepEqual(
  loadPersistedFilters(
    { ...baseScope, tableId: 'other-table' },
    allowed,
    undefined,
    storage
  ),
  {}
)
assert.deepEqual(
  loadPersistedFilters(
    { ...baseScope, role: 'customer' },
    allowed,
    undefined,
    storage
  ),
  {}
)
assert.notEqual(
  filterScopeKey(baseScope),
  filterScopeKey({ ...baseScope, generation: 'other' })
)
const invalidStorage = memoryStorage()
invalidStorage.setItem(
  filterScopeKey(baseScope),
  JSON.stringify({
    version: 1,
    filters: { q: 'ok', status: 'bogus', created_from: 'not-a-date', sort: 'id' },
  })
)
assert.deepEqual(
  loadPersistedFilters(
    baseScope,
    allowed,
    validateUsersFilterValue,
    invalidStorage
  ),
  { q: 'ok' }
)
invalidStorage.setItem(filterScopeKey(baseScope), '{corrupt')
assert.deepEqual(loadPersistedFilters(baseScope, allowed, undefined, invalidStorage), {})
clearPersistedFilters(baseScope, storage)
assert.deepEqual(loadPersistedFilters(baseScope, allowed, undefined, storage), {})

// P2-09/P2-10: registry shapes, five cards, details last, exact three-column exception.
assert.equal(usersTableRegistry.stats.length, 5)
assert.equal(
  usersTableRegistry.stats.filter((card) => !card.informational).length,
  4
)
assert.equal(registryHasValidDetailsColumn(usersTableRegistry), true)
assert.equal(
  usersTableRegistry.columns[usersTableRegistry.columns.length - 1].id,
  'actions'
)
assert.equal(
  usersTableRegistry.columns[
    usersTableRegistry.columns.length - 1
  ].holdsDetails,
  true
)
assert.equal(
  usersTableRegistry.columns.filter((column) => column.holdsDetails).length,
  1
)
assert.equal(recipientTableRegistry.detailsException, true)
assert.equal(recipientTableRegistry.columns.length, 3)
assert.deepEqual(
  recipientTableRegistry.columns.map((column) => column.id),
  ['recipient', 'status', 'last_report']
)
assert.equal(
  recipientTableRegistry.columns.some((column) => column.holdsDetails),
  false
)
assert.equal(registryHasValidDetailsColumn(recipientTableRegistry), false)
const searchField = usersTableRegistry.filters.find((field) => field.type === 'search')
assert.ok(searchField)
assert.ok(searchField.searchableColumns.includes('created_at'))
assert.ok(searchField.searchableColumns.includes('label'))
assert.ok(usersTableRegistry.filters.some((field) => field.type === 'select'))
assert.ok(usersTableRegistry.filters.some((field) => field.type === 'dateRange'))

const filterState = {
  ...defaultUsersFilterState,
  page: 3,
  q: '  حساب 1111 ',
  status: 'new',
  createdFrom: '2026-11-01T00:00:00.000Z',
  createdTo: '2026-12-01T00:00:00.000Z',
  sort: 'label',
  dir: 'asc',
}
assert.deepEqual(usersFilterToQuery(filterState), {
  sort: 'label',
  dir: 'asc',
  page: '3',
  per_page: '10',
  q: 'حساب 1111',
  status: 'new',
  created_from: '2026-11-01T00:00:00.000Z',
  created_to: '2026-12-01T00:00:00.000Z',
})
const persisted = usersFilterToPersisted(filterState)
assert.equal('page' in persisted, false)
assert.equal('q' in persisted, true)
assert.deepEqual(usersStateFromPersisted(persisted), {
  ...filterState,
  page: 1,
  q: 'حساب 1111',
  createdFrom: '2026-11-01T00:00:00.000Z',
  createdTo: '2026-12-01T00:00:00.000Z',
  sort: 'label',
  dir: 'asc',
})
assert.deepEqual(
  usersFilterToQuery(defaultUsersFilterState),
  { sort: 'created_at', dir: 'desc', page: '1', per_page: '10' }
)
assert.deepEqual(usersStateFromPersisted({ status: 'bogus', q: 'x' }), {
  ...defaultUsersFilterState,
  q: 'x',
})

// P3-01..P3-09 shared helpers: labels, readiness, recipient payloads, import mapping.
assert.equal(Object.keys(IDENTITY_STATUS_LABELS).length, 4)
assert.equal(identityStatusLabel('submitted'), 'در انتظار بررسی')
assert.equal(identityStatusLabel('approved'), 'تأییدشده')
assert.equal(identityStatusLabel('incomplete'), 'تکمیل‌نشده')
assert.equal(identityStatusLabel('rejected'), 'ردشده')
assert.equal(identityStatusLabel(null), 'نامشخص')
assert.equal(identityStatusLabel('bogus'), 'نامشخص')
assert.equal(Object.keys(ADMIN_PERMISSION_LABELS).length, 6)
assert.equal(adminPermissionLabel('identity.review'), 'بررسی احراز هویت')
assert.equal(adminPermissionLabel('contacts.restore'), 'بازیابی مخاطبین حذف‌شده')
assert.equal(adminPermissionLabel('unknown.perm'), 'unknown.perm')
assert.equal(documentKindLabel('national_id_card'), 'تصویر کارت ملی')
assert.equal(documentKindLabel('birth_certificate'), 'تصویر شناسنامه')
assert.equal(documentKindLabel('other'), 'other')
assert.equal(importRowStatusLabel('conflict'), 'موجود در مخاطبین')
assert.equal(importStrategyLabel('replace'), 'جایگزینی اطلاعات موجود')
assert.equal(recipientSourceLabel('notebook'), 'دفترچه')
assert.equal(recipientSourceLabel('contact'), 'مخاطب')
assert.equal(recipientSourceLabel('manual'), 'دستی')
assert.equal(recipientSourceLabel('other'), 'other')
assert.equal(giftStatusLabel('issued'), 'صادرشده')
assert.equal(giftStatusLabel('already_issued'), 'قبلاً صادر شده')
assert.equal(giftStatusLabel('configuration_missing'), 'پیکربندی مبلغ هدیه تنظیم نشده است')
assert.equal(giftStatusLabel('disabled'), 'حساب غیرفعال است')
assert.equal(giftStatusLabel('not_eligible'), 'حساب واجد شرایط نیست')
assert.equal(giftStatusLabel('other'), 'other')

assert.equal(
  identityDecisionResultMessage('reject', { status: 'rejected' }),
  'پرونده رد شد و دلیل برای مشتری ثبت شد.'
)
assert.match(
  identityDecisionResultMessage('approve', {
    status: 'approved',
    gift: { status: 'issued', credit_issued: true },
  }),
  /اعتبار هدیه صادر شد/
)
assert.match(
  identityDecisionResultMessage('approve', {
    status: 'approved',
    gift: { status: 'already_issued', credit_issued: false },
  }),
  /اعتبار هدیه صادر نشد/
)
assert.match(
  identityDecisionResultMessage('approve', {
    status: 'approved',
    gift: { status: 'configuration_missing', credit_issued: false },
  }),
  /پیکربندی مبلغ هدیه تنظیم نشده است/
)
assert.equal(
  identityDecisionResultMessage('approve', { status: 'approved' }),
  'پرونده تأیید شد.'
)

assert.deepEqual(
  parseManualRecipients(' 09120000000\n۰۹۱۲۰۰۰۰۰۰۱, 09120000002، ;  '),
  ['09120000000', '۰۹۱۲۰۰۰۰۰۰۱', '09120000002']
)
assert.deepEqual(parseManualRecipients('\n , ; '), [])
assert.deepEqual(importMappingFromInput({}), undefined)
assert.deepEqual(
  importMappingFromInput({ mobile: '  ', first_name: '', last_name: '\t' }),
  undefined
)
assert.deepEqual(
  importMappingFromInput({
    mobile: ' شماره تماس ',
    first_name: '',
    last_name: ' نام خانوادگی ',
  }),
  { mobile: 'شماره تماس', last_name: 'نام خانوادگی' }
)

assert.equal(contactsQuery({}), '')
assert.equal(
  contactsQuery({
    q: ' 0912 ',
    notebookId: 'nb-1',
    includeDeleted: true,
    page: 2,
    perPage: 50,
  }),
  'q=0912&notebook_id=nb-1&include_deleted=1&page=2&per_page=50'
)
const persianQuery = contactsQuery({ q: '۱۲۳ ۴۵۶' })
assert.equal(new URLSearchParams(persianQuery).get('q'), '۱۲۳ ۴۵۶')
assert.equal(
  contactsQuery({ page: 0, perPage: -1 }),
  ''
)
assert.equal(
  contactsQuery({ page: 1.5, perPage: Number.NaN }),
  ''
)
assert.equal(contactsQuery({ includeDeleted: false, notebookId: '' }), '')

assert.equal(contactDisplayName({ first_name: 'علی', last_name: 'رضایی' }), 'علی رضایی')
assert.equal(contactDisplayName({ first_name: 'علی', last_name: null }), 'علی')
assert.equal(contactDisplayName({ first_name: '  ', last_name: '' }), '')
assert.equal(formatBytes(0), '0 بایت')
assert.equal(formatBytes(1023), '1023 بایت')
assert.equal(formatBytes(1024), '1.0 کیلوبایت')
assert.equal(formatBytes(5 * 1024 * 1024), '5.0 مگابایت')
assert.equal(formatBytes(-1), '—')
assert.equal(formatBytes(Number.NaN), '—')

const reviewerSession = {
  role: 'admin',
  support_id: null,
  admin_permissions: ['identity.review'],
}
assert.equal(canReviewIdentity(reviewerSession), true)
assert.equal(canReviewIdentity({ ...reviewerSession, admin_permissions: [] }), false)
assert.equal(canReviewIdentity({ ...reviewerSession, support_id: 'support-1' }), false)
assert.equal(canReviewIdentity({ ...reviewerSession, role: 'customer' }), false)

const completeIdentity = {
  first_name: 'علی',
  family_name: 'رضایی',
  national_id: '0123456789',
  birth_certificate_number: '123456',
  address: 'نشانی آزمایشی',
  birth_date: '1990-01-01',
  bank_card_masked: '6037-****-****-1234',
  mobile_verified: true,
  documents: [
    { kind: 'national_id_card' },
    { kind: 'birth_certificate' },
  ],
}
assert.deepEqual(identityReadiness(completeIdentity), {
  fieldsComplete: true,
  documentsComplete: true,
  mobileVerified: true,
  ready: true,
})
assert.deepEqual(identityReadiness({ ...completeIdentity, address: '' }), {
  fieldsComplete: false,
  documentsComplete: true,
  mobileVerified: true,
  ready: false,
})
assert.deepEqual(
  identityReadiness({
    ...completeIdentity,
    documents: [{ kind: 'national_id_card' }],
  }),
  { fieldsComplete: true, documentsComplete: false, mobileVerified: true, ready: false }
)
assert.deepEqual(
  identityReadiness({ ...completeIdentity, mobile_verified: false }),
  { fieldsComplete: true, documentsComplete: true, mobileVerified: false, ready: false }
)

assert.deepEqual(
  buildRecipientPayload({
    notebookIds: [' nb-1 ', 'nb-1', '', 'nb-2'],
    contactIds: ['c-1', ' c-1 ', 'c-2'],
    manual: [' 09120000000 ', '', '09120000000'],
  }),
  {
    notebook_ids: ['nb-1', 'nb-2'],
    contact_ids: ['c-1', 'c-2'],
    manual: ['09120000000', '09120000000'],
  }
)
assert.deepEqual(
  buildRecipientPayload({ notebookIds: [], contactIds: [], manual: [] }),
  { notebook_ids: [], contact_ids: [], manual: [] }
)
assert.equal(errorStatus(new Error('403')), '403')
assert.equal(errorStatus('403'), '')
assert.equal(errorStatus(null), '')

assert.match(authErrorMessage('419', 'register'), /نشست منقضی شده است/)
assert.match(authErrorMessage('429', 'recovery'), /تعداد درخواست‌ها زیاد است/)
assert.match(authErrorMessage('503', 'register'), /سرویس پیامک در دسترس نیست/)
assert.match(authErrorMessage('409', 'register'), /قبلاً ثبت شده است/)
assert.match(authErrorMessage('409', 'recovery-verify'), /قابل بازیابی نیست/)
assert.match(authErrorMessage('422', 'recovery'), /اطلاعات واردشده معتبر نیست/)
assert.match(authErrorMessage('401', 'register-verify'), /کد نادرست یا منقضی است/)
assert.match(authErrorMessage('401', 'recovery'), /درخواست ثبت‌نام یا بازیابی معتبر نیست/)
assert.match(authErrorMessage('500', 'register'), /ارتباط با سرور برقرار نشد/)
assert.equal(remainingSeconds(120000, 100000), 20)
assert.equal(remainingSeconds(120200, 100000), 21)
assert.equal(remainingSeconds(90000, 100000), 0)
assert.equal(remainingSeconds(Number.NaN, 1), 0)
assert.equal(formatCountdown(0), '0:00')
assert.equal(formatCountdown(65), '1:05')
assert.equal(formatCountdown(-5), '0:00')
assert.equal(formatCountdown(59.9), '0:59')

// P3 OTP delivery settings: mode/template schema and conditional request payloads.
const otpTextSettings = {
  from: '500010',
  mode: 'text',
  pattern_id: 1891,
  variable: 'verification-code',
  format: 'string',
  template: 'کد ورود شما: {code}',
}
const parsedOtpSettings = otpSettingsSchema.parse(otpTextSettings)
assert.equal(parsedOtpSettings.mode, 'text')
assert.equal(parsedOtpSettings.template, 'کد ورود شما: {code}')
assert.equal(parsedOtpSettings.variable, 'verification-code')
assert.equal(
  otpSettingsSchema.safeParse({ ...otpTextSettings, mode: 'voice' }).success,
  false
)
assert.equal(
  otpSettingsSchema.safeParse({ ...otpTextSettings, template: '' }).success,
  false
)
const { template: _omittedTemplate, ...withoutTemplate } = otpTextSettings
assert.equal(otpSettingsSchema.safeParse(withoutTemplate).success, false)

assert.equal(typeof authShared.otpSettingsPayload, 'function')
assert.deepEqual(
  authShared.otpSettingsPayload({
    mode: 'pattern',
    from: '500010',
    variable: 'login-code',
    pattern_id: '77',
    format: 'object',
    template: 'باید در حالت الگو حذف شود: {code}',
  }),
  {
    mode: 'pattern',
    from: '500010',
    variable: 'login-code',
    pattern_id: '77',
    format: 'object',
  }
)
assert.deepEqual(
  authShared.otpSettingsPayload({
    mode: 'text',
    from: '500010',
    variable: 'login-code',
    template: 'کد تایید شما: {code}',
    pattern_id: '12',
    format: 'string',
  }),
  {
    mode: 'text',
    from: '500010',
    variable: 'login-code',
    template: 'کد تایید شما: {code}',
  }
)
assert.throws(
  () =>
    authShared.otpSettingsPayload({
      mode: 'text',
      from: '500010',
      variable: 'verification-code',
      template: 'بدون جایگزین کد',
    }),
  /422/
)
assert.throws(
  () =>
    authShared.otpSettingsPayload({
      mode: 'voice',
      from: '500010',
      variable: 'verification-code',
      template: 'کد: {code}',
    }),
  /422/
)
assert.throws(
  () =>
    authShared.otpSettingsPayload({
      mode: 'pattern',
      from: '500010',
      variable: '',
      pattern_id: '77',
      format: 'string',
    }),
  /422/
)
assert.throws(
  () =>
    authShared.otpSettingsPayload({
      mode: 'pattern',
      from: '500010',
      variable: 'verification-code',
      pattern_id: '',
      format: 'string',
    }),
  /422/
)

console.log(
  'PASS P2-06..P2-10 + P3 shared helpers (labels, readiness, recipient payloads, contacts query, import mapping, auth errors/countdowns, OTP delivery settings)'
)
