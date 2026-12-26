// Isolated component-harness checks for shared P2-06..P2-10 base components.
// Serves tools/ui_harness build via routing; no backend or live stack involved.
import assert from 'node:assert/strict'
import path from 'node:path'
import { chromium } from '../.zeenet/local/ui-test/node_modules/playwright-core/index.mjs'

const origin = 'http://127.0.0.1:18080'
const dist = '.zeenet/local/ui-harness-dist'
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms))

async function openScenario(
  browser,
  scenario,
  width = 1280,
  height = 900,
  extraQuery = ''
) {
  const context = await browser.newContext({
    locale: 'fa-IR',
    serviceWorkers: 'block',
    viewport: { width, height },
  })
  const page = await context.newPage()
  await page.route('**/*', (route) => {
    const url = new URL(route.request().url())
    if (url.origin !== origin) return route.abort()
    if (url.pathname === '/harness/') {
      return route.fulfill({ path: path.resolve(dist, 'index.html') })
    }
    if (url.pathname.startsWith('/harness/assets/')) {
      const file = url.pathname.slice('/harness/'.length)
      if (!/^assets\/[\w.-]+$/.test(file)) return route.abort()
      return route.fulfill({ path: path.resolve(dist, file) })
    }
    return route.abort()
  })
  await page.goto(
    origin +
      '/harness/?scenario=' +
      scenario +
      (extraQuery ? '&' + extraQuery : '')
  )
  await page.evaluate(() => document.fonts.ready)
  return { context, page }
}

async function p3Requests(page) {
  return page.evaluate(() => window.__p3Harness?.requests ?? [])
}

async function p3State(page) {
  return page.evaluate(() => window.__p3Harness ?? null)
}

async function assertNoOverflow(page, label) {
  const result = await page.evaluate(() => {
    const width = innerWidth
    const offenders = []
    for (const element of document.querySelectorAll('body *')) {
      const rect = element.getBoundingClientRect()
      if (rect.width === 0 && rect.height === 0) continue
      if (rect.right > width + 1 || rect.left < -1) {
        const style = getComputedStyle(element)
        const scrollParent = element.closest(
          '[data-testid=page-stats-strip], [data-testid=table-scroll-region], [data-testid=recipient-table-scroll], [data-testid=status-counter-filter], [data-testid=money-display-scroll]'
        )
        if (scrollParent) continue
        offenders.push({
          tag: element.tagName,
          text: (element.textContent ?? '').trim().slice(0, 40),
          left: Math.round(rect.left),
          right: Math.round(rect.right),
          overflowX: style.overflowX,
        })
      }
    }
    return {
      fits: document.documentElement.scrollWidth <= width,
      scrollWidth: document.documentElement.scrollWidth,
      width,
      offenders: offenders.slice(0, 8),
    }
  })
  assert(
    result.fits && result.offenders.length === 0,
    'horizontal overflow: ' + label + ' ' + JSON.stringify(result)
  )
}

async function shot(page, name) {
  await page.screenshot({ path: '.zeenet/local/ui/' + name + '.png' })
}

async function testMoney(browser) {
  const { context, page } = await openScenario(browser, 'money', 320, 800)
  await assertNoOverflow(page, 'money 320')
  // Long nowrap rial amounts remain complete and independently reachable.
  const region = page.getByTestId('money-display-scroll')
  const bounds = await region.evaluate((node) => {
    const rect = node.getBoundingClientRect()
    const content = node.querySelector('[data-testid=money-display]')
    const style = getComputedStyle(node)
    const scrollable = node.scrollWidth > node.clientWidth
    if (scrollable) node.scrollLeft = node.scrollWidth
    return { left: rect.left, right: rect.right, width: innerWidth,
      scrollable, reached: !scrollable || node.scrollLeft > 0,
      overflow: style.overflowX, text: content.textContent }
  })
  assert.ok(bounds.left >= -1 && bounds.right <= bounds.width + 1)
  assert.equal(bounds.overflow, 'auto')
  assert.ok(bounds.reached, 'full amount reachable via isolated scroll')
  assert.equal(bounds.text, '123,456,789,012,345,678,901,234 ریال')
  await shot(page, 'p2-money-320')
  await page.setViewportSize({ width: 1280, height: 900 })
  await page.evaluate(() => document.fonts.ready)

  const amount = page.locator('#amount')
  // Required empty submit is blocked with an error under the field.
  await page.getByTestId('money-submit').click()
  await page.getByText('وارد کردن مبلغ الزامی است.', { exact: true }).waitFor()
  assert.equal(await amount.getAttribute('data-valid'), 'false')
  assert.equal(await page.getByTestId('money-submitted').innerText(), 'blocked')
  assert.equal(await page.getByTestId('money-value').innerText(), '')

  // Large Latin amount: grouped display, exact canonical string, rial suffix.
  const large = '123456789012345678901234'
  await amount.fill(large)
  assert.equal(await amount.inputValue(), '123,456,789,012,345,678,901,234')
  assert.equal(await page.getByTestId('money-value').innerText(), large)
  assert.equal(await page.getByTestId('money-valid').innerText(), 'true')
  assert.equal(await page.locator('[data-testid=money-form]').getByText('ریال', { exact: true }).count(), 1)
  await page.getByTestId('money-submit').click()
  assert.equal(
    await page.getByTestId('money-submitted').innerText(),
    'submitted:' + large
  )

  // Persian digits with thousands separators normalize to exact string.
  await amount.fill('۱۲۳٬۴۵۶٬۷۸۹')
  assert.equal(await amount.inputValue(), '123,456,789')
  assert.equal(await page.getByTestId('money-value').innerText(), '123456789')
  await page.getByTestId('money-submit').click()
  assert.equal(
    await page.getByTestId('money-submitted').innerText(),
    'submitted:123456789'
  )

  // Arabic-Indic digits.
  await amount.fill('١٢٣٤٥')
  assert.equal(await page.getByTestId('money-value').innerText(), '12345')

  // InsertText (paste-like path) and deletion to empty.
  await amount.fill('')
  await amount.focus()
  await page.keyboard.insertText('۹۸۷۶۵')
  assert.equal(await page.getByTestId('money-value').innerText(), '98765')
  await page.keyboard.press('Backspace')
  assert.equal(await page.getByTestId('money-value').innerText(), '9876')
  await amount.fill('')
  assert.equal(await page.getByTestId('money-value').innerText(), '')
  assert.equal(await page.getByTestId('money-valid').innerText(), 'true')

  // Decimal, negative and letters are rejected with visible errors and blocked submit.
  for (const bad of ['12.5', '-5', '12a', '1e3']) {
    await amount.fill(bad)
    assert.equal(await page.getByTestId('money-valid').innerText(), 'false', bad)
    assert.equal(await amount.getAttribute('data-valid'), 'false', bad)
    assert.match(
      await page.getByTestId('money-value').innerText(),
      /^\d*$/,
      'last valid value remains for ' + bad
    )
    await page.getByTestId('money-submit').click()
    assert.equal(await page.getByTestId('money-submitted').innerText(), 'blocked')
    assert.ok(
      (await page.locator('[data-testid=money-form] [role=alert]').count()) >= 1
    )
  }
  // 31 digits exceeds max length.
  await amount.fill('1'.repeat(31))
  assert.equal(await page.getByTestId('money-valid').innerText(), 'false')
  await page.getByRole('alert').first().waitFor()

  // Reset clears input and errors.
  await page.getByTestId('reset-inputs').click()
  assert.equal(await amount.inputValue(), '')
  await page.getByTestId('money-submit').click()
  await page.getByText('وارد کردن مبلغ الزامی است.', { exact: true }).waitFor()

  // MoneyDisplay formatting, zero and invalid values.
  await page.getByLabel('مقدار نمایش').fill('123456789012345678901234')
  assert.equal(
    await page.getByTestId('money-display').innerText(),
    '123,456,789,012,345,678,901,234 ریال'
  )
  await page.getByLabel('مقدار نمایش').fill('0')
  assert.equal(await page.getByTestId('money-display').innerText(), '0 ریال')
  await page.getByLabel('مقدار نمایش').fill('12.5')
  assert.equal(await page.getByTestId('money-display').innerText(), '—')
  await page.getByLabel('مقدار نمایش').fill('1'.repeat(31))
  assert.equal(await page.getByTestId('money-display').innerText(), '—')

  // NumberInput preserves leading zeros and rejects decimals/letters.
  const number = page.locator('#number')
  await number.fill('۰۰۴۲')
  assert.equal(await number.inputValue(), '0042')
  assert.equal(await page.getByTestId('number-value').innerText(), '0042')
  await number.fill('12.3')
  assert.equal(await page.getByTestId('number-value').innerText(), '0042')
  assert.match(await page.getByTestId('number-error').innerText(), /فقط ارقام مجاز است/)
  const longNumber = '0001234567890123456789012345678901234567'
  assert.equal(longNumber.length, 40)
  await number.fill(longNumber)
  assert.equal(await page.getByTestId('number-value').innerText(), longNumber)
  await number.fill('1'.repeat(41))
  assert.match(await page.getByTestId('number-error').innerText(), /حداکثر 40 رقم/)
  await number.fill('-120')
  assert.match(await page.getByTestId('number-error').innerText(), /فقط ارقام مجاز است/)
  await number.fill('1 234_567')
  assert.equal(await page.getByTestId('number-value').innerText(), '1234567')

  // IdentifierInput preserves/normalizes leading zeros and enforces length.
  const identifier = page.locator('#identifier')
  await identifier.fill('۰۰0۱۲')
  assert.equal(await identifier.inputValue(), '00012')
  assert.equal(await page.getByTestId('identifier-value').innerText(), '00012')
  await identifier.fill('12a')
  assert.equal(await page.getByTestId('identifier-value').innerText(), '00012')
  assert.match(await page.getByTestId('identifier-error').innerText(), /فقط می‌تواند شامل ارقام/)

  const otp = page.locator('#otp')
  await otp.fill('۱۲۳')
  assert.match(await page.getByTestId('otp-error').innerText(), /دقیقاً 6 رقم/)
  assert.equal(await page.getByTestId('otp-value').innerText(), '')
  await otp.fill('۱۲۳۴۵۶')
  assert.equal(await page.getByTestId('otp-value').innerText(), '123456')
  assert.equal(await page.getByTestId('otp-error').innerText(), '')

  await page.getByTestId('reset-inputs').click()
  assert.equal(await number.inputValue(), '')
  assert.equal(await identifier.inputValue(), '')
  assert.equal(await otp.inputValue(), '')
  await shot(page, 'p2-money-1280')
  await context.close()
}

async function testJalali(browser) {
  const { context, page } = await openScenario(browser, 'jalali', 320, 800)
  await assertNoOverflow(page, 'jalali 320')
  await shot(page, 'p2-jalali-320')
  await page.setViewportSize({ width: 1280, height: 900 })
  await page.evaluate(() => document.fonts.ready)

  const date = page.locator('#jalali-date')
  // Leap-year Esfand 30 valid; date-only stores Tehran local midnight, not UTC-shifted day.
  await date.fill('۱۴۰۳/۱۲/۳۰')
  assert.equal(await date.inputValue(), '1403/12/30')
  assert.equal(
    await page.getByTestId('date-utc').innerText(),
    '2025-03-19T20:30:00.000Z'
  )
  assert.equal(await page.getByTestId('date-valid').innerText(), 'true')

  // Invalid leap-year day and non-leap Esfand 30 rejected.
  await date.fill('۱۴۰۳/۱۲/۳۱')
  await page.getByText('تاریخ شمسی معتبر نیست', { exact: false }).first().waitFor()
  assert.equal(await page.getByTestId('date-valid').innerText(), 'false')
  assert.equal(
    await page.getByTestId('date-utc').innerText(),
    '2025-03-19T20:30:00.000Z'
  )
  await date.fill('1402/12/30')
  assert.equal(await page.getByTestId('date-valid').innerText(), 'false')

  // Arabic-Indic digits accepted and normalized.
  await date.fill('١٤٠٤/٠١/٠١')
  assert.equal(await date.inputValue(), '1404/01/01')
  assert.equal(
    await page.getByTestId('date-utc').innerText(),
    '2025-03-20T20:30:00.000Z'
  )
  assert.equal(await page.getByTestId('date-valid').innerText(), 'true')

  // Deleting clears date value and validity.
  await date.fill('')
  assert.equal(await page.getByTestId('date-utc').innerText(), '')
  assert.equal(await page.getByTestId('date-valid').innerText(), 'true')

  const dateTime = page.locator('#jalali-datetime')
  await dateTime.fill('۱۴۰۵/۰۹/۳۰ ۱۳:۳۰')
  assert.equal(await dateTime.inputValue(), '1405/09/30 13:30:00')
  assert.equal(
    await page.getByTestId('datetime-utc').innerText(),
    '2026-12-21T10:00:00.000Z'
  )
  assert.equal(await page.getByTestId('datetime-valid').innerText(), 'true')
  // Tehran midnight is previous UTC day 20:30.
  await dateTime.fill('1405/09/30 00:00')
  assert.equal(
    await page.getByTestId('datetime-utc').innerText(),
    '2026-12-20T20:30:00.000Z'
  )
  await dateTime.fill('۱۴۰۵/۰۹/۳۰ ۲۴:۰۰')
  assert.equal(await page.getByTestId('datetime-valid').innerText(), 'false')
  assert.notEqual(await page.getByTestId('datetime-error').innerText(), '')
  assert.equal(
    await page.getByTestId('datetime-utc').innerText(),
    '2026-12-20T20:30:00.000Z'
  )
  await page.getByRole('alert').first().waitFor()

  const rangeFrom = page.locator('#jalali-range-from')
  const rangeTo = page.locator('#jalali-range-to')
  await rangeFrom.fill('۱۴۰۳/۱۲/۱۰')
  await rangeTo.fill('۱۴۰۳/۱۲/۰۵')
  await page
    .getByRole('alert')
    .filter({ hasText: 'تاریخ پایان نباید پیش از تاریخ شروع باشد.' })
    .waitFor()
  assert.equal(await page.getByTestId('range-valid').innerText(), 'false')
  assert.equal(
    await page.getByTestId('range-from').innerText(),
    '2025-02-27T20:30:00.000Z'
  )
  assert.equal(await page.getByTestId('range-to').innerText(), '')

  await rangeFrom.fill('۱۴۰۳/۰۱/۰۱')
  await rangeTo.fill('۱۴۰۳/۰۱/۳۱')
  assert.equal(await page.getByTestId('range-valid').innerText(), 'true')
  assert.equal(
    await page.getByTestId('range-from').innerText(),
    '2024-03-19T20:30:00.000Z'
  )
  assert.equal(
    await page.getByTestId('range-to').innerText(),
    '2024-04-19T20:30:00.000Z'
  )
  // Single-day range from == to remains valid and spans exactly one Tehran day.
  await rangeFrom.fill('1403/01/01')
  await rangeTo.fill('1403/01/01')
  assert.equal(await page.getByTestId('range-valid').innerText(), 'true')
  assert.equal(
    await page.getByTestId('range-to').innerText(),
    '2024-03-20T20:30:00.000Z'
  )

  await page.getByTestId('reset-dates').click()
  assert.equal(await date.inputValue(), '')
  assert.equal(await dateTime.inputValue(), '')
  assert.equal(await rangeFrom.inputValue(), '')
  assert.equal(await rangeTo.inputValue(), '')
  assert.equal(await page.getByTestId('date-valid').innerText(), 'true')
  await shot(page, 'p2-jalali-1280')
  await context.close()
}

async function testTableAndStats(browser) {
  const { context, page } = await openScenario(browser, 'table', 320, 800)
  await assertNoOverflow(page, 'table 320')
  await shot(page, 'p2-table-320')

  // Exactly five stat cards in one nowrap/horizontal-scroll row.
  const cards = page.locator('[data-testid=page-stats-strip] [data-stat-id]')
  assert.equal(await cards.count(), 5)
  const tops = await cards.evaluateAll((nodes) =>
    nodes.map((node) => Math.round(node.getBoundingClientRect().top))
  )
  assert.equal(new Set(tops).size, 1, 'stat cards must stay in one row')
  const strip = await page
    .getByTestId('page-stats-strip')
    .evaluate((node) => ({
      scrollWidth: node.scrollWidth,
      clientWidth: node.clientWidth,
    }))
  assert.ok(strip.scrollWidth > strip.clientWidth, 'stat strip scrolls horizontally at 320')

  // Table scrolls independently; no page horizontal overflow at 320.
  const region = await page
    .getByTestId('table-scroll-region')
    .evaluate((node) => ({
      scrollWidth: node.scrollWidth,
      clientWidth: node.clientWidth,
      tabIndex: node.tabIndex,
    }))
  assert.ok(region.scrollWidth > region.clientWidth, 'table scrolls independently at 320')
  assert.equal(region.tabIndex, 0)
  assert.equal(
    await page.locator('[data-testid=harness-data-table] table').count(),
    1
  )
  const columnCount = await page.locator('table thead th').count()
  assert.equal(columnCount, 7)
  const rows = page.locator('table tbody tr')
  assert.equal(await rows.count(), 2)
  // Single-line cells.
  const cells = await page.locator('table tbody td').evaluateAll((nodes) =>
    nodes.map((node) => ({
      whiteSpace: getComputedStyle(node).whiteSpace,
      height: Math.round(node.getBoundingClientRect().height),
    }))
  )
  assert.ok(cells.every((cell) => cell.whiteSpace === 'nowrap'))
  assert.ok(cells.every((cell) => cell.height < 80), 'rows stay single-line')

  // Actions cell: details/eye button is independent and last, nothing after it.
  const firstActions = page.locator('table tbody tr').first().locator('td[data-column=actions]')
  const actionButtons = firstActions.locator('button')
  assert.equal(await actionButtons.count(), 2)
  assert.equal(await actionButtons.nth(0).getAttribute('data-action'), 'support')
  assert.equal(await actionButtons.nth(1).getAttribute('data-action'), 'details')
  assert.equal(
    await firstActions.evaluate((node) => {
      const buttons = [...node.querySelectorAll('button')]
      const last = buttons.at(-1)
      return (
        last?.getAttribute('data-action') === 'details' &&
        last === node.querySelector('button:last-of-type') &&
        !last.nextElementSibling
      )
    }),
    true
  )

  await page.setViewportSize({ width: 1280, height: 900 })
  await page.evaluate(() => document.fonts.ready)
  await shot(page, 'p2-table-1280')

  // Stat card click applies authorized filter and resets nothing else here.
  await page.locator('[data-stat-id=new]').click()
  assert.equal(await page.getByTestId('stat-clicks').innerText(), 'new')
  assert.equal(await page.getByTestId('counter-value').innerText(), 'new')
  assert.equal(
    await page.locator('[data-stat-id=new]').getAttribute('data-stat-active'),
    'true'
  )
  await page.locator('[data-stat-id=total]').click()
  assert.equal(await page.getByTestId('counter-value').innerText(), '')

  // Status counter filter facets and toggle behaviour.
  const counterGroup = page.getByTestId('status-counter-filter')
  assert.equal(await counterGroup.getByRole('button').count(), 4)
  await counterGroup.getByRole('button', { name: 'جدید (5)' }).click()
  assert.equal(await page.getByTestId('counter-value').innerText(), 'new')
  assert.equal(
    await counterGroup.getByRole('button', { name: 'جدید (5)' }).getAttribute('aria-pressed'),
    'true'
  )
  await counterGroup.getByRole('button', { name: 'جدید (5)' }).click()
  assert.equal(await page.getByTestId('counter-value').innerText(), '')
  await page.getByTestId('toggle-counter-disabled').click()
  assert.equal(
    await counterGroup.getByRole('button', { name: 'قدیمی‌تر (4)' }).isDisabled(),
    true
  )
  await page.getByTestId('toggle-counter-disabled').click()

  // Stats loading/error states keep five cards and expose retry.
  await page.getByTestId('toggle-stats-loading').click()
  assert.equal(
    await page.getByTestId('page-stats-strip').getAttribute('data-strip-state'),
    'loading'
  )
  assert.equal(await page.locator('[data-stat-id] [data-stat-value]').allInnerTexts().then((all) => all.every((v) => v === '…')), true)
  await page.getByTestId('toggle-stats-loading').click()
  await page.getByTestId('toggle-stats-error').click()
  assert.equal(
    await page.getByTestId('page-stats-strip').getAttribute('data-strip-state'),
    'error'
  )
  assert.equal(await page.locator('[data-stat-id] [data-stat-value]').allInnerTexts().then((all) => all.every((v) => v === '—')), true)
  assert.equal(
    await page.locator('[data-stat-id=new]').isDisabled(),
    true
  )
  await page.getByRole('button', { name: 'تلاش دوباره برای آمار' }).click()
  assert.equal(await page.getByTestId('stats-retry').innerText(), '1')
  await page.getByTestId('toggle-stats-error').click()
  await page.getByTestId('toggle-stale').click()
  await page.getByText('در حال به‌روزرسانی آمار…').waitFor()
  await page.getByTestId('toggle-stale').click()

  // Sorting is server-request style: buttons expose direction and emit key changes.
  assert.equal(
    await page.locator('th[data-column=created_at]').getAttribute('aria-sort'),
    'descending'
  )
  assert.equal(
    await page.locator('th[data-column=created_at]').getByRole('button').getAttribute('aria-label'),
    'مرتب‌سازی بر اساس تاریخ ایجاد (صعودی)'
  )
  await page.locator('th[data-column=created_at]').getByRole('button').click()
  assert.equal(await page.getByTestId('sort-state').innerText(), 'created_at:asc:1')
  assert.equal(
    await page.locator('th[data-column=created_at]').getAttribute('aria-sort'),
    'ascending'
  )
  await page.locator('th[data-column=label]').getByRole('button').click()
  assert.equal(await page.getByTestId('sort-state').innerText(), 'label:asc:2')
  assert.equal(
    await page.locator('th[data-column=label]').getAttribute('aria-sort'),
    'ascending'
  )

  // Pagination controls update page/perPage and keep per-page options.
  const pagination = page.getByTestId('table-pagination')
  await pagination.getByRole('status').getByText('صفحهٔ 1 از 3 — 27 ردیف').waitFor()
  await pagination.getByRole('button', { name: 'صفحهٔ بعد' }).click()
  await pagination.getByText('صفحهٔ 2 از 3 — 27 ردیف').waitFor()
  await pagination.getByRole('button', { name: 'صفحهٔ قبل' }).click()
  await pagination.getByText('صفحهٔ 1 از 3 — 27 ردیف').waitFor()
  assert.equal(await pagination.getByRole('button', { name: 'صفحهٔ قبل' }).isDisabled(), true)
  await pagination.getByLabel('تعداد ردیف در هر صفحه').selectOption('20')
  assert.equal(await pagination.getByLabel('تعداد ردیف در هر صفحه').inputValue(), '20')
  await pagination.getByText('صفحهٔ 1 از 3 — 27 ردیف').waitFor()

  // Table states: loading, error with retry, empty, forbidden, stale, 0 rows.
  await page.locator('[data-set-state=loading]').click()
  await page.getByText('در حال دریافت جدول…').waitFor()
  await page.locator('[data-set-state=error]').click()
  await page.getByText('خطای جدول', { exact: true }).waitFor()
  await page.getByTestId('harness-data-table').getByRole('button', { name: 'تلاش دوباره' }).click()
  assert.equal(await page.getByTestId('stats-retry').innerText(), '2')
  await page.locator('[data-set-state=empty]').click()
  await page.getByText('جدول خالی است', { exact: true }).waitFor()
  await page.locator('[data-set-state=forbidden]').click()
  await page.getByTestId('harness-data-table').getByText('دسترسی مجاز نیست', { exact: true }).waitFor()
  await page.locator('[data-set-state=ready]').click()
  await page.getByTestId('toggle-stale').click()
  await page.getByText('در حال تازه‌سازی داده‌ها…').waitFor()
  assert.equal(
    await page.getByTestId('table-scroll-region').getAttribute('aria-busy'),
    'true'
  )
  await page.getByTestId('toggle-stale').click()
  await page.getByTestId('empty-rows').click()
  assert.equal(await page.locator('table tbody tr').count(), 0)
  await page.getByTestId('restore-rows').click()
  assert.equal(await page.locator('table tbody tr').count(), 2)
  await context.close()
}

async function testAdvanced(browser) {
  const { context, page } = await openScenario(browser, 'advanced', 320, 900)
  await assertNoOverflow(page, 'advanced 320')
  await shot(page, 'p2-advanced-320')
  await page.setViewportSize({ width: 1280, height: 900 })
  await page.evaluate(() => document.fonts.ready)

  const q = page.locator('[data-testid=universal-advanced-filter] input[name=q]')
  // Debounce ~300ms: no call before 150ms, one call after, rapid edits coalesce.
  await q.fill('12')
  await sleep(150)
  assert.equal(await page.getByTestId('filter-search-calls').innerText(), '[]')
  await page.getByTestId('filter-search-calls').getByText('["12"]').waitFor({ timeout: 1500 })
  assert.equal(await page.getByTestId('filter-apply-count').innerText(), '0')

  await q.fill('123')
  await sleep(150)
  await q.fill('1234')
  await sleep(150)
  await q.fill(' 1234 ')
  await sleep(100)
  assert.equal(
    await page.getByTestId('filter-search-calls').innerText(),
    '["12"]',
    'rapid edits reset the debounce window'
  )
  await page
    .getByTestId('filter-search-calls')
    .getByText('["12","1234"]', { exact: true })
    .waitFor({ timeout: 1500 })
  await sleep(180)
  assert.equal(
    await page.getByTestId('filter-search-calls').innerText(),
    '["12","1234"]',
    'rapid edits coalesce into one request'
  )

  // Invalid money range blocks apply with field-level error.
  const moneyMin = page.locator('[data-testid=universal-advanced-filter] input[name=amount_min]')
  assert.ok((await page.locator('[data-testid=universal-advanced-filter] input[type=text]').count()) >= 6)
  await moneyMin.fill('12.5')
  assert.equal(await page.getByRole('button', { name: 'اعمال فیلتر' }).isDisabled(), true)
  await page.getByText('برخی فیلترها نامعتبر هستند', { exact: false }).waitFor()
  assert.equal(await page.getByTestId('filter-apply-count').innerText(), '0')

  // Valid money/number/date/status apply exact canonical values.
  await moneyMin.fill('۰۰۱۰۰۰')
  const moneyMax = page.locator('[data-testid=universal-advanced-filter] input[name=amount_max]')
  await moneyMax.fill('۲۰۰۰۰۰')
  const countMin = page.locator('[data-testid=universal-advanced-filter] input[name=count_min]')
  await countMin.fill('۰۰۵')
  await page.locator('[data-testid=universal-advanced-filter] select[name=status]').selectOption('established')
  const createdFrom = page.locator('[data-testid=universal-advanced-filter] input[id$="-created_range-from"]')
  const createdTo = page.locator('[data-testid=universal-advanced-filter] input[id$="-created_range-to"]')
  await createdFrom.fill('۱۴۰۳/۰۱/۰۱')
  await createdTo.fill('۱۴۰۳/۰۱/۳۱')
  await page.getByRole('button', { name: 'اعمال فیلتر' }).click()
  assert.equal(await page.getByTestId('filter-apply-count').innerText(), '1')
  const applied = JSON.parse(await page.getByTestId('filter-applied').innerText())
  assert.equal(applied.q, '1234')
  assert.equal(applied.status, 'established')
  assert.equal(applied.amount_min, '1000')
  assert.equal(applied.amount_max, '200000')
  assert.equal(applied.count_min, '005')
  assert.equal(applied.created_from, '2024-03-19T20:30:00.000Z')
  assert.equal(applied.created_to, '2024-04-19T20:30:00.000Z')
  const queryKeys = Object.keys(applied).sort()
  assert.deepEqual(queryKeys, [
    'amount_max',
    'amount_min',
    'count_max',
    'count_min',
    'created_from',
    'created_to',
    'q',
    'status',
  ])

  // Reversed date range blocks apply.
  await createdFrom.fill('1403/02/01')
  await createdTo.fill('1403/01/01')
  await page.getByText('تاریخ پایان نباید پیش از تاریخ شروع باشد.').waitFor()
  assert.equal(await page.getByRole('button', { name: 'اعمال فیلتر' }).isDisabled(), true)

  // Reset clears draft and state, increments reset.
  await page.getByRole('button', { name: 'بازنشانی' }).click()
  assert.equal(await page.getByTestId('filter-reset-count').innerText(), '1')
  assert.equal(await q.inputValue(), '')
  assert.equal(await moneyMin.inputValue(), '')
  assert.equal(await createdFrom.inputValue(), '')
  assert.equal(await page.locator('select[name=status]').inputValue(), '')
  const cleared = JSON.parse(await page.getByTestId('filter-applied').innerText())
  assert.ok(Object.values(cleared).every((value) => value === ''))
  await page.getByRole('button', { name: 'اعمال فیلتر' }).isDisabled().then((disabled) => assert.equal(disabled, false))

  // External filter change remounts and reinitializes the fixed form.
  await page.getByTestId('external-status-new').click()
  assert.equal(await page.locator('select[name=status]').inputValue(), 'new')
  await page.getByTestId('external-clear').click()
  assert.equal(await page.locator('select[name=status]').inputValue(), '')
  await shot(page, 'p2-advanced-1280')
  await context.close()
}

async function testDetail(browser) {
  const { context, page } = await openScenario(browser, 'detail', 320, 800)
  await assertNoOverflow(page, 'detail 320')
  await page.setViewportSize({ width: 1280, height: 900 })
  await page.evaluate(() => document.fonts.ready)

  const trigger = page.getByRole('button', { name: 'باز کردن جزئیات' })
  await trigger.focus()
  await page.keyboard.press('Enter')
  const dialog = page.getByRole('dialog')
  await dialog.waitFor()
  await dialog.getByText('محتوای جزئیات آزمایشی').waitFor()
  // Focus is trapped inside the modal.
  for (let i = 0; i < 4; i += 1) {
    await page.keyboard.press('Tab')
    assert.equal(
      await page.evaluate(() =>
        Boolean(document.activeElement?.closest('[role=dialog]'))
      ),
      true
    )
  }
  await shot(page, 'p2-detail-ready')
  await page.keyboard.press('Escape')
  await dialog.waitFor({ state: 'detached' })
  await page.waitForFunction(
    () => document.activeElement?.getAttribute('aria-label') === 'باز کردن جزئیات',
    null,
    { timeout: 1500 }
  )

  // Loading / offline / error / empty states.
  await page.locator('[data-detail-mode=loading]').click()
  await trigger.click()
  await dialog.getByText('در حال دریافت جزئیات…').waitFor()
  await page.keyboard.press('Escape')
  await dialog.waitFor({ state: 'detached' })

  await page.locator('[data-detail-mode=offline]').click()
  await trigger.click()
  await dialog.getByText('اتصال به سرور برقرار نیست', { exact: false }).waitFor()
  await shot(page, 'p2-detail-offline')
  await page.keyboard.press('Escape')
  await dialog.waitFor({ state: 'detached' })

  await page.locator('[data-detail-mode=error]').click()
  await trigger.click()
  await dialog.getByText('دریافت جزئیات ممکن نشد.').waitFor()
  await dialog.getByRole('button', { name: 'تلاش دوباره' }).click()
  assert.equal(await page.getByTestId('detail-retry-calls').innerText(), '1')
  await page.keyboard.press('Escape')
  await dialog.waitFor({ state: 'detached' })

  await page.locator('[data-detail-mode=empty]').click()
  await trigger.click()
  await dialog.getByText('جزئیاتی برای نمایش وجود ندارد.').waitFor()
  await page.keyboard.press('Escape')
  await dialog.waitFor({ state: 'detached' })
  await page.setViewportSize({ width: 320, height: 800 })
  await page.locator('[data-detail-mode=ready]').click()
  await trigger.click()
  await dialog.waitFor()
  await assertNoOverflow(page, 'detail modal 320')
  await shot(page, 'p2-detail-320')
  await context.close()
}

async function testRecipient(browser) {
  const { context, page } = await openScenario(browser, 'recipient', 320, 800)
  await assertNoOverflow(page, 'recipient 320')

  const table = page.getByRole('table', { name: 'جدول گیرندگان کمپین' })
  await table.waitFor()
  const headers = await table.locator('thead th').allInnerTexts()
  assert.deepEqual(headers.map((h) => h.trim()), ['گیرنده', 'وضعیت تحویل', 'آخرین گزارش'])
  assert.equal(await table.locator('thead th').count(), 3)
  const columns = await table
    .locator('thead th')
    .evaluateAll((nodes) => nodes.map((n) => n.getAttribute('data-column')))
  assert.deepEqual(columns, ['recipient', 'status', 'last_report'])
  assert.equal(
    await page.locator('table').getByText('عملیات', { exact: false }).count(),
    0
  )
  assert.equal(
    await page.getByRole('button', { name: /مشاهده جزئیات/ }).count(),
    0
  )
  assert.equal(await table.locator('tbody tr').count(), 3)
  for (const row of await table.locator('tbody tr').all()) {
    assert.equal(await row.locator('td').count(), 3)
    assert.deepEqual(
      await row
        .locator('td')
        .evaluateAll((nodes) => nodes.map((n) => n.getAttribute('data-column'))),
      ['recipient', 'status', 'last_report']
    )
    assert.equal(await row.locator('button').count(), 1)
  }
  const nowrap = await table
    .locator('tbody td')
    .evaluateAll((nodes) =>
      nodes.map((node) => ({
        whiteSpace: getComputedStyle(node).whiteSpace,
        height: Math.round(node.getBoundingClientRect().height),
      }))
    )
  assert.ok(nowrap.every((cell) => cell.whiteSpace === 'nowrap'))
  assert.ok(nowrap.every((cell) => cell.height < 80))

  // Tehran display of stored UTC last report; missing report explicit.
  await table.getByText('1405/10/02 13:00:00').waitFor()
  assert.equal(await table.getByText('گزارش نشده', { exact: true }).count(), 1)
  await table.getByText('تحویل موفق', { exact: true }).waitFor()
  await table.getByText('ناموفق قطعی', { exact: true }).waitFor()

  // Independent horizontal scroll at 320, no page overflow.
  const scroll = await page
    .getByTestId('recipient-table-scroll')
    .evaluate((node) => ({
      scrollWidth: node.scrollWidth,
      clientWidth: node.clientWidth,
      tabIndex: node.tabIndex,
    }))
  assert.ok(scroll.scrollWidth > scroll.clientWidth)
  assert.equal(scroll.tabIndex, 0)
  await shot(page, 'p2-recipient-320')
  await table.getByRole('button', { name: /کپی شمارهٔ گیرنده 09120000001/ }).click()
  assert.equal(await page.getByTestId('recipient-copied').innerText(), '09120000001')
  await page.getByText('شمارهٔ 09120000001 برای کپی انتخاب شد.').waitFor({ state: 'attached' })
  await page.setViewportSize({ width: 1280, height: 900 })
  await page.evaluate(() => document.fonts.ready)
  await shot(page, 'p2-recipient-1280')
  await context.close()
}

async function testP3SignUp(browser) {
  const { context, page } = await openScenario(browser, 'p3-sign-up', 320, 800)
  await page.getByText('ساخت حساب کاربری', { exact: true }).waitFor()
  await assertNoOverflow(page, 'p3 sign-up 320')

  const mobile = page.locator('input[name=mobile]')
  const password = page.locator('input[name=password]')
  const confirm = page.locator('input[name=confirm_password]')
  const submit = page.getByRole('button', { name: 'دریافت کد تأیید' })

  await submit.click()
  await page.getByText('شماره موبایل را وارد کنید.', { exact: true }).waitFor()
  assert.equal((await p3Requests(page)).length, 0)

  await mobile.fill('09120000001')
  await password.fill('short')
  await confirm.fill('short')
  await submit.click()
  await page.getByText('رمز عبور باید بین ۸ تا ۷۲ نویسه باشد.').waitFor()
  assert.equal((await p3Requests(page)).length, 0)

  await password.fill('correct-pass')
  await confirm.fill('different-pass')
  await submit.click()
  await page.getByText('تکرار رمز عبور با رمز عبور یکسان نیست.').waitFor()
  assert.equal((await p3Requests(page)).length, 0)

  await confirm.fill('correct-pass')
  await submit.click()
  await page.getByTestId('sign-up-verify-step').waitFor()
  let requests = await p3Requests(page)
  assert.deepEqual(
    requests.map((request) => request.method + ' ' + request.path),
    ['GET csrf', 'POST register']
  )
  assert.deepEqual(requests[1].body, {
    mobile: '09120000001',
    password: 'correct-pass',
  })
  assert.equal(requests[1].csrf, 'csrf-1')
  const verifyStep = page.getByTestId('sign-up-verify-step')
  assert.match(await verifyStep.innerText(), /09120000001/)
  assert.match(await verifyStep.innerText(), /اعتبار کد: [12]:[0-5][0-9]/)
  const resend = verifyStep.getByRole('button', { name: /ارسال دوباره کد تا/ })
  assert.equal(await resend.isDisabled(), true)

  const code = page.locator('input[name=code]')
  await code.fill('123')
  await verifyStep.getByRole('button', { name: 'تأیید کد و ساخت حساب' }).click()
  await page.getByText('کد تأیید باید شش رقم باشد.').waitFor()
  assert.equal((await p3Requests(page)).length, 2)

  await code.fill('۱۲۳۴۵۶')
  await verifyStep.getByRole('button', { name: 'تأیید کد و ساخت حساب' }).click()
  await page
    .getByText(
      'کد نادرست یا منقضی است، یا درخواست تازه‌ای لازم است. کد جدید دریافت کنید.'
    )
    .waitFor()
  requests = await p3Requests(page)
  assert.deepEqual(
    requests.map((request) => request.method + ' ' + request.path),
    ['GET csrf', 'POST register', 'GET csrf', 'POST register/verify']
  )
  assert.deepEqual(requests[3].body, { code: '123456' })
  assert.equal(requests[3].csrf, 'csrf-2')
  await shot(page, 'p3-sign-up-verify-320')
  await page.setViewportSize({ width: 1280, height: 900 })
  await page.evaluate(() => document.fonts.ready)
  await shot(page, 'p3-sign-up-verify-1280')
  await context.close()

  const conflict = await openScenario(
    browser,
    'p3-sign-up',
    1280,
    900,
    'variant=conflict'
  )
  await conflict.page.getByText('ساخت حساب کاربری', { exact: true }).waitFor()
  await conflict.page.locator('input[name=mobile]').fill('09120000002')
  await conflict.page.locator('input[name=password]').fill('correct-pass')
  await conflict.page.locator('input[name=confirm_password]').fill('correct-pass')
  await conflict.page.getByRole('button', { name: 'دریافت کد تأیید' }).click()
  await conflict.page
    .getByText(
      'این شماره موبایل قبلاً ثبت شده است. وارد شوید یا رمز عبور را بازیابی کنید.'
    )
    .waitFor()
  assert.equal(
    await conflict.page.getByTestId('sign-up-verify-step').count(),
    0
  )
  await conflict.context.close()
}

async function testP3ForgotPassword(browser) {
  const { context, page } = await openScenario(
    browser,
    'p3-forgot-password',
    320,
    800
  )
  await page.getByText('بازیابی رمز عبور', { exact: true }).first().waitFor()
  await assertNoOverflow(page, 'p3 forgot-password 320')

  const requestButton = page.getByRole('button', { name: 'دریافت کد بازیابی' })
  await requestButton.click()
  await page.getByText('شماره موبایل را وارد کنید.').waitFor()
  assert.equal((await p3Requests(page)).length, 0)

  await page.locator('input[name=mobile]').fill('09120000003')
  await requestButton.click()
  await page.getByTestId('forgot-password-verify-step').waitFor()
  let requests = await p3Requests(page)
  assert.deepEqual(
    requests.map((r) => r.method + ' ' + r.path),
    ['GET csrf', 'POST recovery/request']
  )
  assert.deepEqual(requests[1].body, { mobile: '09120000003' })
  assert.equal(requests[1].csrf, 'csrf-1')
  const verifyStep = page.getByTestId('forgot-password-verify-step')
  assert.match(
    await verifyStep.innerText(),
    /اگر حسابی با این شماره وجود داشته باشد، کد بازیابی برایش پیامک می‌شود/
  )
  assert.match(await verifyStep.innerText(), /اعتبار کد: [12]:[0-5][0-9]/)
  const resend = verifyStep.getByRole('button', { name: /ارسال دوباره کد تا/ })
  assert.equal(await resend.isDisabled(), true)

  const resetButton = verifyStep.getByRole('button', {
    name: 'ثبت رمز عبور جدید',
  })
  await verifyStep.locator('input[name=code]').fill('123')
  await resetButton.click()
  await page.getByText('کد بازیابی باید شش رقم باشد.').waitFor()

  await verifyStep.locator('input[name=code]').fill('۱۲۳۴۵۶')
  await verifyStep.locator('input[name=password]').fill('newpass12')
  await verifyStep.locator('input[name=confirm_password]').fill('mismatch')
  await resetButton.click()
  await page
    .getByText('تکرار رمز عبور با رمز عبور جدید یکسان نیست.')
    .waitFor()
  assert.equal((await p3Requests(page)).length, 2)

  await verifyStep.locator('input[name=confirm_password]').fill('newpass12')
  await resetButton.click()
  await page.getByTestId('forgot-password-done').waitFor()
  await page
    .getByText('رمز عبور با موفقیت تغییر کرد.', { exact: false })
    .waitFor()
  requests = await p3Requests(page)
  assert.deepEqual(
    requests.map((r) => r.method + ' ' + r.path),
    ['GET csrf', 'POST recovery/request', 'GET csrf', 'POST recovery/verify']
  )
  assert.deepEqual(requests[3].body, { code: '123456', password: 'newpass12' })
  assert.equal(requests[3].csrf, 'csrf-2')
  assert.equal(
    await page.getByRole('link', { name: 'رفتن به صفحهٔ ورود' }).count(),
    1
  )
  await shot(page, 'p3-forgot-password-done-320')
  await page.setViewportSize({ width: 1280, height: 900 })
  await page.evaluate(() => document.fonts.ready)
  await shot(page, 'p3-forgot-password-done-1280')
  await context.close()
}

async function testP3Identity(browser) {
  const forbidden = await openScenario(
    browser,
    'p3-identity',
    1280,
    900,
    'variant=forbidden'
  )
  await forbidden.page.getByTestId('forbidden-card').waitFor()
  assert.match(
    await forbidden.page.getByTestId('forbidden-card').innerText(),
    /صفحهٔ احراز هویت فقط برای حساب مشتری/
  )
  assert.equal((await p3Requests(forbidden.page)).length, 0)
  await forbidden.context.close()

  const { context, page } = await openScenario(browser, 'p3-identity', 1280, 900)
  await page.getByTestId('identity-page').waitFor()
  assert.equal(await page.getByTestId('identity-status').innerText(), 'تکمیل‌نشده')
  const submitProfile = page.getByRole('button', {
    name: 'ارسال پرونده برای بررسی',
  })
  assert.equal(await submitProfile.isDisabled(), true)

  await page.locator('#identity-first-name').fill('سارا')
  await page.locator('#identity-family-name').fill('احمدی')
  await page.locator('#identity-national-id').fill('۰۰۱۲۳۴۵۶۷۸')
  await page.locator('#identity-birth-certificate').fill('123456')
  await page.locator('#identity-birth-date').fill('1990-01-15')
  await page.locator('#identity-bank-card').fill('0000000000000000')
  await page.locator('#identity-address').fill('تهران، خیابان آزمایشی')
  await page.getByRole('button', { name: 'ذخیرهٔ اطلاعات هویتی' }).click()
  await page.getByText('اطلاعات هویتی ذخیره شد.').waitFor()
  let requests = await p3Requests(page)
  const put = requests.find((r) => r.method === 'PUT' && r.path === 'identity')
  assert.ok(put)
  assert.deepEqual(put.body, {
    first_name: 'سارا',
    family_name: 'احمدی',
    national_id: '0012345678',
    birth_certificate_number: '123456',
    birth_date: '1990-01-15',
    bank_card: '0000000000000000',
    address: 'تهران، خیابان آزمایشی',
  })
  assert.equal(put.csrf, 'csrf-token')
  await page.getByText('6037-****-****-1234').waitFor()
  assert.match(await page.getByTestId('identity-page').innerText(), /اطلاعات هویتی کامل/)
  assert.equal(await submitProfile.isDisabled(), true)

  await page
    .locator('input[name=file_national_id_card]')
    .setInputFiles({
      name: 'id-card.pdf',
      mimeType: 'application/pdf',
      buffer: Buffer.from('%PDF-1.4 synthetic'),
    })
  await page
    .getByTestId('document-upload-national_id_card')
    .locator('button[type=submit]')
    .click()
  await page.getByText('مدرک با موفقیت بارگذاری شد.').waitFor()
  await page.getByTestId('identity-documents').getByText('id-card.pdf').waitFor()
  assert.equal(await submitProfile.isDisabled(), true)

  await page
    .locator('input[name=file_birth_certificate]')
    .setInputFiles({
      name: 'birth-certificate.png',
      mimeType: 'image/png',
      buffer: Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a]),
    })
  await page
    .getByTestId('document-upload-birth_certificate')
    .locator('button[type=submit]')
    .click()
  await page
    .getByTestId('identity-documents')
    .getByText('birth-certificate.png')
    .waitFor()
  assert.equal(
    await page.getByTestId('identity-documents').locator('li').count(),
    2
  )
  requests = await p3Requests(page)
  const uploads = requests.filter(
    (r) => r.method === 'POST' && r.path === 'identity/documents'
  )
  assert.equal(uploads.length, 2)
  assert.equal(uploads[0].body.formData.kind, 'national_id_card')
  assert.equal(uploads[0].body.formData.file.name, 'id-card.pdf')
  assert.equal(uploads[0].body.formData.file.mimeType, undefined)
  assert.equal(uploads[0].body.formData.file.type, 'application/pdf')
  assert.equal(uploads[1].body.formData.kind, 'birth_certificate')
  assert.equal(uploads[1].body.formData.file.name, 'birth-certificate.png')
  assert.equal(uploads[0].csrf, 'csrf-token')

  assert.equal(await submitProfile.isDisabled(), false)
  await submitProfile.click()
  await page.getByText('پرونده برای بررسی کارشناس ارسال شد.').waitFor()
  await page.waitForFunction(
    () =>
      document.querySelector('[data-testid=identity-status]')?.textContent ===
      'در انتظار بررسی'
  )
  requests = await p3Requests(page)
  const submitRequest = requests.find(
    (r) => r.method === 'POST' && r.path === 'identity/submit'
  )
  assert.ok(submitRequest)
  assert.deepEqual(submitRequest.body, {})
  assert.equal(submitRequest.csrf, 'csrf-token')
  assert.equal(await page.locator('#identity-first-name').isDisabled(), true)
  await page.setViewportSize({ width: 320, height: 800 })
  await page.evaluate(() => document.fonts.ready)
  await assertNoOverflow(page, 'p3 identity 320')
  await shot(page, 'p3-identity-320')
  await context.close()
}

async function testP3Recipients(browser) {
  const gate = await openScenario(
    browser,
    'p3-recipients',
    1280,
    900,
    'variant=unapproved'
  )
  await gate.page.getByTestId('recipients-identity-gate').waitFor()
  assert.match(
    await gate.page.getByTestId('recipients-identity-gate').innerText(),
    /احراز هویت تأیید نشده است/
  )
  assert.equal(
    await gate.page.getByTestId('create-recipient-snapshot').isDisabled(),
    true
  )
  assert.equal(
    await gate.page.locator('#recipient-manual-mobiles').isDisabled(),
    true
  )
  assert.equal(
    await gate.page.locator('input[name=notebook_ids]').first().isDisabled(),
    true
  )
  await gate.context.close()

  const { context, page } = await openScenario(browser, 'p3-recipients', 320, 800)
  await page.getByTestId('recipient-builder').waitFor()
  await page
    .locator('[data-testid=recipient-contacts-table][data-table-state=ready]')
    .waitFor()
  await page
    .locator('[data-testid=recipient-snapshots-table][data-table-state=ready]')
    .waitFor()
  await assertNoOverflow(page, 'p3 recipients 320')
  await shot(page, 'p3-recipients-320')
  await page.setViewportSize({ width: 1280, height: 900 })
  await page.evaluate(() => document.fonts.ready)

  await page
    .locator('input[name=notebook_ids][value="11111111-1111-4111-8111-111111111111"]')
    .check()
  await page.getByLabel('انتخاب مخاطب 09120000001').check()
  await page
    .locator('#recipient-manual-mobiles')
    .fill('09120000003\n09120000003, ۰۹۱۲۰۰۰۰۰۰۴')
  assert.equal(
    await page.getByTestId('manual-count').innerText(),
    '3 شمارهٔ دستی شناسایی شد.'
  )
  await page.getByTestId('create-recipient-snapshot').click()
  await page.getByTestId('recipient-create-result').waitFor()
  assert.match(
    await page.getByTestId('recipient-create-notice').innerText(),
    /فهرست گیرندگان با 3 گیرندهٔ یکتا ساخته شد/
  )
  const state = await p3State(page)
  assert.deepEqual(state.lastCreatePayload, {
    notebook_ids: ['11111111-1111-4111-8111-111111111111'],
    contact_ids: ['33333333-3333-4333-8333-333333333333'],
    manual: ['09120000003', '09120000003', '۰۹۱۲۰۰۰۰۰۰۴'],
  })
  const requests = await p3Requests(page)
  const createRequest = requests.find(
    (r) => r.method === 'POST' && r.path === 'recipients/snapshots'
  )
  assert.ok(createRequest)
  assert.equal(createRequest.csrf, 'csrf-token')
  const createdTable = page.getByTestId('created-recipient-items')
  await createdTable.getByText('09120000003').waitFor()
  await createdTable.getByText('09120000001').waitFor()
  const createdText = await page.getByTestId('recipient-create-result').innerText()
  assert.match(createdText, /گیرندگان یکتا/)
  assert.match(createdText, /دستی/)

  await page
    .locator('[data-testid=recipient-snapshots-table] [data-snapshot-id="66666666-6666-4666-8666-666666666666"]')
    .click()
  const dialog = page.getByRole('dialog')
  await dialog.getByTestId('recipient-detail').waitFor()
  await dialog.getByText('09120000004').waitFor()
  assert.match(await dialog.innerText(), /تکراری حذف‌شده/)
  await dialog.getByRole('button', { name: 'بستن' }).first().click()
  await dialog.waitFor({ state: 'detached' })
  await shot(page, 'p3-recipients-1280')
  await context.close()
}

async function testP3AdminIdentity(browser) {
  for (const variant of ['no-permission', 'support']) {
    const forbidden = await openScenario(
      browser,
      'p3-admin-identity',
      1280,
      900,
      'variant=' + variant
    )
    await forbidden.page.getByTestId('forbidden-card').waitFor()
    assert.match(
      await forbidden.page.getByTestId('forbidden-card').innerText(),
      /بررسی احراز هویت مجاز نیست/
    )
    assert.equal((await p3Requests(forbidden.page)).length, 0)
    await forbidden.context.close()
  }

  const { context, page } = await openScenario(
    browser,
    'p3-admin-identity',
    1280,
    900
  )
  await page.getByTestId('identity-review-list').waitFor()
  assert.equal(await page.getByTestId('identity-review-item').count(), 2)
  const first = page.locator(
    '[data-testid=identity-review-item][data-account-id="e1111111-1111-4111-8111-111111111111"]'
  )
  const second = page.locator(
    '[data-testid=identity-review-item][data-account-id="e2222222-2222-4222-8222-222222222222"]'
  )
  const firstText = await first.innerText()
  assert.match(firstText, /سارا/)
  assert.match(firstText, /0012345678/)
  assert.match(firstText, /1990-01-01/)
  assert.match(firstText, /6037-\*\*\*\*-\*\*\*\*-1234/)
  assert.equal(await first.getByTestId('identity-document-row').count(), 2)
  assert.match(await first.innerText(), /تصویر کارت ملی/)
  assert.match(await first.innerText(), /id-card\.pdf/)

  await first.getByTestId('reject-e1111111-1111-4111-8111-111111111111').click()
  await first.getByText('برای رد پرونده، وارد کردن دلیل الزامی است.').waitFor()
  let state = await p3State(page)
  assert.equal(state.decisions.length, 0)

  await first
    .locator('#rejection-reason-e1111111-1111-4111-8111-111111111111')
    .fill('  تصویر ناخوانا  ')
  await first.getByTestId('reject-e1111111-1111-4111-8111-111111111111').click()
  await page.getByTestId('decision-result').waitFor()
  assert.match(
    await page.getByTestId('decision-result').innerText(),
    /پرونده رد شد و دلیل برای مشتری ثبت شد/
  )
  await page.waitForFunction(
    () =>
      document.querySelectorAll('[data-testid=identity-review-item]').length ===
      1
  )
  state = await p3State(page)
  assert.deepEqual(state.decisions[0], {
    accountId: 'e1111111-1111-4111-8111-111111111111',
    body: { decision: 'reject', reason: 'تصویر ناخوانا' },
    csrf: 'csrf-token',
  })

  await second.getByTestId('approve-e2222222-2222-4222-8222-222222222222').click()
  await page.waitForFunction(() =>
    (document.querySelector('[data-testid=decision-result]')?.textContent ?? '').includes(
      'اعتبار هدیه صادر شد'
    )
  )
  await page.getByTestId('identity-review-empty').waitFor()
  state = await p3State(page)
  assert.deepEqual(state.decisions[1], {
    accountId: 'e2222222-2222-4222-8222-222222222222',
    body: { decision: 'approve' },
    csrf: 'csrf-token',
  })

  await page.locator('button[data-status=approved]').click()
  await page
    .locator(
      '[data-testid=identity-review-item][data-status=approved]'
    )
    .waitFor()
  const requests = await p3Requests(page)
  assert.ok(
    requests.some(
      (r) =>
        r.method === 'GET' &&
        r.path === 'admin/identity/reviews?status=approved'
    )
  )
  assert.equal(
    await page.locator('[data-testid=identity-review-item] button[data-testid^=approve-]').count(),
    0
  )
  await page
    .getByRole('button', { name: 'دریافت تصویر کارت ملی' })
    .first()
    .click()
  await page.getByText('دریافت سند آغاز شد.').first().waitFor()
  const afterDownload = await p3Requests(page)
  assert.ok(
    afterDownload.some(
      (r) =>
        r.method === 'GET' &&
        r.path === 'admin/identity/documents/88888888-8888-4888-8888-888888888888'
    )
  )
  await page.setViewportSize({ width: 320, height: 800 })
  await page.evaluate(() => document.fonts.ready)
  await assertNoOverflow(page, 'p3 admin identity 320')
  await shot(page, 'p3-admin-identity-320')
  await page.setViewportSize({ width: 1280, height: 900 })
  await shot(page, 'p3-admin-identity-1280')
  await context.close()
}

async function testP3Contacts(browser) {
  const support = await openScenario(
    browser,
    'p3-contacts',
    1280,
    900,
    'variant=support'
  )
  const sp = support.page
  await sp
    .locator('[data-testid=contacts-table][data-table-state=ready]')
    .waitFor()
  await sp.getByTestId('support-readonly-notice').waitFor()
  assert.match(await sp.getByText('نمای پشتیبانی (فقط‌خواندنی)').innerText(), /پشتیبانی/)
  const supportTableText = await sp.getByTestId('contacts-table').innerText()
  assert.match(supportTableText, /0912\*\*\*0001/)
  assert.match(supportTableText, /علی ر\*\*\*/)
  assert.equal(supportTableText.includes('09120000001'), false)
  assert.equal(await sp.getByTestId('contact-create-form').count(), 0)
  assert.equal(await sp.getByTestId('import-tab').count(), 0)
  let requests = await p3Requests(sp)
  assert.ok(
    requests.some(
      (r) =>
        r.method === 'GET' &&
        r.path.startsWith('contacts') &&
        r.support === 'cccccccc-cccc-4ccc-8ccc-cccccccccccc'
    )
  )
  await sp.getByTestId('contacts-table').getByRole('button', { name: 'جزئیات' }).first().click()
  const supportDialog = sp.getByRole('dialog')
  await supportDialog.getByText('0912***0001').waitFor()
  assert.match(await supportDialog.innerText(), /0912\*\*\*0001/)
  assert.equal(await supportDialog.locator('#contact-edit-first-name').count(), 0)
  await sp.keyboard.press('Escape')
  await supportDialog.waitFor({ state: 'detached' })

  await sp.getByTestId('notebooks-tab').click()
  await sp.getByTestId('notebooks-panel').waitFor()
  await sp.getByText('دفترچه آزمایشی').waitFor()
  assert.equal(await sp.getByRole('button', { name: 'ساخت دفترچه' }).count(), 0)
  await shot(sp, 'p3-contacts-support-1280')
  await support.context.close()

  const { context, page } = await openScenario(browser, 'p3-contacts', 320, 800)
  await page
    .locator('[data-testid=contacts-table][data-table-state=ready]')
    .waitFor()
  await page.getByTestId('contact-create-form').waitFor()
  await assertNoOverflow(page, 'p3 contacts 320')
  await shot(page, 'p3-contacts-320')
  await page.setViewportSize({ width: 1280, height: 900 })
  await page.evaluate(() => document.fonts.ready)

  await page.locator('#create-contact-mobile').fill('09120000005')
  await page.locator('#create-contact-first-name').fill('سارا')
  await page
    .getByTestId('contact-create-form')
    .getByRole('button', { name: 'افزودن مخاطب' })
    .click()
  await page.getByText('مخاطب جدید ساخته شد.').waitFor()
  let state = await p3State(page)
  assert.deepEqual(state.createdPayload, {
    mobile: '09120000005',
    first_name: 'سارا',
    last_name: null,
  })
  requests = await p3Requests(page)
  const createRequest = requests.find(
    (r) => r.method === 'POST' && r.path === 'contacts'
  )
  assert.ok(createRequest)
  assert.equal(createRequest.csrf, 'csrf-token')
  await page
    .locator('[data-testid=contacts-table]')
    .getByText('09120000005')
    .waitFor()

  await page.locator('#contacts-search-q').fill('۰۹۱۲')
  await page.getByTestId('contacts-search-form').getByRole('button', { name: 'جستجو' }).click()
  await page.getByText('جستجوی فعال برای:').waitFor()
  requests = await p3Requests(page)
  const searchRequest = requests.find(
    (r) =>
      r.method === 'GET' &&
      r.path.startsWith('contacts?') &&
      new URLSearchParams(r.path.split('?')[1]).get('q') === '۰۹۱۲'
  )
  assert.ok(searchRequest)

  await page.getByTestId('import-tab').click()
  await page.getByTestId('import-panel').waitFor()
  await page.locator('#import-notebook').selectOption(
    '11111111-1111-4111-8111-111111111111'
  )
  await page.locator('#import-file').setInputFiles({
    name: 'contacts.csv',
    mimeType: 'text/csv',
    buffer: Buffer.from(
      'mobile,first_name,last_name\n09120000005,سارا,کریمی\n123,,\n',
      'utf8'
    ),
  })
  await page.locator('#mapping-mobile').fill(' mobile ')
  await page.locator('#mapping-first-name').fill(' first_name ')
  await page.getByRole('button', { name: 'ساخت پیش‌نمایش' }).click()
  await page.getByTestId('import-report').waitFor()
  state = await p3State(page)
  assert.equal(state.importUpload.formData.notebook_id, '11111111-1111-4111-8111-111111111111')
  assert.equal(state.importUpload.formData.file.name, 'contacts.csv')
  assert.equal(state.importUpload.formData.file.type, 'text/csv')
  assert.deepEqual(JSON.parse(state.importUpload.formData.mapping), {
    mobile: 'mobile',
    first_name: 'first_name',
  })
  let importRequests = await p3Requests(page)
  const previewRequest = importRequests.find(
    (r) => r.method === 'POST' && r.path === 'contacts/imports'
  )
  assert.ok(previewRequest)
  assert.equal(previewRequest.csrf, 'csrf-token')
  const reportText = await page.getByTestId('import-report').innerText()
  assert.match(reportText, /گزارش پیش‌نمایش/)
  assert.match(reportText, /شماره موبایل نامعتبر است/)
  assert.match(reportText, /پیش‌نمایش \(بدون تغییر در مخاطبین\)/)
  await page.setViewportSize({ width: 320, height: 800 })
  await page.evaluate(() => document.fonts.ready)
  await assertNoOverflow(page, 'p3 contacts import 320')
  await page.setViewportSize({ width: 1280, height: 900 })
  await page.evaluate(() => document.fonts.ready)

  await page.locator('#import-strategy').selectOption('replace')
  const confirmReplace = page.locator('input[name=confirm_replace]')
  await confirmReplace.waitFor()
  const commitButton = page.getByRole('button', {
    name: 'نهایی‌سازی ورود مخاطبین',
  })
  assert.equal(await commitButton.isDisabled(), true)
  await confirmReplace.check()
  assert.equal(await commitButton.isDisabled(), false)
  await commitButton.click()
  await page.getByTestId('import-commit-result').waitFor()
  state = await p3State(page)
  assert.deepEqual(state.importCommit, {
    strategy: 'replace',
    confirm_replace: true,
  })
  importRequests = await p3Requests(page)
  const commitRequest = importRequests.find(
    (r) =>
      r.method === 'POST' &&
      r.path === 'contacts/imports/f1111111-1111-4111-8111-111111111111/commit'
  )
  assert.ok(commitRequest)
  assert.equal(commitRequest.csrf, 'csrf-token')
  const commitText = await page.getByTestId('import-commit-result').innerText()
  assert.match(commitText, /ساخته‌شده/)
  assert.match(commitText, /ردشده/)
  assert.match(await page.getByTestId('import-report').innerText(), /نهایی‌شده/)
  await shot(page, 'p3-contacts-import-1280')
  await page.getByTestId('contacts-tab').click()
  await page.getByTestId('contacts-table').waitFor()

  await page
    .getByTestId('contacts-table')
    .getByRole('button', { name: 'جزئیات' })
    .first()
    .click()
  const dialog = page.getByRole('dialog')
  await dialog.getByTestId('contact-detail').waitFor()
  assert.match(await dialog.innerText(), /09120000001/)
  assert.equal(
    await dialog
      .locator(
        '#membership-11111111-1111-4111-8111-111111111111-22222222-2222-4222-8222-222222222222'
      )
      .inputValue(),
    'تهران'
  )
  await dialog.locator('#contact-edit-first-name').fill('علی‌رضا')
  await dialog.getByRole('button', { name: 'ذخیرهٔ نام مخاطب' }).click()
  await dialog.getByText('نام مخاطب ذخیره شد.').waitFor()
  requests = await p3Requests(page)
  const patchRequest = requests.find(
    (r) => r.method === 'PATCH' && r.path === 'contacts/33333333-3333-4333-8333-333333333333'
  )
  assert.ok(patchRequest)
  assert.deepEqual(patchRequest.body, {
    first_name: 'علی‌رضا',
    last_name: 'رضایی',
  })
  assert.equal(patchRequest.csrf, 'csrf-token')
  await page.keyboard.press('Escape')
  await dialog.waitFor({ state: 'detached' })
  await shot(page, 'p3-contacts-1280')
  await context.close()
}

async function testP3OtpSettings(browser) {
  const { context, page } = await openScenario(
    browser,
    'p3-otp-settings',
    320,
    800
  )
  await page.locator('[name=from]').waitFor()
  await assertNoOverflow(page, 'p3 otp settings 320')
  let requests = await p3Requests(page)
  assert.deepEqual(
    requests.map((request) => request.method + ' ' + request.path),
    ['GET settings/otp']
  )
  assert.equal(await page.locator('[name=from]').inputValue(), '500010')
  assert.equal(await page.locator('[name=variable]').inputValue(), 'verification-code')
  assert.equal(await page.locator('[name=mode]').inputValue(), 'pattern')
  assert.equal(await page.locator('[name=pattern_id]').inputValue(), '1891')
  assert.equal(await page.locator('[name=format]').inputValue(), 'string')
  assert.equal(await page.locator('[name=template]').count(), 0)
  assert.match(await page.locator('body').innerText(), /verification-code/)
  assert.equal((await page.locator('body').innerText()).includes('token'), false)

  await page.locator('[name=mode]').selectOption('text')
  assert.equal(await page.locator('[name=pattern_id]').count(), 0)
  assert.equal(await page.locator('[name=format]').count(), 0)
  const template = page.locator('[name=template]')
  await template.waitFor()
  assert.equal(await template.inputValue(), 'کد ورود شما: {code}')
  await page.locator('[name=variable]').fill('login-code')
  await page.locator('[name=password]').fill('current-pass-123')

  await template.fill('کد {login-code}')
  assert.match(await page.getByTestId('otp-preview').innerText(), /123456/)
  assert.equal(await page.locator('[name=enabled]').count(), 1)
  await template.fill('متن بدون جایگزین')
  await page.getByRole('button', { name: 'بررسی اتصال و ذخیره' }).click()
  await page.getByRole('alert').waitFor()
  assert.match(
    await page.getByRole('alert').innerText(),
    /مقادیر واردشده معتبر نیستند/
  )
  assert.equal((await p3Requests(page)).length, 1)

  await template.fill('کد تایید شما: {code}')
  await page.getByRole('button', { name: 'بررسی اتصال و ذخیره' }).click()
  await page
    .getByRole('status')
    .filter({ hasText: /تنظیمات ذخیره شد/ })
    .waitFor()
  requests = await p3Requests(page)
  assert.equal(requests.length, 2)
  const textPut = requests[1]
  assert.equal(textPut.method, 'PUT')
  assert.equal(textPut.path, 'settings/otp')
  assert.equal(textPut.csrf, 'csrf-token')
  assert.deepEqual(textPut.body, {
    enabled: true,
    provider: 'qmsms',
    mode: 'text',
    from: '500010',
    variable: 'login-code',
    template: 'کد تایید شما: {code}',
    token: '',
    password: 'current-pass-123',
  })
  assert.equal(await page.locator('[name=token]').inputValue(), '')
  assert.equal(await page.locator('[name=password]').inputValue(), '')
  await shot(page, 'p3-otp-settings-text-320')

  await page.locator('[name=mode]').selectOption('pattern')
  assert.equal(await template.count(), 0)
  const patternId = page.locator('[name=pattern_id]')
  await patternId.waitFor()
  assert.equal(await patternId.inputValue(), '1891')
  assert.equal(await page.locator('[name=format]').inputValue(), 'string')
  await page.locator('[name=mode]').selectOption('text')
  await template.waitFor()
  assert.equal(await template.inputValue(), 'کد تایید شما: {code}')
  await page.locator('[name=mode]').selectOption('pattern')
  await patternId.waitFor()
  assert.equal(await patternId.inputValue(), '1891')
  await patternId.fill('77')
  await page.locator('[name=format]').selectOption('object')
  await page.locator('[name=variable]').fill('verification-code')
  await page.locator('[name=password]').fill('current-pass-123')
  await page.getByRole('button', { name: 'بررسی اتصال و ذخیره' }).click()
  await page
    .getByRole('status')
    .filter({ hasText: /تنظیمات ذخیره شد/ })
    .waitFor()
  requests = await p3Requests(page)
  assert.equal(requests.length, 3)
  assert.deepEqual(requests[2].body, {
    mode: 'pattern',
    enabled: true,
    provider: 'qmsms',
    from: '500010',
    variable: 'verification-code',
    pattern_id: '77',
    format: 'object',
    token: '',
    password: 'current-pass-123',
  })
  await page.locator('[name=mode]').selectOption('text')
  await template.waitFor()
  assert.equal(await template.inputValue(), 'کد تایید شما: {code}')
  await page.locator('[name=mode]').selectOption('pattern')
  await patternId.waitFor()
  assert.equal(await patternId.inputValue(), '77')
  assert.equal(await page.locator('[name=format]').inputValue(), 'object')
  await page.setViewportSize({ width: 1280, height: 900 })
  await page.evaluate(() => document.fonts.ready)
  await shot(page, 'p3-otp-settings-pattern-1280')
  await context.close()
}

const browser = await chromium.launch({ ...(process.env.ZN_BROWSER_CHANNEL === 'bundled' ? {} : { channel: 'msedge' }), headless: true })
try {
  await testMoney(browser)
  await testJalali(browser)
  await testTableAndStats(browser)
  await testAdvanced(browser)
  await testDetail(browser)
  await testRecipient(browser)
  await testP3SignUp(browser)
  await testP3ForgotPassword(browser)
  await testP3Identity(browser)
  await testP3OtpSettings(browser)
  await testP3Recipients(browser)
  await testP3AdminIdentity(browser)
  await testP3Contacts(browser)
  console.log(
    'PASS isolated P2 + P3 components: money/Jalali/table/advanced/detail/recipient and P3 sign-up/recovery lifecycle, OTP settings delivery modes, identity readiness/upload/submit, recipients builder/gate/history, admin identity review/decision/filter/download, contacts support-read-only/customer create/search/import preview+replace-confirm+commit/detail; 320px no-overflow and screenshots captured'
  )
} finally {
  await browser.close()
}
