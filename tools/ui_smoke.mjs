/** Local project browser tests. Requires playwright-core in .zeenet/local/ui-test. */
import { chromium } from '../.zeenet/local/ui-test/node_modules/playwright-core/index.mjs'
import { mkdir, readFile, writeFile } from 'node:fs/promises'
import assert from 'node:assert/strict'
import path from 'node:path'

const stage = process.argv[2]
assert(['original', 'rtl', 'result'].includes(stage))
const origin = stage === 'result' ? 'http://localhost:8282' : 'http://127.0.0.1:8585'
const out = path.resolve('.zeenet/local/ui')
const extras = path.join(out, stage)
await mkdir(extras, { recursive: true })
const browser = await chromium.launch({ channel: 'msedge', headless: true })
const log = []
try {
  const context = await browser.newContext({
    locale: 'fa-IR', timezoneId: 'Asia/Tehran', deviceScaleFactor: 1,
    colorScheme: 'light', reducedMotion: 'reduce', serviceWorkers: 'block',
  })
  await context.route('**/*', route => {
    const url = new URL(route.request().url())
    return url.origin === origin ? route.continue() : route.abort()
  })
  const page = await context.newPage()
  const errors = []
  page.on('pageerror', error => errors.push(error.message))
  await page.clock.setFixedTime(new Date('2026-12-20T08:30:00Z'))
  if (stage !== 'result') {
    // Match random upstream chart samples for reference comparison, never in the app.
    await page.addInitScript(() => {
      let state = 17
      Math.random = () => (state = (state * 16807) % 2147483647) / 2147483647
    })
  }
  async function capture(route, width, file, theme = 'light') {
    const height = width === 1440 ? 900 : 844
    await page.setViewportSize({ width, height })
    await page.emulateMedia({ colorScheme: theme })
    const response = await page.goto(origin + route, {waitUntil:'domcontentloaded'})
    assert.equal(response.status(), 200)
    await page.locator('#root').filter({ hasText: /\S/ }).waitFor({timeout:30000})
    if (route === '/') {
      await page.getByRole('heading', {name: stage === 'original' ? 'Dashboard' : 'داشبورد', exact:true}).waitFor()
      if (stage === 'result') await page.locator('[data-api-state="ready"]').waitFor()
    }
    await page.evaluate(() => document.fonts.ready)
    await page.waitForLoadState('networkidle')
    const metrics = await page.evaluate(() => ({
      title:document.title, dir:document.documentElement.dir, width:document.documentElement.scrollWidth,
      heading:document.querySelector('h1,h2')?.textContent,
      regions:['header','[data-slot="sidebar"]','main','[data-slot="card"]'].map(selector=>{
        const el=document.querySelector(selector)
        if (!el) return null
        const {x,y,width,height}=el.getBoundingClientRect()
        return {x,y,width,height}
      })
    }))
    log.push({route, viewport:width, theme, ...metrics})
    if (route === '/') {
      assert.equal(metrics.dir, stage === 'original' ? 'ltr' : 'rtl')
      if (stage === 'result') assert(metrics.width <= width)
      else if (metrics.width > width) console.warn('Reference overflow', width, metrics.width)
    }
    await page.screenshot({path:file, animations:'disabled', fullPage:false})
    if (stage === 'result' && theme === 'light') {
      await page.getByRole('tab',{name:/تاریخچه/}).click()
      await page.getByRole('table').waitFor()
      await page.screenshot({path:path.join(extras,'history-'+width+'.png'), animations:'disabled'})
      if (width <= 400) {
        await page.locator('header').getByRole('button',{name:/منوی کناری/}).click()
        await page.getByRole('dialog').waitFor()
        await page.screenshot({path:path.join(extras,'menu-'+width+'.png'),animations:'disabled'})
        await page.keyboard.press('Escape')
        await page.getByRole('dialog').waitFor({state:'hidden'})
      }
    }
  }
  for (const width of [1440,390,320,360,375,400]) {
    const file = width === 1440 ? stage+'-desktop' : width === 390 ? stage+'-mobile' : null
    await capture('/', width, file ? path.join(out,file+'.png') : path.join(extras,width+'.png'))
  }
  await capture('/',1440,path.join(extras,'dark.png'),'dark')
  if (stage === 'original') {
    const tree = (await readFile('web/src/routeTree.gen.ts','utf8')).split('interface FileRoutesByFullPath {')[1].split('}')[0]
    for (const [,route] of tree.matchAll(/'([^']+)': typeof/g)) {
      if (route === '/' || route.startsWith('/clerk')) continue
      const url = route.replace('$error','404')
      await capture(url,1440,path.join(extras,url.slice(1).replaceAll('/','-')+'.png'))
    }
  }
  if (stage === 'result') {
    const endpoint = origin+'/api/v1/dashboard'
    await page.route(endpoint,route=>route.abort(),{times:1})
    await page.reload()
    await page.locator('[data-api-state="error"]').waitFor()
    await page.screenshot({path:path.join(extras,'error.png')})
    await page.getByRole('button',{name:'تلاش دوباره'}).click()
    await page.locator('[data-api-state="ready"]').waitFor()
  }
  assert.deepEqual(errors,[])
  console.log(stage, 'PASS', log.length)
} finally {
  await writeFile(path.join(extras,'metrics.json'), JSON.stringify(log,null,2))
  await browser.close()
}
