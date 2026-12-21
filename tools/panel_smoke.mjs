// Serve local build files in the browser. All API traffic goes to the isolated real test stack.
import { chromium } from '../.zeenet/local/ui-test/node_modules/playwright-core/index.mjs'
import assert from 'node:assert/strict'
import path from 'node:path'

const origin = 'http://127.0.0.1:18080'
const browser = await chromium.launch({ channel: 'msedge', headless: true })
try {
  const page = await browser.newPage({ locale: 'fa-IR', serviceWorkers: 'block' })
  await page.route('**/*', route => {
    const url = new URL(route.request().url())
    if (url.origin !== origin) return route.abort()
    if (url.pathname.startsWith('/api/')) return route.continue()
    const file = url.pathname === '/' ? 'index.html' : url.pathname.slice(1)
    if (!/^(index\.html|assets\/[\w.-]+|images\/[\w.-]+)$/.test(file)) return route.abort()
    return route.fulfill({ path: path.resolve('web/dist', file) })
  })
  await page.goto(origin)
  const login = page.getByRole('button', { name: 'دریافت کد ورود' })
  await login.waitFor()
  for (const width of [320, 360, 375, 390, 400, 768, 1024, 1280, 1440]) {
    await page.setViewportSize({ width, height: width === 1440 ? 900 : 844 })
    await page.evaluate(() => document.fonts.ready)
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
    await page.screenshot({path: '.zeenet/local/ui/login-' + width + '.png'})
  }
  const reveal = page.getByRole('button', {name:'نمایش رمز عبور'})
  await reveal.click()
  assert.equal(await reveal.getAttribute('aria-pressed'),'true')
  await reveal.click()
  await page.locator('[name=mobile]').fill('invalid')
  await page.locator('[name=password]').fill(crypto.randomUUID())
  const response = page.waitForResponse(r => r.url() === origin + '/api/v1/login')
  await login.click()
  assert.equal((await response).status(),422)
  await page.getByRole('alert').waitFor()
  assert.equal(await page.locator('[name=challenge]').count(),0)
  assert.equal(await page.locator('[name=code]').count(),0)
  await page.route('**/api/v1/login', route => route.abort())
  await login.click()
  await page.getByText('ارتباط با سرویس برقرار نشد.', {exact:false}).waitFor()
  assert.equal((await page.request.get(origin + '/api/v1/session')).status(), 401)
  console.log('PASS guest, responsive mobile/password form, invalid login rejected and no session')
} finally {
  await browser.close()
}
