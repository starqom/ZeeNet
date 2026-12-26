// Serve the local build in a browser. API traffic goes to the isolated real test stack.
// Synthetic fixtures are written only to the isolated test database/Redis and removed in finally.
import { chromium } from '../.zeenet/local/ui-test/node_modules/playwright-core/index.mjs'
import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'
import path from 'node:path'

const origin = 'http://127.0.0.1:18080'
const captureTemplate = process.env.ZN_CAPTURE_TEMPLATE === '1'
const extraAccounts = Array.from(
  { length: 10 },
  (_, index) =>
    '99999999-9999-4999-8999-' + String(index + 1).padStart(12, '0')
)
const IDS = {
  accountA: '11111111-1111-4111-8111-111111111111',
  accountB: '22222222-2222-4222-8222-222222222222',
  accountC: '55555555-5555-4555-8555-555555555555',
  accountD: '66666666-6666-4666-8666-666666666666',
  accountE: '77777777-7777-4777-8777-777777777777',
  admin: '33333333-3333-4333-8333-333333333333',
  otherAdmin: '88888888-8888-4888-8888-888888888888',
  customer: '44444444-4444-4444-8444-444444444444',
  extra: extraAccounts,
}
const ADMIN_PASSWORD = 'Synthetic-Admin-Pass-2026'
const OTHER_ADMIN_PASSWORD = 'Synthetic-Other-Pass-2026'
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms))
const persianDigits = '۰۱۲۳۴۵۶۷۸۹'
const toPersianDigits = (value) =>
  String(value).replace(/\d/g, (digit) => persianDigits[Number(digit)])

function tehranJalaliDate(iso) {
  const parts = new Intl.DateTimeFormat('en-u-ca-persian', {
    timeZone: 'Asia/Tehran',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).formatToParts(new Date(iso))
  const part = (type) => parts.find((item) => item.type === type)?.value
  return `${part('year')}/${part('month')}/${part('day')}`
}

function isTargetsUrl(url) {
  return url.startsWith(origin + '/api/v1/admin/support-targets?')
}

function waitForTargetsResponse(page, predicate = () => true) {
  return page.waitForResponse(
    (response) =>
      isTargetsUrl(response.url()) &&
      response.request().method() === 'GET' &&
      predicate(new URL(response.url()).searchParams, response)
  )
}

async function userRowLabels(page) {
  return page
    .locator('[data-testid=users-data-table] tbody tr')
    .evaluateAll((rows) =>
      rows.map((row) =>
        (row.querySelector('td[data-column=label]')?.textContent ?? '').trim()
      )
    )
}

const fixturePhp = String.raw`<?php
require 'vendor/autoload.php';
$app = require 'bootstrap/app.php';
$app->make(Illuminate\Contracts\Console\Kernel::class)->bootstrap();

use Illuminate\Cookie\CookieValuePrefix;
use Illuminate\Support\Facades\Cache;
use Illuminate\Support\Facades\Crypt;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Str;

$payload = json_decode(base64_decode('__PAYLOAD__'), true, 512, JSON_THROW_ON_ERROR);
$ids = $payload['ids'];

function fixtureActors(array $ids): array
{
    return [$ids['admin'], $ids['otherAdmin'], $ids['customer']];
}

function fixtureAccounts(array $ids): array
{
    return array_merge(
        [$ids['accountA'], $ids['accountB'], $ids['accountC'], $ids['accountD'], $ids['accountE']],
        $ids['extra'] ?? []
    );
}

function cleanupFixture(array $ids, array $sessions): void
{
    $actors = fixtureActors($ids);
    $accounts = fixtureAccounts($ids);
    foreach ($sessions as $sid) {
        if (is_string($sid) && preg_match('/\A[a-zA-Z0-9]{40}\z/', $sid)) {
            Cache::forget($sid);
        }
    }
    DB::table('panel_audit')->where(function ($q) use ($actors, $accounts): void {
        $q->whereIn('actor_id', $actors)->orWhereIn('target_id', $accounts);
    })->delete();
    DB::table('support_sessions')->where(function ($q) use ($actors, $accounts): void {
        $q->whereIn('actor_id', $actors)->orWhereIn('account_id', $accounts);
    })->delete();
    DB::table('panel_grants')->where(function ($q) use ($actors, $accounts): void {
        $q->whereIn('principal_id', $actors)->orWhereIn('account_id', $accounts);
    })->delete();
    DB::table('login_challenges')->whereIn('principal_id', $actors)->delete();
    DB::table('otp_dispatches')->whereIn('actor_id', $actors)->delete();
    DB::table('otp_settings')->whereIn('owner_id', $actors)->delete();
    DB::table('panel_principals')->whereIn('id', $actors)->delete();
    DB::table('accounts')->whereIn('id', $accounts)->delete();
}

function sessionCookie(string $actor, string $role, ?string $scope, int $version, string $csrf): array
{
    $name = config('session.cookie');
    $store = app('session')->driver();
    $sid = Str::random(40);
    $store->setId($sid);
    $store->start();
    $store->flush();
    $store->regenerateToken();
    $store->put([
        '_token' => $csrf,
        'actor' => $actor,
        'role' => $role,
        'scope' => $scope,
        'version' => $version,
    ]);
    $store->save();
    $prefix = CookieValuePrefix::create($name, app('encrypter')->getKey());
    $cookie = app('encrypter')->encrypt($prefix.$sid, false);

    return ['cookie_name' => $name, 'cookie_value' => $cookie, 'sid' => $sid, 'csrf' => $csrf];
}

if ($payload['action'] === 'cleanup') {
    cleanupFixture($ids, $payload['sessions'] ?? []);
    echo json_encode(['status' => 'cleaned']), PHP_EOL;
    exit(0);
}

if ($payload['action'] === 'mutate') {
    $op = $payload['op'] ?? '';
    if ($op === 'expire_support') {
        DB::table('support_sessions')->where('actor_id', $ids['admin'])
            ->whereNull('ended_at')->update(['expires_at' => now()->subMinute()]);
    } elseif ($op === 'revoke_read') {
        DB::table('panel_grants')->where('principal_id', $ids['admin'])
            ->where('account_id', $payload['account'])->where('ability', 'account.read')
            ->update(['revoked_at' => now()]);
    } elseif ($op === 'restore_grants') {
        DB::table('panel_grants')->where('principal_id', $ids['admin'])
            ->where('account_id', $payload['account'])->update(['revoked_at' => null]);
    } elseif ($op === 'expire_one') {
        DB::table('support_sessions')->where('id', $payload['support_id'])
            ->whereNull('ended_at')->update(['expires_at' => now()->subMinute()]);
    } elseif ($op === 'seed_extra') {
        $now = now();
        foreach ($payload['accounts'] as $account) {
            DB::table('accounts')->insert([
                'id' => $account,
                'created_at' => $now->copy()->subDays(90),
                'updated_at' => $now->copy()->subDays(90),
            ]);
            foreach (['support.open', 'account.read', 'account.created_at'] as $ability) {
                DB::table('panel_grants')->insert([
                    'principal_id' => $ids['admin'], 'account_id' => $account,
                    'ability' => $ability, 'granted_at' => $now,
                ]);
            }
        }
    } elseif ($op === 'cleanup_extra') {
        foreach (['panel_audit' => 'target_id', 'support_sessions' => 'account_id', 'panel_grants' => 'account_id'] as $table => $column) {
            DB::table($table)->whereIn($column, $payload['accounts'])->delete();
        }
        DB::table('accounts')->whereIn('id', $payload['accounts'])->delete();
    } else {
        throw new RuntimeException('Unknown mutate op');
    }
    echo json_encode(['status' => 'mutated']), PHP_EOL;
    exit(0);
}

if ($payload['action'] === 'seed') {
    if (DB::table('otp_settings')->where('id', 1)->where('owner_id', '!=', $ids['admin'])->exists()) {
        throw new RuntimeException('An unrelated local owner row exists; refusing to replace it.');
    }
    DB::transaction(function () use ($ids, $payload): void {
        cleanupFixture($ids, []);
        $now = now();
        foreach ([
            $ids['accountA'] => $now,
            $ids['accountB'] => $now->copy()->subDays(60),
            $ids['accountC'] => $now,
            $ids['accountE'] => $now,
        ] as $account => $createdAt) {
            DB::table('accounts')->insert([
                'id' => $account, 'created_at' => $createdAt, 'updated_at' => $createdAt,
            ]);
        }
        DB::table('accounts')->insert([
            'id' => $ids['accountD'], 'disabled_at' => $now, 'created_at' => $now, 'updated_at' => $now,
        ]);
        DB::table('panel_principals')->insert([
            [
                'id' => $ids['admin'], 'account_id' => null, 'role' => 'admin',
                'password_hash' => Illuminate\Support\Facades\Hash::make($payload['admin_password']),
                'session_version' => 1,
            ],
            [
                'id' => $ids['otherAdmin'], 'account_id' => null, 'role' => 'admin',
                'password_hash' => Illuminate\Support\Facades\Hash::make($payload['other_admin_password']),
                'session_version' => 1,
            ],
            [
                'id' => $ids['customer'], 'account_id' => $ids['accountB'], 'role' => 'customer',
                'password_hash' => null, 'session_version' => 1,
            ],
        ]);
        foreach ([$ids['accountA'], $ids['accountB']] as $account) {
            foreach (['support.open', 'account.read', 'account.created_at'] as $ability) {
                DB::table('panel_grants')->insert([
                    'principal_id' => $ids['admin'], 'account_id' => $account,
                    'ability' => $ability, 'granted_at' => $now,
                ]);
            }
        }
        foreach (['support.open', 'account.read'] as $ability) {
            DB::table('panel_grants')->insert([
                'principal_id' => $ids['admin'], 'account_id' => $ids['accountD'],
                'ability' => $ability, 'granted_at' => $now,
            ]);
        }
        DB::table('panel_grants')->insert([
            'principal_id' => $ids['admin'], 'account_id' => $ids['accountE'],
            'ability' => 'account.read', 'granted_at' => $now,
        ]);
        $configuration = [
            'token' => $payload['fixture_token'], 'from' => '1234', 'pattern_id' => 12,
            'variable' => 'code', 'format' => 'string',
        ];
        DB::table('otp_settings')->insert([
            'id' => 1, 'owner_id' => $ids['admin'],
            'configuration' => Crypt::encryptString(json_encode($configuration, JSON_THROW_ON_ERROR)),
            'updated_at' => $now,
        ]);
    });
    $admin = sessionCookie($ids['admin'], 'admin', null, 1, Str::random(40));
    $adminSecond = sessionCookie($ids['admin'], 'admin', null, 1, Str::random(40));
    $otherAdmin = sessionCookie($ids['otherAdmin'], 'admin', null, 1, Str::random(40));
    $customer = sessionCookie($ids['customer'], 'customer', $ids['accountB'], 1, Str::random(40));
    echo json_encode([
        'status' => 'seeded', 'admin' => $admin, 'adminSecond' => $adminSecond,
        'otherAdmin' => $otherAdmin, 'customer' => $customer, 'ids' => $ids,
    ], JSON_UNESCAPED_SLASHES), PHP_EOL;
    exit(0);
}

http_response_code(400);
`

function runFixture(payload) {
  const script = fixturePhp.replace(
    '__PAYLOAD__',
    Buffer.from(JSON.stringify(payload), 'utf8').toString('base64')
  )
  const output = execFileSync(
    'docker',
    ['exec', '-i', '-u', 'www-data', 'zeenet-test-app-1', 'php'],
    { input: script, encoding: 'utf8' }
  ).trim()
  return JSON.parse(output.split(/\r?\n/).pop())
}

async function preparePage(context) {
  const page = await context.newPage()
  await page.route('**/*', (route) => {
    const url = new URL(route.request().url())
    if (url.origin !== origin) return route.abort()
    if (url.pathname.startsWith('/api/')) return route.continue()
    if (
      url.pathname === '/' ||
      url.pathname === '/users' ||
      url.pathname === '/settings' ||
      url.pathname === '/settings/' ||
      url.pathname === '/settings/profile' ||
      url.pathname === '/settings/account' ||
      url.pathname === '/settings/notifications' ||
      url.pathname === '/settings/otp'
    ) {
      return route.fulfill({ path: path.resolve('web/dist/index.html') })
    }
    const file = url.pathname.slice(1)
    if (!/^(assets\/[\w.-]+|images\/[\w.-]+)$/.test(file)) return route.abort()
    return route.fulfill({ path: path.resolve('web/dist', file) })
  })
  return page
}

async function addSession(context, session) {
  await context.addCookies([
    {
      name: session.cookie_name,
      value: session.cookie_value,
      domain: '127.0.0.1',
      path: '/api/v1',
      httpOnly: true,
      sameSite: 'Strict',
    },
  ])
}

async function browserFetch(page, pathName, options = {}) {
  return page.evaluate(
    async ({ pathName, options }) => {
      const method = options.method ?? 'GET'
      const response = await fetch('/api/v1/' + pathName, {
        cache: 'no-store',
        credentials: 'same-origin',
        ...options,
        method,
        headers: {
          Accept: 'application/json',
          ...(method !== 'GET' ? { 'Content-Type': 'application/json' } : {}),
          ...(options.headers ?? {}),
        },
      })
      let body = null
      try {
        body = await response.json()
      } catch {}
      return {
        status: response.status,
        cache: response.headers.get('cache-control') ?? '',
        body,
      }
    },
    { pathName, options }
  )
}

function assertPrivateCache(cache) {
  assert.match(cache, /no-store/i)
  assert.match(cache, /private/i)
}

async function assertNoOverflow(page, label) {
  const result = await page.evaluate(() => {
    const width = innerWidth
    const offenders = []
    for (const element of document.querySelectorAll('body *')) {
      const rect = element.getBoundingClientRect()
      if (rect.width === 0 && rect.height === 0) continue
      if (rect.right > width + 1 || rect.left < -1) {
        offenders.push({
          tag: element.tagName,
          aria: element.getAttribute('aria-label'),
          text: (element.textContent ?? '').trim().slice(0, 30),
          slot: element.getAttribute('data-slot'),
          left: Math.round(rect.left),
          right: Math.round(rect.right),
          top: Math.round(rect.top),
        })
      }
    }
    const wide = []
    for (const element of document.querySelectorAll('body *')) {
      const style = getComputedStyle(element)
      if (element.scrollWidth > element.clientWidth + 1 && element.clientWidth > 0) {
        wide.push({
          tag: element.tagName,
          cls: String(element.className).slice(0, 60),
          scrollWidth: element.scrollWidth,
          clientWidth: element.clientWidth,
          overflowX: style.overflowX,
        })
      }
    }
    return {
      fits: document.documentElement.scrollWidth <= width,
      scrollWidth: document.documentElement.scrollWidth,
      width,
      offenders: offenders.slice(0, 8),
      wide: wide.slice(0, 6),
    }
  })
  assert(
    result.fits,
    'horizontal overflow: ' + label + ' ' + JSON.stringify(result)
  )
}

async function assertResponsive(page, widths, label) {
  await page.evaluate(() => document.fonts.ready)
  for (const width of widths) {
    await page.setViewportSize({ width, height: width === 360 ? 800 : 900 })
    // Let width transitions (e.g. header search) settle after a viewport change.
    await page.waitForTimeout(350)
    await page.evaluate(() => document.fonts.ready)
    await assertNoOverflow(page, label + ' at ' + width)
  }
}

async function currentSession(page) {
  const result = await browserFetch(page, 'session')
  return result
}

async function openSupportFromUsers(page, label, reason) {
  const row = page.getByRole('row').filter({ hasText: label })
  await row.getByRole('button', { name: 'ورود به پنل این کاربر' }).click()
  const dialog = page.getByRole('alertdialog')
  await dialog.waitFor()
  if (reason !== '') {
    await dialog.getByLabel('دلیل پشتیبانی').fill(reason)
  }
  const submitted = page.waitForResponse(
    (r) =>
      r.url().includes('/api/v1/accounts/') &&
      r.url().endsWith('/support') &&
      r.request().method() === 'POST'
  )
  await dialog.getByRole('button', { name: 'تأیید و ورود به پشتیبانی' }).click()
  const response = await submitted
  assert.equal(response.status(), 200)
  await page.locator('[data-testid=support-banner]').waitFor()
}

async function endSupportViaBanner(page) {
  const closed = page.waitForResponse(
    (r) =>
      r.url() === origin + '/api/v1/support' &&
      r.request().method() === 'DELETE'
  )
  await page.getByRole('button', { name: 'پایان پشتیبانی' }).click()
  const response = await closed
  assert.equal(response.status(), 200)
  await page.getByRole('button', { name: 'پایان پشتیبانی' }).waitFor({ state: 'detached' })
}

async function openSidebarOnMobile(page) {
  const account = page.getByRole('button', { name: 'منوی حساب کاربری' })
  if (!(await account.isVisible().catch(() => false))) {
    await page
      .locator('header')
      .getByRole('button', { name: 'باز و بسته کردن منوی کناری' })
      .click()
  }
  await account.waitFor()
}

const browser = await chromium.launch({ channel: 'msedge', headless: true })
let seeded = null
const extraPages = []
try {
  // Guest flow on the compiled build against the isolated test API.
  const guestContext = await browser.newContext({
    locale: 'fa-IR',
    serviceWorkers: 'block',
  })
  const guest = await preparePage(guestContext)
  await guest.goto(origin)
  const login = guest.getByRole('button', { name: 'دریافت کد ورود' })
  await login.waitFor()
  assert.equal(await guest.evaluate(() => document.documentElement.dir), 'rtl')
  assert.equal(await guest.getByRole('textbox', { name: 'شماره موبایل' }).count(), 1)
  for (const width of [320, 360, 375, 390, 400, 768, 1024, 1280, 1440]) {
    await guest.setViewportSize({ width, height: width === 1440 ? 900 : 844 })
    await guest.evaluate(() => document.fonts.ready)
    await assertNoOverflow(guest, 'login at ' + width)
    await guest.screenshot({ path: '.zeenet/local/ui/login-' + width + '.png' })
  }
  const reveal = guest.getByRole('button', { name: 'نمایش رمز عبور' })
  await reveal.click()
  assert.equal(await reveal.getAttribute('aria-pressed'), 'true')
  await reveal.click()
  await guest.locator('[name=mobile]').fill('invalid')
  await guest.locator('[name=password]').fill(crypto.randomUUID())
  const badLogin = guest.waitForResponse((r) => r.url() === origin + '/api/v1/login')
  await login.click()
  assert.equal((await badLogin).status(), 422)
  await guest.getByRole('alert').waitFor()
  assert.equal(await guest.locator('[name=challenge]').count(), 0)
  assert.equal(await guest.locator('[name=code]').count(), 0)
  await guest.route('**/api/v1/login', (route) => route.abort())
  const networkLogin = guest.waitForEvent('requestfailed')
  await login.click()
  await networkLogin
  await guest
    .getByText('ارتباط با سرویس برقرار نشد.', { exact: false })
    .waitFor()
  assert.equal((await guest.request.get(origin + '/api/v1/session')).status(), 401)
  await guestContext.close()

  // Seed synthetic accounts, grants, OTP settings and real server sessions.
  const fixtureToken = 'synthetic-' + crypto.randomUUID()
  seeded = runFixture({
    action: 'seed',
    ids: IDS,
    fixture_token: fixtureToken,
    admin_password: ADMIN_PASSWORD,
    other_admin_password: OTHER_ADMIN_PASSWORD,
  })
  const cacheHeaders = []
  const recordResponse = (response) => {
    if (response.url().startsWith(origin + '/api/v1/'))
      cacheHeaders.push({
        url: response.url(),
        status: response.status(),
        cache: response.headers()['cache-control'] ?? '',
      })
  }

  // Authorized owner admin: users list, states, details, support flow, settings and logout.
  const adminContext = await browser.newContext({
    locale: 'fa-IR',
    serviceWorkers: 'block',
    viewport: { width: 1440, height: 900 },
  })
  await addSession(adminContext, seeded.admin)
  const admin = await preparePage(adminContext)
  admin.on('response', recordResponse)
  await admin.goto(origin)
  const initialSession = await currentSession(admin)
  assert.equal(initialSession.status, 200)
  assert.equal(initialSession.body.actor_id, IDS.admin)
  assert.equal(initialSession.body.role, 'admin')
  assert.equal(initialSession.body.can_configure, true)
  const adminCsrf = initialSession.body.csrf
  assertPrivateCache(initialSession.cache)
  await admin.getByRole('heading', { name: 'داشبورد', exact: true }).waitFor()
  assert.equal(await admin.locator('[name=account]').count(), 0)
  assert.equal(await admin.locator('[name=reason]').count(), 0)
  assert.equal(await admin.locator('[data-testid=session-bar]').count(), 0)
  assert.equal(await admin.locator('header').count(), 1)
  await assertResponsive(admin, [360, 768, 1440], 'admin dashboard')
  await admin.setViewportSize({ width: 1440, height: 900 })
  if (captureTemplate) {
    await admin.locator('[data-api-state="ready"]').waitFor()
    await admin.evaluate(() => document.fonts.ready)
    await admin.screenshot({ path: '.zeenet/local/ui/result-desktop.png' })
    await admin.setViewportSize({ width: 390, height: 844 })
    await admin.waitForTimeout(350)
    await admin.evaluate(() => document.fonts.ready)
    await assertNoOverflow(admin, 'result mobile')
    await admin.screenshot({ path: '.zeenet/local/ui/result-mobile.png' })
    await admin.setViewportSize({ width: 1440, height: 900 })
    await admin.waitForTimeout(350)
  }

  // Light/dark toggle and collapsed desktop sidebar account menu.
  await admin.getByRole('button', { name: 'تغییر پوسته' }).click()
  await admin.getByRole('menuitem', { name: 'تاریک' }).click()
  assert.equal(await admin.evaluate(() => document.documentElement.classList.contains('dark')), true)
  await admin.screenshot({ path: '.zeenet/local/ui/zn-r1-admin-dashboard-dark.png' })
  await admin.getByRole('button', { name: 'تغییر پوسته' }).click()
  await admin.getByRole('menuitem', { name: 'روشن' }).click()
  assert.equal(await admin.evaluate(() => document.documentElement.classList.contains('dark')), false)
  await admin.screenshot({ path: '.zeenet/local/ui/zn-r1-admin-dashboard-before.png' })

  const headerTrigger = admin
    .locator('header')
    .getByRole('button', { name: 'باز و بسته کردن منوی کناری' })
  await headerTrigger.click()
  await admin.locator('[data-slot=sidebar][data-state=collapsed]').first().waitFor()
  await admin.getByRole('button', { name: 'منوی حساب کاربری' }).click()
  await admin.getByRole('menuitem', { name: 'خروج از حساب' }).waitFor()
  await admin.keyboard.press('Escape')
  await headerTrigger.click()
  await admin.locator('[data-slot=sidebar][data-state=expanded]').first().waitFor()

  // Discoverability: open users from the sidebar, then loading, error and retry states.
  let targetRouteMode = 'delay'
  let releaseTargets
  const targetsGate = new Promise((resolve) => {
    releaseTargets = resolve
  })
  await admin.route('**/api/v1/admin/support-targets*', async (route) => {
    if (targetRouteMode === 'delay') {
      await targetsGate
      return route.continue()
    }
    if (targetRouteMode === 'abort') return route.abort('failed')
    return route.continue()
  })
  await admin.getByRole('button', { name: 'کاربران' }).click()
  await admin.getByRole('link', { name: 'فهرست کاربران' }).click()
  await admin.getByText('در حال دریافت فهرست کاربران…').waitFor()
  releaseTargets()
  await admin.getByRole('heading', { name: 'فهرست کاربران', exact: true }).waitFor()
  const table = admin.getByRole('table', { name: 'فهرست کاربران دارای مجوز پشتیبانی' })
  await table.waitFor()
  await admin.getByRole('row').filter({ hasText: 'حساب کاربری 1111' }).waitFor()
  await admin.getByRole('row').filter({ hasText: 'حساب کاربری 2222' }).waitFor()
  assert.equal(await table.getByRole('row').count(), 3)
  assert.equal(await admin.getByText('حساب کاربری 5555').count(), 0)
  assert.equal(await admin.getByText('حساب کاربری 6666').count(), 0)
  assert.equal(await admin.getByText('حساب کاربری 7777').count(), 0)
  await admin.getByText('••••-••••-••••-1111').waitFor()
  await admin.getByText('••••-••••-••••-2222').waitFor()
  await admin.screenshot({ path: '.zeenet/local/ui/zn-r1-users-before.png' })
  await assertResponsive(admin, [360, 768, 1440], 'users list')
  await admin.setViewportSize({ width: 1440, height: 900 })

  targetRouteMode = 'abort'
  await admin.getByRole('button', { name: 'به‌روزرسانی' }).click()
  await admin.getByText('دریافت فهرست کاربران ممکن نشد', { exact: true }).waitFor()
  const retryUsers = admin
    .getByTestId('users-data-table')
    .getByRole('button', { name: 'تلاش دوباره', exact: true })
  await retryUsers.waitFor()
  targetRouteMode = 'continue'
  await retryUsers.click()
  await table.waitFor()
  await admin.unroute('**/api/v1/admin/support-targets*')

  // Row actions are independent; eye details do not open support, and row click does nothing.
  const rowA = admin.getByRole('row').filter({ hasText: 'حساب کاربری 1111' })
  const rowB = admin.getByRole('row').filter({ hasText: 'حساب کاربری 2222' })
  assert.equal(await rowA.getByRole('button', { name: 'مشاهده جزئیات کاربر' }).count(), 1)
  assert.equal(await rowA.getByRole('button', { name: 'ورود به پنل این کاربر' }).count(), 1)
  assert.equal(await rowB.getByRole('button', { name: 'مشاهده جزئیات کاربر' }).count(), 1)
  assert.equal(await rowB.getByRole('button', { name: 'ورود به پنل این کاربر' }).count(), 1)
  await rowA.getByText('حساب کاربری 1111', { exact: true }).click()
  assert.equal(await admin.getByRole('alertdialog').count(), 0)
  const eyeA = rowA.getByRole('button', { name: 'مشاهده جزئیات کاربر' })
  await eyeA.focus()
  await sleep(80)
  await admin.keyboard.press('Enter')
  const details = admin.getByRole('dialog')
  await details.waitFor()
  await details.getByText('••••-••••-••••-1111').waitFor()
  assert.equal(await admin.getByRole('alertdialog').count(), 0)
  await sleep(350)
  await admin.keyboard.press('Escape')
  await details.waitFor({ state: 'detached' })
  await admin.waitForFunction(
    () =>
      document.activeElement?.getAttribute('aria-label') ===
      'مشاهده جزئیات کاربر',
    null,
    { timeout: 1500 }
  )

  // Empty reason and cancel; server-side target tamper and rejected disabled/partial targets.
  await rowA.getByRole('button', { name: 'ورود به پنل این کاربر' }).click()
  let supportDialog = admin.getByRole('alertdialog')
  await supportDialog.waitFor()
  await supportDialog.getByText('حساب کاربری 1111').waitFor()
  await supportDialog.getByText('••••-••••-••••-1111').waitFor()
  assert.equal(await supportDialog.locator('input[name=account], input[name=target]').count(), 0)
  assert.equal(await supportDialog.getByLabel('دلیل پشتیبانی').count(), 1)
  await supportDialog.getByLabel('دلیل پشتیبانی').fill('   ')
  await supportDialog.getByRole('button', { name: 'تأیید و ورود به پشتیبانی' }).click()
  await supportDialog.getByText('وارد کردن دلیل پشتیبانی الزامی است.').waitFor()
  assert.equal((await currentSession(admin)).body.support_id, null)
  await supportDialog.getByRole('button', { name: 'انصراف' }).click()
  await supportDialog.waitFor({ state: 'detached' })
  await admin.waitForFunction(
    () =>
      document.activeElement?.getAttribute('aria-label') ===
      'ورود به پنل این کاربر',
    null,
    { timeout: 1500 }
  )
  for (const target of [IDS.accountC, IDS.accountD, IDS.accountE, IDS.admin]) {
    const tampered = await browserFetch(admin, 'accounts/' + target + '/support', {
      method: 'POST',
      headers: { 'X-CSRF-TOKEN': adminCsrf },
      body: JSON.stringify({ reason: 'synthetic tamper attempt' }),
    })
    assert.equal(tampered.status, 404)
    assertPrivateCache(tampered.cache)
  }
  assert.equal((await currentSession(admin)).body.support_id, null)

  // Network failure and mismatched response in the support dialog.
  const supportAUrl = new RegExp('/api/v1/accounts/' + IDS.accountA + '/support$')
  await rowA.getByRole('button', { name: 'ورود به پنل این کاربر' }).click()
  supportDialog = admin.getByRole('alertdialog')
  await supportDialog.getByLabel('دلیل پشتیبانی').fill('بررسی شبکه')
  await admin.route(supportAUrl, (route) => route.abort('failed'))
  await supportDialog.getByRole('button', { name: 'تأیید و ورود به پشتیبانی' }).click()
  await supportDialog.getByText('ورود به حالت پشتیبانی انجام نشد.', { exact: false }).waitFor()
  await admin.unroute(supportAUrl)
  await admin.route(supportAUrl, (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      headers: { 'Cache-Control': 'private, no-store' },
      body: JSON.stringify({
        diagnostics: true,
        can_configure: false,
        actor_id: IDS.admin,
        role: 'admin',
        mobile_verified: true,
        identity_status: null,
        admin_permissions: [],
        account_id: IDS.accountB,
        support_id: crypto.randomUUID(),
        csrf: adminCsrf,
        navigation_generation: 'mock-support-generation',
        navigation: [
          {
            title: 'فضای کاری',
            items: [
              {
                title: 'داشبورد',
                url: '/',
                icon: 'dashboard',
                status: 'ready',
              },
            ],
          },
        ],
      }),
    })
  )
  await supportDialog.getByRole('button', { name: 'تأیید و ورود به پشتیبانی' }).click()
  await supportDialog
    .getByText('پاسخ سرور با حساب انتخاب‌شده مطابقت نداشت', { exact: false })
    .waitFor()
  assert.equal((await currentSession(admin)).body.support_id, null)
  await admin.unroute(supportAUrl)
  await supportDialog.getByRole('button', { name: 'انصراف' }).click()
  await supportDialog.waitFor({ state: 'detached' })

  // Late response for an old target is discarded after closing the dialog.
  await admin.route(supportAUrl, async (route) => {
    await sleep(700)
    try {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        headers: { 'Cache-Control': 'private, no-store' },
        body: JSON.stringify({
          diagnostics: true,
          can_configure: false,
          actor_id: IDS.admin,
          role: 'admin',
          mobile_verified: true,
          identity_status: null,
          admin_permissions: [],
          account_id: IDS.accountA,
          support_id: crypto.randomUUID(),
          csrf: adminCsrf,
          navigation_generation: 'mock-late-generation',
          navigation: [
            {
              title: 'فضای کاری',
              items: [
                {
                  title: 'داشبورد',
                  url: '/',
                  icon: 'dashboard',
                  status: 'ready',
                },
              ],
            },
          ],
        }),
      })
    } catch {
      // The browser aborted the stale request when the dialog closed.
    }
  })
  await rowA.getByRole('button', { name: 'ورود به پنل این کاربر' }).click()
  supportDialog = admin.getByRole('alertdialog')
  await supportDialog.getByLabel('دلیل پشتیبانی').fill('پاسخ دیرهنگام')
  await supportDialog.getByRole('button', { name: 'تأیید و ورود به پشتیبانی' }).click()
  await admin.keyboard.press('Escape')
  await supportDialog.waitFor({ state: 'detached' })
  await sleep(900)
  assert.equal(new URL(admin.url()).pathname, '/users')
  assert.equal(await admin.locator('[data-testid=support-banner]').count(), 0)
  assert.equal((await currentSession(admin)).body.support_id, null)
  await admin.unroute(supportAUrl)

  // Double-submit prevention, real support open A, banner and support-mode boundaries.
  let supportPosts = 0
  await admin.route(supportAUrl, async (route) => {
    supportPosts += 1
    await sleep(400)
    await route.continue()
  })
  await rowA.getByRole('button', { name: 'ورود به پنل این کاربر' }).click()
  supportDialog = admin.getByRole('alertdialog')
  await supportDialog.getByLabel('دلیل پشتیبانی').fill('بازبینی محلی پشتیبانی الف')
  const confirmSupport = supportDialog.locator('button').last()
  await confirmSupport.click()
  await sleep(120)
  assert.equal(supportPosts, 1)
  assert.equal(await confirmSupport.isDisabled(), true)
  await confirmSupport.evaluate((element) => element.click())
  await sleep(120)
  assert.equal(supportPosts, 1)
  await admin.locator('[data-testid=support-banner]').waitFor()
  await admin.getByRole('heading', { name: 'داشبورد حساب', exact: true }).waitFor()
  assert.equal(new URL(admin.url()).pathname, '/')
  await admin.unroute(supportAUrl)
  const bannerA = admin.locator('[data-testid=support-banner]')
  assert.match(await bannerA.innerText(), /••••-••••-••••-1111/)
  assert.equal(await admin.getByText('مدیریت', { exact: true }).count(), 0)
  assert.equal(await admin.getByRole('link', { name: 'پیامک ورود' }).count(), 0)
  await admin.screenshot({ path: '.zeenet/local/ui/zn-r1-support-a.png' })
  const supportA = (await currentSession(admin)).body
  assert.equal(supportA.actor_id, IDS.admin)
  assert.equal(supportA.account_id, IDS.accountA)
  assert.ok(supportA.support_id)
  assert.equal(supportA.can_configure, false)
  assert.deepEqual(
    supportA.navigation.map((group) => group.title),
    ['فضای کاری']
  )
  const supportSidebar = admin.locator('[data-slot=sidebar]').first()
  assert.equal(
    await supportSidebar.getByRole('link', { name: 'پروفایل', exact: true }).count(),
    0
  )
  assert.equal(
    await supportSidebar
      .getByRole('link', { name: 'مرکز تنظیمات', exact: true })
      .count(),
    0
  )
  assertPrivateCache((await currentSession(admin)).cache)

  const supportAHeaders = { 'X-Support-Id': supportA.support_id }
  const queueDuringSupport = await browserFetch(admin, 'admin/queue')
  assert.equal(queueDuringSupport.status, 403)
  assertPrivateCache(queueDuringSupport.cache)
  const settingsDuringSupport = await browserFetch(admin, 'settings/otp')
  assert.equal(settingsDuringSupport.status, 403)
  const listDuringSupport = await browserFetch(admin, 'admin/support-targets')
  assert.equal(listDuringSupport.status, 403)
  const accountAWithSupport = await browserFetch(admin, 'accounts/' + IDS.accountA, {
    headers: supportAHeaders,
  })
  assert.equal(accountAWithSupport.status, 200)
  assert.equal(accountAWithSupport.body.id, IDS.accountA)
  assertPrivateCache(accountAWithSupport.cache)
  assert.equal(
    (await browserFetch(admin, 'accounts/' + IDS.accountA)).status,
    404
  )
  assert.equal(
    (
      await browserFetch(admin, 'accounts/' + IDS.accountB, {
        headers: supportAHeaders,
      })
    ).status,
    404
  )
  await admin.goto(origin + '/settings/otp')
  await admin.getByRole('heading', { name: 'تنظیمات پیامک ورود', exact: true }).waitFor()
  await admin.getByText('دسترسی مجاز نیست', { exact: true }).waitFor()
  await admin.goto(origin + '/users')
  await admin.getByText('حالت پشتیبانی فعال است', { exact: true }).waitFor()
  await admin.goto(origin + '/')
  await admin.getByRole('heading', { name: 'داشبورد حساب', exact: true }).waitFor()
  await admin.screenshot({ path: '.zeenet/local/ui/zn-r1-support-a-after.png' })

  // End support returns to the admin list and preserves the admin session.
  await endSupportViaBanner(admin)
  await admin.getByRole('heading', { name: 'فهرست کاربران', exact: true }).waitFor()
  assert.equal(new URL(admin.url()).pathname, '/users')
  assert.equal(await admin.locator('[data-testid=support-banner]').count(), 0)
  const afterEndA = (await currentSession(admin)).body
  assert.equal(afterEndA.actor_id, IDS.admin)
  assert.equal(afterEndA.support_id, null)
  assert.equal(afterEndA.can_configure, true)
  await admin.getByRole('button', { name: 'تنظیمات' }).waitFor()

  // Expiry and revocation invalidate support server-side and restore admin access.
  await openSupportFromUsers(admin, 'حساب کاربری 2222', 'بازبینی محلی پشتیبانی ب')
  const supportB = (await currentSession(admin)).body
  assert.equal(supportB.account_id, IDS.accountB)
  await admin.screenshot({ path: '.zeenet/local/ui/zn-r1-support-b.png' })
  runFixture({ action: 'mutate', ids: IDS, op: 'expire_support' })
  await admin.reload()
  await admin.getByRole('heading', { name: 'داشبورد', exact: true }).waitFor()
  assert.equal(await admin.locator('[data-testid=support-banner]').count(), 0)
  assert.equal((await currentSession(admin)).body.support_id, null)
  assert.equal((await browserFetch(admin, 'settings/otp')).status, 200)
  assert.equal(
    (
      await browserFetch(admin, 'accounts/' + IDS.accountB, {
        headers: { 'X-Support-Id': supportB.support_id },
      })
    ).status,
    404
  )

  await admin.goto(origin + '/users')
  await table.waitFor()
  await openSupportFromUsers(admin, 'حساب کاربری 2222', 'بازبینی پس از انقضا')
  const supportB2 = (await currentSession(admin)).body
  assert.equal(supportB2.account_id, IDS.accountB)
  runFixture({ action: 'mutate', ids: IDS, op: 'revoke_read', account: IDS.accountB })
  await admin.reload()
  await admin.getByRole('heading', { name: 'داشبورد', exact: true }).waitFor()
  assert.equal(await admin.locator('[data-testid=support-banner]').count(), 0)
  await admin.goto(origin + '/users')
  await table.waitFor()
  await admin.getByRole('row').filter({ hasText: 'حساب کاربری 1111' }).waitFor()
  assert.equal(await admin.getByText('حساب کاربری 2222').count(), 0)
  assert.equal(
    (
      await browserFetch(admin, 'accounts/' + IDS.accountB, {
        headers: { 'X-Support-Id': supportB2.support_id },
      })
    ).status,
    404
  )
  runFixture({ action: 'mutate', ids: IDS, op: 'restore_grants', account: IDS.accountB })
  await admin.reload()
  await table.waitFor()
  await admin.getByRole('row').filter({ hasText: 'حساب کاربری 2222' }).waitFor()

  // OTP settings reachable from the sidebar and direct URL; token never returned to browser.
  await admin.getByRole('button', { name: 'تنظیمات' }).click()
  const settingsResponsePromise = admin.waitForResponse(
    (r) => r.url() === origin + '/api/v1/settings/otp' && r.request().method() === 'GET'
  )
  await admin.getByRole('link', { name: 'پیامک ورود' }).click()
  const settingsResponse = await settingsResponsePromise
  assert.equal(settingsResponse.status(), 200)
  const settingsJson = await settingsResponse.json()
  assert.equal(Object.prototype.hasOwnProperty.call(settingsJson, 'token'), false)
  assert.equal(JSON.stringify(settingsJson).includes(fixtureToken), false)
  assert.equal(settingsJson.from, '1234')
  assert.equal(settingsJson.mode, 'pattern')
  assert.equal(settingsJson.pattern_id, 12)
  assert.equal(settingsJson.variable, 'code')
  assert.equal(settingsJson.format, 'string')
  assert.equal(settingsJson.template, 'کد ورود شما: {code}')
  await admin.getByRole('heading', { name: 'تنظیمات پیامک ورود', exact: true }).waitFor()
  assert.equal(new URL(admin.url()).pathname, '/settings/otp')
  const settingsNavLink = admin
    .getByRole('navigation', { name: 'بخش‌های تنظیمات' })
    .getByRole('link', { name: 'پیامک ورود' })
  assert.equal(await settingsNavLink.getAttribute('data-active'), 'true')
  assert.equal(
    await admin
      .locator('[data-slot=sidebar]')
      .getByRole('link', { name: 'پیامک ورود' })
      .count(),
    1
  )
  assert.equal(await admin.locator('[name=from]').inputValue(), '1234')
  assert.equal(await admin.locator('[name=mode]').inputValue(), 'pattern')
  assert.equal(await admin.locator('[name=pattern_id]').inputValue(), '12')
  assert.equal(await admin.locator('[name=variable]').inputValue(), 'code')
  assert.equal(await admin.locator('[name=format]').inputValue(), 'string')
  assert.equal(await admin.locator('[name=template]').count(), 0)
  assert.equal(await admin.locator('[name=token]').inputValue(), '')
  assert.equal(await admin.locator('[name=token]').getAttribute('type'), 'password')
  assert.equal((await admin.locator('body').innerText()).includes(fixtureToken), false)
  await admin.screenshot({ path: '.zeenet/local/ui/zn-r1-otp-settings.png' })
  await assertResponsive(admin, [360, 768, 1440], 'otp settings')
  await admin.setViewportSize({ width: 1440, height: 900 })
  await admin.reload()
  await admin.locator('[name=from]').waitFor()
  assert.equal(await admin.locator('[name=from]').inputValue(), '1234')
  await admin.locator('[name=password]').fill('wrong-synthetic-password')
  const patternRequestPromise = admin.waitForRequest(
    (r) => r.url() === origin + '/api/v1/settings/otp' && r.method() === 'PUT'
  )
  const wrongPassword = admin.waitForResponse(
    (r) => r.url() === origin + '/api/v1/settings/otp' && r.request().method() === 'PUT'
  )
  await admin.getByRole('button', { name: 'بررسی اتصال و ذخیره' }).click()
  assert.equal((await wrongPassword).status(), 403)
  assert.deepEqual((await patternRequestPromise).postDataJSON(), {
    enabled: true,
    provider: 'qmsms',
    mode: 'pattern',
    from: '1234',
    variable: 'code',
    pattern_id: '12',
    format: 'string',
    token: '',
    password: 'wrong-synthetic-password',
  })
  await admin
    .getByText('مجوز یا رمز عبور واردشده معتبر نیست.')
    .waitFor()

  await admin.locator('[name=mode]').selectOption('text')
  assert.equal(await admin.locator('[name=pattern_id]').count(), 0)
  assert.equal(await admin.locator('[name=format]').count(), 0)
  assert.equal(
    await admin.locator('[name=template]').inputValue(),
    'کد ورود شما: {code}'
  )
  await admin.locator('[name=variable]').fill('login-code')
  await admin.locator('[name=template]').fill('کد سفارشی شما: {code}')
  await admin.screenshot({ path: '.zeenet/local/ui/zn-r1-otp-settings-text.png' })
  const textRequestPromise = admin.waitForRequest(
    (r) => r.url() === origin + '/api/v1/settings/otp' && r.method() === 'PUT'
  )
  const textWrongPassword = admin.waitForResponse(
    (r) => r.url() === origin + '/api/v1/settings/otp' && r.request().method() === 'PUT'
  )
  await admin.getByRole('button', { name: 'بررسی اتصال و ذخیره' }).click()
  assert.equal((await textWrongPassword).status(), 403)
  assert.deepEqual((await textRequestPromise).postDataJSON(), {
    enabled: true,
    provider: 'qmsms',
    mode: 'text',
    from: '1234',
    variable: 'login-code',
    template: 'کد سفارشی شما: {code}',
    token: '',
    password: 'wrong-synthetic-password',
  })
  const unchangedSettings = await browserFetch(admin, 'settings/otp')
  assert.equal(unchangedSettings.body.from, '1234')
  assert.equal(unchangedSettings.body.mode, 'pattern')
  assert.equal(unchangedSettings.body.variable, 'code')
  assert.equal(unchangedSettings.body.template, 'کد ورود شما: {code}')
  assert.equal(unchangedSettings.body.pattern_id, 12)

  // A second cookie-independent admin session can hold another target at the same time.
  const secondContext = await browser.newContext({
    locale: 'fa-IR',
    serviceWorkers: 'block',
    viewport: { width: 768, height: 900 },
  })
  await addSession(secondContext, seeded.adminSecond)
  const second = await preparePage(secondContext)
  second.on('response', recordResponse)
  await second.goto(origin + '/users')
  await second.getByRole('heading', { name: 'فهرست کاربران', exact: true }).waitFor()
  await openSupportFromUsers(second, 'حساب کاربری 1111', 'نشست دوم پشتیبانی الف')
  const secondSupport = (await currentSession(second)).body
  assert.equal(secondSupport.account_id, IDS.accountA)

  await admin.goto(origin + '/users')
  await table.waitFor()
  await openSupportFromUsers(admin, 'حساب کاربری 2222', 'نشست اول پشتیبانی ب')
  const firstSupport = (await currentSession(admin)).body
  assert.equal(firstSupport.account_id, IDS.accountB)
  assert.notEqual(firstSupport.support_id, secondSupport.support_id)
  assert.match(
    await admin.locator('[data-testid=support-banner]').innerText(),
    /••••-••••-••••-2222/
  )
  assert.match(
    await second.locator('[data-testid=support-banner]').innerText(),
    /••••-••••-••••-1111/
  )
  assert.equal(
    (
      await browserFetch(admin, 'accounts/' + IDS.accountB, {
        headers: { 'X-Support-Id': firstSupport.support_id },
      })
    ).status,
    200
  )
  assert.equal(
    (
      await browserFetch(admin, 'accounts/' + IDS.accountA, {
        headers: { 'X-Support-Id': secondSupport.support_id },
      })
    ).status,
    404
  )
  assert.equal(
    (
      await browserFetch(second, 'accounts/' + IDS.accountA, {
        headers: { 'X-Support-Id': secondSupport.support_id },
      })
    ).status,
    200
  )
  assert.equal(
    (
      await browserFetch(second, 'accounts/' + IDS.accountB, {
        headers: { 'X-Support-Id': firstSupport.support_id },
      })
    ).status,
    404
  )
  await endSupportViaBanner(second)
  await endSupportViaBanner(admin)
  await secondContext.close()

  // Same browser context, two tabs: broadcast sync and stale-tab rejection after target switch.
  await admin.goto(origin + '/users')
  await table.waitFor()
  const adminTab2 = await preparePage(adminContext)
  adminTab2.on('response', recordResponse)
  await adminTab2.goto(origin + '/')
  await adminTab2.getByRole('heading', { name: 'داشبورد', exact: true }).waitFor()
  await openSupportFromUsers(admin, 'حساب کاربری 1111', 'همگام‌سازی دو زبانه الف')
  await adminTab2.locator('[data-testid=support-banner]').waitFor()
  await adminTab2.getByRole('heading', { name: 'داشبورد حساب', exact: true }).waitFor()
  const staleSupportAId = (await currentSession(adminTab2)).body.support_id
  assert.ok(staleSupportAId)
  await endSupportViaBanner(admin)
  await adminTab2.getByRole('heading', { name: 'داشبورد', exact: true }).waitFor()
  await table.waitFor()
  await openSupportFromUsers(admin, 'حساب کاربری 2222', 'همگام‌سازی دو زبانه ب')
  await adminTab2.locator('[data-testid=support-banner]').waitFor()
  assert.match(
    await adminTab2.locator('[data-testid=support-banner]').innerText(),
    /••••-••••-••••-2222/
  )
  assert.equal(
    (
      await browserFetch(adminTab2, 'accounts/' + IDS.accountA, {
        headers: { 'X-Support-Id': staleSupportAId },
      })
    ).status,
    404
  )
  const currentSupportBId = (await currentSession(adminTab2)).body.support_id
  assert.equal(
    (
      await browserFetch(adminTab2, 'accounts/' + IDS.accountA, {
        headers: { 'X-Support-Id': currentSupportBId },
      })
    ).status,
    404
  )
  assert.equal(
    (
      await browserFetch(adminTab2, 'accounts/' + IDS.accountB, {
        headers: { 'X-Support-Id': currentSupportBId },
      })
    ).status,
    200
  )
  await endSupportViaBanner(admin)
  await adminTab2.getByRole('heading', { name: 'داشبورد', exact: true }).waitFor()

  // P2-05: server-driven navigation, settings hub/profile, and explicit under-construction pages.
  await admin.goto(origin + '/')
  await admin.getByRole('heading', { name: 'داشبورد', exact: true }).waitFor()
  const p2Session = (await currentSession(admin)).body
  assert.deepEqual(
    p2Session.navigation.map((group) => group.title),
    ['فضای کاری', 'حساب کاربری', 'مدیریت']
  )
  const p2AccountGroup = p2Session.navigation.find(
    (group) => group.title === 'حساب کاربری'
  )
  const p2ManagementGroup = p2Session.navigation.find(
    (group) => group.title === 'مدیریت'
  )
  assert.deepEqual(
    p2AccountGroup.items.map((item) => [item.title, item.status]),
    [
      ['پروفایل', 'ready'],
      ['مرکز تنظیمات', 'ready'],
      ['امنیت حساب', 'under_construction'],
      ['اعلان‌ها', 'under_construction'],
    ]
  )
  assert.deepEqual(
    p2ManagementGroup.items.map((item) => item.title),
    ['کاربران', 'تنظیمات']
  )
  const p2Sidebar = admin.locator('[data-slot=sidebar]').first()
  await p2Sidebar.getByRole('link', { name: 'پروفایل', exact: true }).waitFor()
  await p2Sidebar
    .getByRole('link', { name: 'مرکز تنظیمات', exact: true })
    .waitFor()
  assert.match(
    await p2Sidebar.getByRole('link', { name: /امنیت حساب/ }).innerText(),
    /در حال ساخت/
  )
  assert.match(
    await p2Sidebar.getByRole('link', { name: /اعلان‌ها/ }).innerText(),
    /در حال ساخت/
  )
  assert.equal(
    await p2Sidebar.getByRole('button', { name: 'کاربران', exact: true }).count(),
    1
  )
  assert.equal(
    await p2Sidebar.getByRole('button', { name: 'تنظیمات', exact: true }).count(),
    1
  )
  await p2Sidebar.getByRole('link', { name: /امنیت حساب/ }).click()
  await admin.waitForURL('**/settings/account')
  await admin.getByRole('heading', { name: 'مرکز تنظیمات', exact: true }).waitFor()
  await admin
    .getByRole('heading', { name: 'امنیت حساب', exact: true, level: 3 })
    .waitFor()
  assert.equal(await admin.locator('main [data-construction=true]').count(), 1)
  assert.match(await admin.locator('main').innerText(), /در حال ساخت/)
  assert.equal(await admin.locator('main input, main textarea, main select, main form').count(), 0)
  await admin.screenshot({ path: '.zeenet/local/ui/p2-settings-account.png' })
  const p2SettingsNav = admin.getByRole('navigation', {
    name: 'بخش‌های تنظیمات',
  })
  assert.equal(
    await p2SettingsNav.getByRole('link', { name: /امنیت حساب/ }).getAttribute('data-active'),
    'true'
  )
  assert.match(
    await p2SettingsNav.getByRole('link', { name: /امنیت حساب/ }).innerText(),
    /در حال ساخت/
  )
  await admin
    .getByRole('link', { name: 'بازگشت به مرکز تنظیمات', exact: true })
    .click()
  await admin.waitForURL('**/settings')
  await admin
    .getByRole('heading', { name: 'صفحه‌های تنظیمات', exact: true })
    .waitFor()
  assert.deepEqual(
    await admin
      .locator('[data-section-status]')
      .evaluateAll((nodes) =>
        nodes.map((node) => node.getAttribute('data-section-status'))
      ),
    ['ready', 'under_construction', 'under_construction', 'ready']
  )
  await admin.screenshot({ path: '.zeenet/local/ui/p2-settings-hub.png' })
  await admin
    .getByRole('link', { name: /مشاهدهٔ صفحهٔ پروفایل/ })
    .click()
  await admin.waitForURL('**/settings/profile')
  await admin
    .getByRole('heading', { name: 'پروفایل', exact: true, level: 3 })
    .waitFor()
  const p2ProfileText = await admin.locator('main').innerText()
  assert.match(p2ProfileText, new RegExp(IDS.admin))
  assert.match(p2ProfileText, /مدیر/)
  assert.equal(p2ProfileText.includes(adminCsrf), false)
  assert.equal(await admin.locator('main input, main textarea, main select, main form').count(), 0)
  await admin.screenshot({ path: '.zeenet/local/ui/p2-settings-profile.png' })
  await p2SettingsNav
    .getByRole('link', { name: 'مرکز تنظیمات', exact: true })
    .click()
  await admin.waitForURL('**/settings')
  await p2SettingsNav.getByRole('link', { name: /اعلان‌ها/ }).click()
  await admin.waitForURL('**/settings/notifications')
  await admin
    .getByRole('heading', { name: 'اعلان‌ها', exact: true, level: 3 })
    .waitFor()
  assert.equal(await admin.locator('main [data-construction=true]').count(), 1)
  assert.match(await admin.locator('main').innerText(), /در حال ساخت/)
  assert.equal(await admin.locator('main input, main textarea, main select, main form').count(), 0)
  assert.equal(
    await p2SettingsNav.getByRole('link', { name: /اعلان‌ها/ }).getAttribute('data-active'),
    'true'
  )
  await admin.screenshot({ path: '.zeenet/local/ui/p2-settings-notifications.png' })
  await admin.setViewportSize({ width: 360, height: 800 })
  await admin.evaluate(() => document.fonts.ready)
  await admin.waitForTimeout(350)
  await assertNoOverflow(admin, 'settings notifications at 360')
  await admin.goto(origin + '/settings')
  await admin
    .getByRole('heading', { name: 'مرکز تنظیمات', exact: true })
    .waitFor()
  await admin.evaluate(() => document.fonts.ready)
  await admin.waitForTimeout(350)
  await assertNoOverflow(admin, 'settings hub at 360')
  await admin.screenshot({ path: '.zeenet/local/ui/p2-settings-hub-360.png' })
  const p2SettingsSelect = admin.getByRole('combobox', {
    name: 'انتخاب بخش تنظیمات',
  })
  await p2SettingsSelect.click()
  await admin.getByRole('option', { name: /اعلان‌ها/ }).click()
  await admin.waitForURL('**/settings/notifications')
  await admin
    .getByRole('heading', { name: 'اعلان‌ها', exact: true, level: 3 })
    .waitFor()
  await admin
    .locator('main')
    .getByRole('link', { name: 'بازگشت به مرکز تنظیمات', exact: true })
    .click()
  await admin.waitForURL('**/settings')
  await admin.setViewportSize({ width: 1440, height: 900 })
  await admin.evaluate(() => document.fonts.ready)
  await admin.waitForTimeout(350)
  await admin
    .locator('main')
    .getByRole('link', { name: 'بازگشت به داشبورد', exact: true })
    .last()
    .click()
  await admin.getByRole('heading', { name: 'داشبورد', exact: true }).waitFor()

  // P2-06..P2-10: production users page server query, filters, stats, persistence and table.
  await admin.evaluate(() => {
    localStorage.clear()
    sessionStorage.removeItem('zeenet_support_return')
  })
  const initialTargetsPromise = waitForTargetsResponse(
    admin,
    (params) => params.get('page') === '1' && params.get('per_page') === '10'
  )
  await admin.goto(origin + '/users')
  const initialTargetsResponse = await initialTargetsPromise
  assert.equal(initialTargetsResponse.status(), 200)
  const initialTargetsJson = await initialTargetsResponse.json()
  const initialParams = new URL(initialTargetsResponse.url()).searchParams
  assert.equal(initialParams.get('sort'), 'created_at')
  assert.equal(initialParams.get('dir'), 'desc')
  assert.equal(initialParams.get('page'), '1')
  assert.equal(initialParams.get('per_page'), '10')
  assert.equal(initialParams.get('q'), null)
  assert.equal(initialParams.get('status'), null)
  assert.equal(initialParams.get('created_from'), null)
  assert.equal(initialParams.get('created_to'), null)
  assert.equal(initialTargetsJson.pagination.total, 2)
  assert.equal(initialTargetsJson.pagination.total_pages, 1)
  assert.deepEqual(initialTargetsJson.stats, {
    total: 2,
    new: 1,
    established: 1,
    unknown: 0,
    new_percent: 50,
  })
  assert.deepEqual(initialTargetsJson.filters.statuses, {
    all: 2,
    new: 1,
    established: 1,
    unknown: 0,
  })
  const targetA = initialTargetsJson.targets.find(
    (target) => target.account_id === IDS.accountA
  )
  const targetB = initialTargetsJson.targets.find(
    (target) => target.account_id === IDS.accountB
  )
  assert.ok(targetA?.created_at)
  assert.ok(targetB?.created_at)
  assert.equal(targetA.status, 'new')
  assert.equal(targetB.status, 'established')
  assert.equal(targetA.masked_id, '••••-••••-••••-1111')
  assert.equal(targetB.masked_id, '••••-••••-••••-2222')
  const jalaliA = tehranJalaliDate(targetA.created_at)
  const jalaliB = tehranJalaliDate(targetB.created_at)
  assert.notEqual(jalaliA, jalaliB)
  await admin.getByRole('heading', { name: 'فهرست کاربران', exact: true }).waitFor()
  const usersTable = admin.getByRole('table', {
    name: 'فهرست کاربران دارای مجوز پشتیبانی',
  })
  await usersTable.waitFor()
  await usersTable
    .locator('tbody tr')
    .filter({ hasText: 'حساب کاربری 1111' })
    .waitFor()
  await usersTable
    .locator('tbody tr')
    .filter({ hasText: 'حساب کاربری 2222' })
    .waitFor()
  assert.deepEqual(await userRowLabels(admin), [
    'حساب کاربری 1111',
    'حساب کاربری 2222',
  ])
  await usersTable.getByText('جدید', { exact: true }).waitFor()
  await usersTable.getByText('قدیمی‌تر', { exact: true }).waitFor()

  const p2Stats = admin.getByTestId('page-stats-strip')
  assert.equal(await p2Stats.locator('[data-stat-id]').count(), 5)
  assert.deepEqual(
    await p2Stats
      .locator('[data-stat-id]')
      .evaluateAll((nodes) =>
        nodes.map((node) => node.getAttribute('data-stat-id'))
      ),
    ['total', 'new', 'established', 'unknown', 'new_percent']
  )
  const readStatValues = async () =>
    p2Stats.locator('[data-stat-id]').evaluateAll((nodes) =>
      Object.fromEntries(
        nodes.map((node) => [
          node.getAttribute('data-stat-id'),
          node.querySelector('[data-stat-value]')?.textContent?.trim() ?? '',
        ])
      )
    )
  assert.deepEqual(await readStatValues(), {
    total: '2',
    new: '1',
    established: '1',
    unknown: '0',
    new_percent: '50٪',
  })
  const p2LayoutTops = await admin.evaluate(() => {
    const top = (selector) =>
      document.querySelector(selector)?.getBoundingClientRect().top ?? -1
    return {
      strip: top('[data-testid=page-stats-strip]'),
      filter: top('[data-testid=universal-advanced-filter]'),
      table: top('[data-testid=table-scroll-region]'),
    }
  })
  assert.ok(
    p2LayoutTops.strip < p2LayoutTops.filter &&
      p2LayoutTops.filter < p2LayoutTops.table,
    'five stats cards render before filter and table: ' +
      JSON.stringify(p2LayoutTops)
  )
  const p2Filter = admin.getByTestId('universal-advanced-filter')
  const p2Q = p2Filter.locator('input[name=q]')
  const p2Status = p2Filter.locator('select[name=status]')
  const p2RangeFrom = p2Filter.locator('input[id$="-created_range-from"]')
  const p2RangeTo = p2Filter.locator('input[id$="-created_range-to"]')
  await p2Q.waitFor()
  assert.equal(await p2Q.getAttribute('name'), 'q')
  assert.equal(await p2Status.getAttribute('name'), 'status')
  assert.equal(await p2RangeFrom.getAttribute('data-valid'), 'true')
  assert.equal(await p2RangeTo.getAttribute('data-valid'), 'true')
  const filterFieldNames = await p2Filter
    .locator('input, select, textarea')
    .evaluateAll((nodes) =>
      nodes.map((node) => node.getAttribute('name') ?? node.id)
    )
  assert.ok(
    filterFieldNames.every((name) => !/action|masked|label|account_id/i.test(name)),
    'actions/data columns are excluded from filter fields: ' +
      JSON.stringify(filterFieldNames)
  )
  assert.equal(await p2Filter.getByText('عملیات', { exact: true }).count(), 0)
  const p2TableHeaders = await usersTable
    .locator('thead th')
    .evaluateAll((nodes) =>
      nodes.map((node) => node.getAttribute('data-column'))
    )
  assert.deepEqual(p2TableHeaders, [
    'label',
    'masked_id',
    'created_at',
    'status',
    'actions',
  ])
  const p2ActionInfo = await usersTable
    .locator('tbody tr')
    .first()
    .evaluate((row) => {
      const cells = [...row.querySelectorAll('td')]
      const lastCell = cells[cells.length - 1]
      const buttons = [...lastCell.querySelectorAll('button')]
      const lastButton = buttons[buttons.length - 1]
      return {
        cells: cells.map((cell) => cell.getAttribute('data-column')),
        lastColumn: lastCell.getAttribute('data-column'),
        buttonCount: buttons.length,
        firstAction: buttons[0]?.getAttribute('data-action'),
        lastAction: lastButton?.getAttribute('data-action'),
        lastIsFinalChild:
          lastButton === lastButton?.parentElement?.lastElementChild,
        cellsAfterActions: cells.slice(cells.indexOf(lastCell) + 1).length,
        headers: [...row.closest('table').querySelectorAll('thead th')].map(
          (th) => th.getAttribute('data-column')
        ),
      }
    })
  assert.deepEqual(p2ActionInfo.cells, p2TableHeaders)
  assert.equal(p2ActionInfo.lastColumn, 'actions')
  assert.equal(p2ActionInfo.buttonCount, 2)
  assert.equal(p2ActionInfo.firstAction, 'support')
  assert.equal(p2ActionInfo.lastAction, 'details')
  assert.equal(p2ActionInfo.lastIsFinalChild, true)
  assert.equal(p2ActionInfo.cellsAfterActions, 0)
  assert.equal(p2ActionInfo.headers[p2ActionInfo.headers.length - 1], 'actions')
  await admin.screenshot({ path: '.zeenet/local/ui/p2-users-desktop.png' })

  // 320px: five-card single horizontal row, independent table scroll and single-line rows.
  await assertResponsive(admin, [320, 768, 1440], 'P2 users page')
  await admin.setViewportSize({ width: 320, height: 900 })
  await admin.evaluate(() => document.fonts.ready)
  await admin.waitForTimeout(350)
  await assertNoOverflow(admin, 'P2 users page at 320')
  const p2SmallChecks = await admin.evaluate(() => {
    const strip = document.querySelector('[data-testid=page-stats-strip]')
    const cards = [...strip.querySelectorAll('[data-stat-id]')]
    const region = document.querySelector('[data-testid=table-scroll-region]')
    const cells = [...document.querySelectorAll('table tbody td')]
    return {
      cardCount: cards.length,
      cardTops: new Set(
        cards.map((card) => Math.round(card.getBoundingClientRect().top))
      ).size,
      stripScrolls: strip.scrollWidth > strip.clientWidth,
      stripTabIndex: strip.tabIndex,
      regionScrolls: region.scrollWidth > region.clientWidth,
      regionTabIndex: region.tabIndex,
      headers: [...document.querySelectorAll('table thead th')].map(
        (th) => th.getAttribute('data-column')
      ),
      rowCount: document.querySelectorAll('table tbody tr').length,
      allCellsNowrap: cells.every(
        (cell) => getComputedStyle(cell).whiteSpace === 'nowrap'
      ),
      tallCells: cells.filter(
        (cell) => Math.round(cell.getBoundingClientRect().height) >= 80
      ).length,
    }
  })
  assert.equal(p2SmallChecks.cardCount, 5)
  assert.equal(p2SmallChecks.cardTops, 1)
  assert.equal(p2SmallChecks.stripScrolls, true)
  assert.equal(p2SmallChecks.stripTabIndex, 0)
  assert.equal(p2SmallChecks.regionScrolls, true)
  assert.equal(p2SmallChecks.regionTabIndex, 0)
  assert.deepEqual(p2SmallChecks.headers, [
    'label',
    'masked_id',
    'created_at',
    'status',
    'actions',
  ])
  assert.equal(p2SmallChecks.rowCount, 2)
  assert.equal(p2SmallChecks.allCellsNowrap, true)
  assert.equal(p2SmallChecks.tallCells, 0)
  await admin.screenshot({ path: '.zeenet/local/ui/p2-users-320.png' })
  await admin.setViewportSize({ width: 1440, height: 900 })
  await admin.evaluate(() => document.fonts.ready)
  await admin.waitForTimeout(350)

  // Jalali date range in production filter: reversed range blocks, single-day applies UTC bounds.
  await p2RangeFrom.fill(toPersianDigits(jalaliA))
  await p2RangeTo.fill(toPersianDigits(jalaliB))
  await admin
    .getByRole('alert')
    .filter({ hasText: 'تاریخ پایان نباید پیش از تاریخ شروع باشد.' })
    .waitFor()
  assert.equal(
    await admin.getByRole('button', { name: 'اعمال فیلتر' }).isDisabled(),
    true
  )
  await p2RangeFrom.fill(toPersianDigits(jalaliA))
  await p2RangeTo.fill(toPersianDigits(jalaliA))
  assert.equal(
    await admin.getByRole('button', { name: 'اعمال فیلتر' }).isDisabled(),
    false
  )
  const rangeResponsePromise = waitForTargetsResponse(
    admin,
    (params) =>
      params.get('created_from') !== null &&
      params.get('created_to') !== null &&
      params.get('q') === null &&
      params.get('status') === null &&
      params.get('page') === '1'
  )
  await admin.getByRole('button', { name: 'اعمال فیلتر' }).click()
  const rangeResponse = await rangeResponsePromise
  const rangeJson = await rangeResponse.json()
  assert.deepEqual(
    rangeJson.targets.map((target) => target.account_id),
    [IDS.accountA]
  )
  assert.equal(rangeJson.stats.total, 1)
  await admin
    .getByTestId('active-filter-chips')
    .getByText(/بازهٔ تاریخ ایجاد/)
    .waitFor()
  assert.deepEqual(await userRowLabels(admin), ['حساب کاربری 1111'])
  const rangeDeletePromise = waitForTargetsResponse(
    admin,
    (params) =>
      params.get('created_from') === null &&
      params.get('created_to') === null &&
      params.get('page') === '1'
  )
  await admin
    .getByRole('button', { name: 'حذف فیلتر بازهٔ تاریخ ایجاد' })
    .click()
  const rangeDeleteResponse = await rangeDeletePromise
  assert.equal((await rangeDeleteResponse.json()).stats.total, 2)
  assert.equal(await admin.locator('[data-filter-chip=created_range]').count(), 0)
  await usersTable
    .locator('tbody tr')
    .filter({ hasText: 'حساب کاربری 2222' })
    .waitFor()

  // Live search normalizes Persian digits/whitespace, searches Jalali dates and supports empty zero stats.
  const dateSearchPromise = waitForTargetsResponse(
    admin,
    (params) =>
      params.get('q') === toPersianDigits(jalaliA) && params.get('page') === '1'
  )
  await p2Q.fill('  ' + toPersianDigits(jalaliA) + ' ')
  const dateSearchResponse = await dateSearchPromise
  const dateSearchJson = await dateSearchResponse.json()
  assert.deepEqual(
    dateSearchJson.targets.map((target) => target.account_id),
    [IDS.accountA]
  )
  assert.equal(dateSearchJson.stats.total, 1)
  assert.deepEqual(await userRowLabels(admin), ['حساب کاربری 1111'])
  assert.equal(await admin.locator('[data-filter-chip=q]').count(), 1)
  const resetDateSearchPromise = waitForTargetsResponse(
    admin,
    (params) => params.get('q') === null && params.get('page') === '1'
  )
  await p2Filter.getByRole('button', { name: 'بازنشانی' }).click()
  assert.equal((await (await resetDateSearchPromise).json()).stats.total, 2)
  assert.equal(await p2Q.inputValue(), '')
  assert.equal(await p2RangeFrom.inputValue(), '')
  assert.equal(await p2RangeTo.inputValue(), '')

  // Persian/Arabic digits and separators normalize in server search.
  const persianSearchPromise = waitForTargetsResponse(
    admin,
    (params) => params.get('q') === '۱۱۱۱' && params.get('page') === '1'
  )
  await p2Q.fill('۱۱۱۱')
  const persianSearchJson = await (await persianSearchPromise).json()
  assert.deepEqual(
    persianSearchJson.targets.map((target) => target.account_id),
    [IDS.accountA]
  )
  assert.equal(persianSearchJson.stats.total, 1)
  const arabicSearchPromise = waitForTargetsResponse(
    admin,
    (params) => params.get('q') === '١١١١' && params.get('page') === '1'
  )
  await p2Q.fill('١١١١')
  assert.deepEqual(
    (await (await arabicSearchPromise).json()).targets.map(
      (target) => target.account_id
    ),
    [IDS.accountA]
  )
  const separatorSearchPromise = waitForTargetsResponse(
    admin,
    (params) => params.get('q') === '11111111-1111' && params.get('page') === '1'
  )
  await p2Q.fill('11111111-1111')
  const separatorSearchJson = await separatorSearchPromise.then((response) =>
    response.json()
  )
  assert.deepEqual(
    separatorSearchJson.targets.map((target) => target.account_id),
    [IDS.accountA]
  )
  assert.equal(separatorSearchJson.stats.total, 1)
  const resetDigitSearchPromise = waitForTargetsResponse(
    admin,
    (params) => params.get('q') === null && params.get('page') === '1'
  )
  await p2Filter.getByRole('button', { name: 'بازنشانی' }).click()
  assert.equal((await (await resetDigitSearchPromise).json()).stats.total, 2)
  assert.equal(await p2Q.inputValue(), '')

  const emptySearchPromise = waitForTargetsResponse(
    admin,
    (params) => params.get('q') === 'ناموجود' && params.get('page') === '1'
  )
  await p2Q.fill('ناموجود')
  const emptySearchResponse = await emptySearchPromise
  const emptySearchJson = await emptySearchResponse.json()
  assert.equal(emptySearchJson.targets.length, 0)
  assert.deepEqual(emptySearchJson.stats, {
    total: 0,
    new: 0,
    established: 0,
    unknown: 0,
    new_percent: null,
  })
  assert.deepEqual(await readStatValues(), {
    total: '0',
    new: '0',
    established: '0',
    unknown: '0',
    new_percent: '—',
  })
  await admin
    .getByTestId('users-data-table')
    .getByText('کاربری برای نمایش وجود ندارد', { exact: true })
    .waitFor()
  assert.match(
    await admin.getByTestId('users-data-table').innerText(),
    /فیلترهای فعلی/
  )
  const resetEmptyPromise = waitForTargetsResponse(
    admin,
    (params) => params.get('q') === null && params.get('page') === '1'
  )
  await p2Filter.getByRole('button', { name: 'بازنشانی' }).click()
  assert.equal((await (await resetEmptyPromise).json()).stats.total, 2)
  await usersTable
    .locator('tbody tr')
    .filter({ hasText: 'حساب کاربری 2222' })
    .waitFor()

  // Status counters/facets, stat-card click, AND search, and single-filter chip deletion.
  const counterButtons = admin
    .getByTestId('status-counter-filter')
    .getByRole('button')
  assert.deepEqual(
    await counterButtons.evaluateAll((nodes) =>
      nodes.map((node) => node.getAttribute('aria-label'))
    ),
    ['همه (2)', 'جدید (1)', 'قدیمی‌تر (1)', 'نامشخص (0)']
  )
  const counterNewPromise = waitForTargetsResponse(
    admin,
    (params) =>
      params.get('status') === 'new' &&
      params.get('page') === '1' &&
      params.get('q') === null
  )
  await admin
    .getByTestId('status-counter-filter')
    .getByRole('button', { name: 'جدید (1)' })
    .click()
  const counterNewJson = await (await counterNewPromise).json()
  assert.deepEqual(
    counterNewJson.targets.map((target) => target.account_id),
    [IDS.accountA]
  )
  assert.deepEqual(counterNewJson.stats, {
    total: 2,
    new: 1,
    established: 1,
    unknown: 0,
    new_percent: 50,
  })
  assert.deepEqual(counterNewJson.filters.statuses, {
    all: 2,
    new: 1,
    established: 1,
    unknown: 0,
  })
  assert.deepEqual(
    await admin
      .getByTestId('status-counter-filter')
      .getByRole('button')
      .evaluateAll((nodes) =>
        nodes.map((node) => node.getAttribute('aria-label'))
      ),
    ['همه (2)', 'جدید (1)', 'قدیمی‌تر (1)', 'نامشخص (0)']
  )
  assert.equal(
    await p2Stats.locator('[data-stat-id=new]').getAttribute('data-stat-active'),
    'true'
  )
  assert.equal(await admin.locator('[data-filter-chip=status]').count(), 1)
  assert.match(
    await admin.locator('[data-filter-chip=status]').innerText(),
    /وضعیت حساب/
  )
  const combinedQPromise = waitForTargetsResponse(
    admin,
    (params) =>
      params.get('status') === 'new' &&
      params.get('q') === '1111' &&
      params.get('page') === '1'
  )
  await p2Q.fill('1111')
  await combinedQPromise
  await admin.locator('[data-filter-chip=q]').waitFor()
  assert.equal(await admin.locator('[data-filter-chip]').count(), 2)
  const removeStatusPromise = waitForTargetsResponse(
    admin,
    (params) =>
      params.get('q') === '1111' &&
      params.get('status') === null &&
      params.get('page') === '1'
  )
  await admin
    .getByRole('button', { name: 'حذف فیلتر وضعیت حساب' })
    .click()
  const removeStatusJson = await (await removeStatusPromise).json()
  assert.deepEqual(
    removeStatusJson.targets.map((target) => target.account_id),
    [IDS.accountA]
  )
  assert.equal(await admin.locator('[data-filter-chip=status]').count(), 0)
  assert.equal(await admin.locator('[data-filter-chip=q]').count(), 1)
  assert.equal(await p2Q.inputValue(), '1111')
  const removeQPromise = waitForTargetsResponse(
    admin,
    (params) =>
      params.get('q') === null &&
      params.get('status') === null &&
      params.get('page') === '1'
  )
  await admin.getByRole('button', { name: 'حذف فیلتر جستجو' }).click()
  assert.equal((await (await removeQPromise).json()).stats.total, 2)
  assert.equal(await admin.locator('[data-filter-chip]').count(), 0)
  await admin.getByText('فیلتر فعالی وجود ندارد.', { exact: true }).waitFor()
  const establishedTogglePromise = waitForTargetsResponse(
    admin,
    (params) => params.get('status') === 'established'
  )
  await admin
    .getByTestId('status-counter-filter')
    .getByRole('button', { name: 'قدیمی‌تر (1)' })
    .click()
  assert.equal(
    await (await establishedTogglePromise).json().then((json) => json.targets[0].account_id),
    IDS.accountB
  )
  const establishedToggleOffPromise = waitForTargetsResponse(
    admin,
    (params) => params.get('status') === null
  )
  await admin
    .getByTestId('status-counter-filter')
    .getByRole('button', { name: 'قدیمی‌تر (1)' })
    .click()
  assert.equal((await (await establishedToggleOffPromise).json()).stats.total, 2)

  // Debounced live search ignores delayed stale responses.
  const staleRoutePattern = '**/api/v1/admin/support-targets*'
  let oldSearchStarted = false
  let oldSearchFinished = false
  await admin.route(staleRoutePattern, async (route) => {
    const url = new URL(route.request().url())
    if (url.searchParams.get('q') === '2222') {
      oldSearchStarted = true
      await sleep(800)
      try {
        await route.continue()
      } catch {
        // The client aborted the stale request.
      } finally {
        oldSearchFinished = true
      }
      return
    }
    try {
      await route.continue()
    } catch {
      // Ignore aborted requests.
    }
  })
  await p2Q.fill('2222')
  for (let i = 0; i < 20 && !oldSearchStarted; i += 1) await sleep(50)
  assert.equal(oldSearchStarted, true, 'delayed search request started after debounce')
  const freshSearchPromise = waitForTargetsResponse(
    admin,
    (params) => params.get('q') === '1111' && params.get('page') === '1'
  )
  await p2Q.fill('1111')
  const freshSearchJson = await (await freshSearchPromise).json()
  assert.deepEqual(
    freshSearchJson.targets.map((target) => target.account_id),
    [IDS.accountA]
  )
  for (let i = 0; i < 30 && !oldSearchFinished; i += 1) await sleep(50)
  assert.equal(oldSearchFinished, true, 'delayed stale response settled')
  await sleep(150)
  assert.deepEqual(await userRowLabels(admin), ['حساب کاربری 1111'])
  assert.equal(await admin.locator('[data-filter-chip=q]').count(), 1)
  assert.match(await admin.locator('[data-filter-chip=q]').innerText(), /1111/)
  assert.equal((await readStatValues()).total, '1')
  await admin.unroute(staleRoutePattern)
  const resetAfterStalePromise = waitForTargetsResponse(
    admin,
    (params) => params.get('q') === null && params.get('page') === '1'
  )
  await p2Filter.getByRole('button', { name: 'بازنشانی' }).click()
  assert.equal((await (await resetAfterStalePromise).json()).stats.total, 2)

  // Server-side sorting resets to page 1 and orders rows; label asc/desc toggles.
  const labelAscPromise = waitForTargetsResponse(
    admin,
    (params) =>
      params.get('sort') === 'label' &&
      params.get('dir') === 'asc' &&
      params.get('page') === '1'
  )
  await usersTable
    .locator('th[data-column=label]')
    .getByRole('button', {
      name: 'مرتب‌سازی بر اساس کاربر (صعودی)',
      exact: true,
    })
    .click()
  assert.equal((await labelAscPromise).status(), 200)
  assert.equal(
    await usersTable.locator('th[data-column=label]').getAttribute('aria-sort'),
    'ascending'
  )
  assert.deepEqual(await userRowLabels(admin), [
    'حساب کاربری 1111',
    'حساب کاربری 2222',
  ])
  const labelDescPromise = waitForTargetsResponse(
    admin,
    (params) =>
      params.get('sort') === 'label' &&
      params.get('dir') === 'desc' &&
      params.get('page') === '1'
  )
  await usersTable
    .locator('th[data-column=label]')
    .getByRole('button', {
      name: 'مرتب‌سازی بر اساس کاربر (نزولی)',
      exact: true,
    })
    .click()
  await labelDescPromise
  assert.equal(
    await usersTable.locator('th[data-column=label]').getAttribute('aria-sort'),
    'descending'
  )
  assert.deepEqual(await userRowLabels(admin), [
    'حساب کاربری 2222',
    'حساب کاربری 1111',
  ])
  const createdAtSortPromise = waitForTargetsResponse(
    admin,
    (params) =>
      params.get('sort') === 'created_at' &&
      params.get('dir') === 'asc' &&
      params.get('page') === '1'
  )
  await usersTable
    .locator('th[data-column=created_at]')
    .getByRole('button', {
      name: 'مرتب‌سازی بر اساس تاریخ ایجاد (صعودی)',
      exact: true,
    })
    .click()
  await createdAtSortPromise
  assert.deepEqual(await userRowLabels(admin), [
    'حساب کاربری 2222',
    'حساب کاربری 1111',
  ])
  const createdAtDescPromise = waitForTargetsResponse(
    admin,
    (params) =>
      params.get('sort') === 'created_at' &&
      params.get('dir') === 'desc' &&
      params.get('page') === '1'
  )
  await usersTable
    .locator('th[data-column=created_at]')
    .getByRole('button', {
      name: 'مرتب‌سازی بر اساس تاریخ ایجاد (نزولی)',
      exact: true,
    })
    .click()
  await createdAtDescPromise
  assert.equal(
    await usersTable
      .locator('th[data-column=created_at]')
      .getAttribute('aria-sort'),
    'descending'
  )
  assert.deepEqual(await userRowLabels(admin), [
    'حساب کاربری 1111',
    'حساب کاربری 2222',
  ])

  // Allowed filters persist only for the exact scope and reload cleanly; reset removes storage.
  const expectedScopeKey =
    `zeenet-filters-v1:admin:${IDS.admin}:` +
    `${p2Session.account_id ?? '-'}:${p2Session.support_id ?? '-'}:` +
    `admin-users:${p2Session.navigation_generation}`
  const persistPromise = waitForTargetsResponse(
    admin,
    (params) => params.get('status') === 'new' && params.get('page') === '1'
  )
  await p2Stats.locator('[data-stat-id=new]').click()
  const persistJson = await (await persistPromise).json()
  assert.deepEqual(persistJson.stats, {
    total: 2,
    new: 1,
    established: 1,
    unknown: 0,
    new_percent: 50,
  })
  assert.deepEqual(persistJson.filters.statuses, {
    all: 2,
    new: 1,
    established: 1,
    unknown: 0,
  })
  await admin.waitForFunction(
    (key) => localStorage.getItem(key) !== null,
    expectedScopeKey
  )
  const persistedFilters = await admin.evaluate((key) => {
    const stored = JSON.parse(localStorage.getItem(key))
    return stored.filters
  }, expectedScopeKey)
  assert.deepEqual(persistedFilters, {
    status: 'new',
    sort: 'created_at',
    dir: 'desc',
    per_page: '10',
  })
  assert.equal(persistedFilters.q, undefined)
  assert.equal(Object.keys(persistedFilters).some((key) => /action|masked|label/i.test(key)), false)
  const persistedKeys = await admin.evaluate(() =>
    Object.keys(localStorage).filter((key) => key.startsWith('zeenet-filters-v1:'))
  )
  assert.deepEqual(persistedKeys, [expectedScopeKey])
  const reloadPersistPromise = waitForTargetsResponse(
    admin,
    (params) =>
      params.get('status') === 'new' &&
      params.get('sort') === 'created_at' &&
      params.get('dir') === 'desc' &&
      params.get('page') === '1'
  )
  await admin.reload()
  const reloadPersistJson = await (await reloadPersistPromise).json()
  assert.deepEqual(
    reloadPersistJson.targets.map((target) => target.account_id),
    [IDS.accountA]
  )
  assert.equal(await p2Status.inputValue(), 'new')
  assert.equal(await admin.locator('[data-filter-chip=status]').count(), 1)
  assert.equal(
    await p2Stats.locator('[data-stat-id=new]').getAttribute('data-stat-active'),
    'true'
  )
  const resetPersistPromise = waitForTargetsResponse(
    admin,
    (params) =>
      params.get('status') === null &&
      params.get('q') === null &&
      params.get('page') === '1'
  )
  await p2Filter.getByRole('button', { name: 'بازنشانی' }).click()
  assert.equal((await (await resetPersistPromise).json()).stats.total, 2)
  await admin.waitForFunction(
    (key) => {
      const raw = localStorage.getItem(key)
      if (!raw) return true
      const filters = JSON.parse(raw).filters ?? {}
      return (
        !('q' in filters) &&
        !('status' in filters) &&
        !('created_from' in filters) &&
        !('created_to' in filters)
      )
    },
    expectedScopeKey
  )
  const resetPersistedFilters = await admin.evaluate((key) => {
    const raw = localStorage.getItem(key)
    return raw ? JSON.parse(raw).filters : null
  }, expectedScopeKey)
  if (resetPersistedFilters !== null) {
    assert.deepEqual(resetPersistedFilters, {
      sort: 'created_at',
      dir: 'desc',
      per_page: '10',
    })
  }
  assert.equal(await p2Status.inputValue(), '')

  // Server pagination with temporary extra accounts; stat-card click resets page to 1.
  runFixture({
    action: 'mutate',
    ids: IDS,
    op: 'seed_extra',
    accounts: IDS.extra,
  })
  const refreshPaginationPromise = waitForTargetsResponse(
    admin,
    (params) =>
      params.get('page') === '1' &&
      params.get('per_page') === '10' &&
      params.get('status') === null
  )
  await admin.getByRole('button', { name: 'به‌روزرسانی' }).click()
  const paginationFirstJson = await (await refreshPaginationPromise).json()
  assert.equal(paginationFirstJson.pagination.total, 12)
  assert.equal(paginationFirstJson.pagination.total_pages, 2)
  assert.equal(paginationFirstJson.targets.length, 10)
  assert.deepEqual(paginationFirstJson.stats, {
    total: 12,
    new: 1,
    established: 11,
    unknown: 0,
    new_percent: 8,
  })
  assert.deepEqual(await readStatValues(), {
    total: '12',
    new: '1',
    established: '11',
    unknown: '0',
    new_percent: '8٪',
  })
  const pagination = admin.getByTestId('table-pagination')
  await pagination
    .getByRole('status')
    .getByText('صفحهٔ 1 از 2 — 12 ردیف')
    .waitFor()
  assert.equal(
    await pagination.getByRole('button', { name: 'صفحهٔ بعد' }).isDisabled(),
    false
  )
  assert.equal(await usersTable.locator('tbody tr').count(), 10)
  const page2Promise = waitForTargetsResponse(
    admin,
    (params) => params.get('page') === '2' && params.get('per_page') === '10'
  )
  await pagination.getByRole('button', { name: 'صفحهٔ بعد' }).click()
  const page2Json = await (await page2Promise).json()
  assert.equal(page2Json.pagination.page, 2)
  assert.equal(page2Json.targets.length, 2)
  await pagination
    .getByRole('status')
    .getByText('صفحهٔ 2 از 2 — 12 ردیف')
    .waitFor()
  assert.equal(
    await pagination.getByRole('button', { name: 'صفحهٔ بعد' }).isDisabled(),
    true
  )
  const statResetPagePromise = waitForTargetsResponse(
    admin,
    (params) =>
      params.get('page') === '1' &&
      params.get('status') === 'new' &&
      params.get('per_page') === '10'
  )
  await p2Stats.locator('[data-stat-id=new]').click()
  const statResetPageJson = await (await statResetPagePromise).json()
  assert.equal(statResetPageJson.pagination.page, 1)
  assert.deepEqual(
    statResetPageJson.targets.map((target) => target.account_id),
    [IDS.accountA]
  )
  assert.equal(
    await p2Stats.locator('[data-stat-id=new]').getAttribute('data-stat-active'),
    'true'
  )
  await pagination
    .getByRole('status')
    .getByText('صفحهٔ 1 از 1 — 1 ردیف')
    .waitFor()
  runFixture({
    action: 'mutate',
    ids: IDS,
    op: 'cleanup_extra',
    accounts: IDS.extra,
  })
  const afterExtraCleanupPromise = waitForTargetsResponse(
    admin,
    (params) =>
      params.get('status') === null &&
      params.get('page') === '1' &&
      params.get('q') === null
  )
  await p2Filter.getByRole('button', { name: 'بازنشانی' }).click()
  const afterExtraJson = await (await afterExtraCleanupPromise).json()
  assert.equal(afterExtraJson.pagination.total, 2)
  assert.equal(afterExtraJson.pagination.total_pages, 1)
  assert.deepEqual(await readStatValues(), {
    total: '2',
    new: '1',
    established: '1',
    unknown: '0',
    new_percent: '50٪',
  })
  const perPageSelect = admin
    .getByTestId('table-pagination')
    .getByLabel('تعداد ردیف در هر صفحه')
  assert.equal(await perPageSelect.inputValue(), '10')
  const perPage20Promise = waitForTargetsResponse(
    admin,
    (params) =>
      params.get('per_page') === '20' &&
      params.get('page') === '1' &&
      params.get('status') === null
  )
  await perPageSelect.selectOption('20')
  const perPage20Json = await (await perPage20Promise).json()
  assert.equal(perPage20Json.pagination.per_page, 20)
  assert.equal(perPage20Json.pagination.total, 2)
  assert.equal(perPage20Json.pagination.total_pages, 1)
  assert.equal(perPage20Json.targets.length, 2)
  await admin.waitForFunction(
    (key) => JSON.parse(localStorage.getItem(key)).filters.per_page === '20',
    expectedScopeKey
  )
  const perPage10Promise = waitForTargetsResponse(
    admin,
    (params) =>
      params.get('per_page') === '10' &&
      params.get('page') === '1' &&
      params.get('status') === null
  )
  await perPageSelect.selectOption('10')
  const perPage10Json = await (await perPage10Promise).json()
  assert.equal(perPage10Json.pagination.per_page, 10)
  assert.equal(await perPageSelect.inputValue(), '10')
  await admin.waitForFunction(
    (key) => JSON.parse(localStorage.getItem(key)).filters.per_page === '10',
    expectedScopeKey
  )
  const directPagination = await browserFetch(
    admin,
    'admin/support-targets?sort=label&dir=asc&page=2&per_page=1'
  )
  assert.equal(directPagination.status, 200)
  assert.equal(directPagination.body.pagination.page, 2)
  assert.equal(directPagination.body.pagination.per_page, 1)
  assert.equal(directPagination.body.pagination.total, 2)
  assert.equal(directPagination.body.pagination.total_pages, 2)
  assert.equal(directPagination.body.targets.length, 1)
  assert.equal(directPagination.body.targets[0].account_id, IDS.accountB)
  assert.equal(directPagination.body.stats.total, 2)

  // Logout from the bottom account menu invalidates both tabs and browser Back/Refresh stay logged out.
  await admin.goto(origin + '/users')
  await adminTab2.goto(origin + '/users')
  await adminTab2.getByRole('heading', { name: 'فهرست کاربران', exact: true }).waitFor()
  await admin.getByRole('button', { name: 'منوی حساب کاربری' }).click()
  await admin.getByRole('menuitem', { name: 'خروج از حساب' }).click()
  const signOutDialog = admin.getByRole('alertdialog')
  await signOutDialog.waitFor()
  await signOutDialog.getByText('نشست فعلی روی سرور پایان می‌یابد', { exact: false }).waitFor()
  const loggedOut = admin.waitForResponse(
    (r) => r.url() === origin + '/api/v1/logout' && r.request().method() === 'POST'
  )
  await signOutDialog.getByRole('button', { name: 'خروج از حساب' }).click()
  assert.equal((await loggedOut).status(), 204)
  await admin.getByRole('button', { name: 'دریافت کد ورود' }).waitFor()
  await adminTab2.getByRole('button', { name: 'دریافت کد ورود' }).waitFor()
  assert.equal((await currentSession(adminTab2)).status, 401)
  await admin.screenshot({ path: '.zeenet/local/ui/zn-r1-logout-after.png' })
  await admin.goBack()
  await admin.getByRole('button', { name: 'دریافت کد ورود' }).waitFor()
  assert.equal(await admin.getByRole('heading', { name: 'فهرست کاربران' }).count(), 0)
  assert.equal(await admin.getByText('••••-••••-••••-2222').count(), 0)
  assert.equal((await currentSession(admin)).status, 401)
  await admin.reload()
  await admin.getByRole('button', { name: 'دریافت کد ورود' }).waitFor()
  await adminTab2.close()

  // Non-owner admin: users list empty and settings direct URL/API forbidden.
  const otherContext = await browser.newContext({
    locale: 'fa-IR',
    serviceWorkers: 'block',
    viewport: { width: 1440, height: 900 },
  })
  await addSession(otherContext, seeded.otherAdmin)
  const other = await preparePage(otherContext)
  other.on('response', recordResponse)
  await other.goto(origin)
  await other.getByRole('heading', { name: 'داشبورد', exact: true }).waitFor()
  const otherSession = (await currentSession(other)).body
  assert.equal(otherSession.role, 'admin')
  assert.equal(otherSession.can_configure, false)
  assert.deepEqual(
    otherSession.navigation.map((group) => group.title),
    ['فضای کاری', 'حساب کاربری', 'مدیریت']
  )
  const otherManagement = otherSession.navigation.find(
    (group) => group.title === 'مدیریت'
  )
  assert.deepEqual(
    otherManagement.items.map((item) => item.title),
    ['کاربران']
  )
  const otherNavigationUrls = otherSession.navigation.flatMap((group) =>
    group.items.flatMap((item) =>
      item.items ? item.items.map((child) => child.url) : [item.url]
    )
  )
  assert.equal(otherNavigationUrls.includes('/settings/otp'), false)
  const otherSidebar = other.locator('[data-slot=sidebar]').first()
  await otherSidebar
    .getByRole('link', { name: 'پروفایل', exact: true })
    .waitFor()
  assert.equal(
    await otherSidebar
      .getByRole('link', { name: 'مرکز تنظیمات', exact: true })
      .count(),
    1
  )
  assert.equal(
    await other.getByRole('button', { name: 'تنظیمات', exact: true }).count(),
    0
  )
  assert.equal(
    await other.getByRole('link', { name: 'پیامک ورود', exact: true }).count(),
    0
  )
  const otherSettings = await browserFetch(other, 'settings/otp')
  assert.equal(otherSettings.status, 403)
  const otherList = await browserFetch(other, 'admin/support-targets')
  assert.equal(otherList.status, 200)
  assert.deepEqual(otherList.body, {
    targets: [],
    pagination: { page: 1, per_page: 10, total: 0, total_pages: 1 },
    stats: {
      total: 0,
      new: 0,
      established: 0,
      unknown: 0,
      new_percent: null,
    },
    filters: {
      statuses: { all: 0, new: 0, established: 0, unknown: 0 },
    },
  })
  assert.equal(
    (
      await browserFetch(other, 'accounts/' + IDS.accountA + '/support', {
        method: 'POST',
        headers: { 'X-CSRF-TOKEN': seeded.otherAdmin.csrf },
        body: JSON.stringify({ reason: 'unshared target' }),
      })
    ).status,
    404
  )
  await other.goto(origin + '/settings')
  await other
    .getByRole('heading', { name: 'مرکز تنظیمات', exact: true })
    .waitFor()
  assert.deepEqual(
    await other
      .locator('[data-section-status]')
      .evaluateAll((nodes) =>
        nodes.map((node) => node.getAttribute('data-section-status'))
      ),
    ['ready', 'under_construction', 'under_construction']
  )
  assert.equal(
    await other
      .getByRole('link', { name: /مشاهدهٔ صفحهٔ پیامک ورود/ })
      .count(),
    0
  )
  assert.equal(
    await other.getByRole('link', { name: 'پیامک ورود', exact: true }).count(),
    0
  )
  await other.screenshot({
    path: '.zeenet/local/ui/p2-settings-nonowner.png',
  })
  await other.goto(origin + '/settings/otp')
  await other.getByText('دسترسی مجاز نیست', { exact: true }).waitFor()
  await other.goto(origin + '/')
  await other.getByRole('button', { name: 'کاربران' }).click()
  await other.getByRole('link', { name: 'فهرست کاربران' }).click()
  await other.getByText('کاربری برای نمایش وجود ندارد', { exact: true }).waitFor()
  await other.screenshot({ path: '.zeenet/local/ui/zn-r1-unauthorized-admin.png' })
  await assertResponsive(other, [360, 768, 1440], 'unauthorized admin users')
  await otherContext.close()

  // Customer: denied admin routes, mobile sidebar logout, cancel/network failure, Back/Refresh.
  const customerContext = await browser.newContext({
    locale: 'fa-IR',
    serviceWorkers: 'block',
    viewport: { width: 360, height: 800 },
  })
  await addSession(customerContext, seeded.customer)
  const customer = await preparePage(customerContext)
  customer.on('response', recordResponse)
  await customer.goto(origin)
  await customer.getByRole('heading', { name: 'داشبورد حساب', exact: true }).waitFor()
  await customer.getByText(IDS.accountB, { exact: true }).waitFor()
  const customerSession = (await currentSession(customer)).body
  assert.equal(customerSession.role, 'customer')
  assert.deepEqual(
    customerSession.navigation.map((group) => group.title),
    ['فضای کاری', 'حساب کاربری']
  )
  assert.deepEqual(
    customerSession.navigation.flatMap((group) =>
      group.items.map((item) => [item.title, item.status])
    ),
    [
      ['داشبورد', 'ready'],
      ['احراز هویت', 'ready'],
      ['دفترچه مخاطبین', 'ready'],
      ['گیرندگان', 'ready'],
      ['پروفایل', 'ready'],
      ['مرکز تنظیمات', 'ready'],
      ['امنیت حساب', 'under_construction'],
      ['اعلان‌ها', 'under_construction'],
    ]
  )
  await openSidebarOnMobile(customer)
  const customerSidebar = customer.locator('[data-slot=sidebar]').first()
  await customerSidebar
    .getByRole('link', { name: 'پروفایل', exact: true })
    .waitFor()
  assert.equal(
    await customerSidebar
      .getByRole('link', { name: 'مرکز تنظیمات', exact: true })
      .count(),
    1
  )
  assert.match(
    await customerSidebar.getByRole('link', { name: /امنیت حساب/ }).innerText(),
    /در حال ساخت/
  )
  assert.equal(
    await customerSidebar
      .getByRole('button', { name: 'کاربران', exact: true })
      .count(),
    0
  )
  assert.equal(await customer.locator('[name=account]').count(), 0)
  assert.equal(
    await customer.getByRole('button', { name: 'تنظیمات', exact: true }).count(),
    0
  )
  assert.equal(
    await customer.getByRole('link', { name: 'پیامک ورود', exact: true }).count(),
    0
  )
  assert.equal((await browserFetch(customer, 'admin/support-targets')).status, 403)
  assert.equal((await browserFetch(customer, 'settings/otp')).status, 403)
  assert.equal((await browserFetch(customer, 'admin/queue')).status, 403)
  assert.equal(
    (await browserFetch(customer, 'accounts/' + IDS.accountA)).status,
    404
  )
  const customerOwn = await browserFetch(customer, 'accounts/' + IDS.accountB)
  assert.equal(customerOwn.status, 200)
  assert.equal(customerOwn.body.id, IDS.accountB)
  assertPrivateCache(customerOwn.cache)
  await customer.goto(origin + '/users')
  await customer.getByText('دسترسی مجاز نیست', { exact: true }).waitFor()
  await customer.goto(origin + '/settings/otp')
  await customer.getByText('دسترسی مجاز نیست', { exact: true }).waitFor()
  await customer.goto(origin + '/settings')
  await customer
    .getByRole('heading', { name: 'مرکز تنظیمات', exact: true })
    .waitFor()
  assert.deepEqual(
    await customer
      .locator('[data-section-status]')
      .evaluateAll((nodes) =>
        nodes.map((node) => node.getAttribute('data-section-status'))
      ),
    ['ready', 'under_construction', 'under_construction']
  )
  assert.equal(
    await customer.getByRole('link', { name: /پیامک ورود/ }).count(),
    0
  )
  await customer.evaluate(() => document.fonts.ready)
  await customer.waitForTimeout(350)
  await assertNoOverflow(customer, 'customer settings hub at 360')
  await customer.screenshot({
    path: '.zeenet/local/ui/p2-settings-customer-360.png',
  })
  assert.equal(
    await customer.evaluate(
      () =>
        Object.keys(localStorage).filter((key) =>
          key.startsWith('zeenet-filters-v1:')
        ).length
    ),
    0
  )
  await customer.goto(origin + '/settings/account')
  await customer
    .getByRole('heading', { name: 'امنیت حساب', exact: true, level: 3 })
    .waitFor()
  assert.equal(
    await customer.locator('main [data-construction=true]').count(),
    1
  )
  await customer.goto(origin + '/settings/profile')
  await customer
    .getByRole('heading', { name: 'پروفایل', exact: true, level: 3 })
    .waitFor()
  const customerProfileText = await customer.locator('main').innerText()
  assert.match(customerProfileText, /مشتری/)
  assert.match(customerProfileText, /••••-••••-••••-2222/)
  await customer.goto(origin + '/')
  await customer.getByRole('heading', { name: 'داشبورد حساب', exact: true }).waitFor()
  await customer.screenshot({ path: '.zeenet/local/ui/zn-r1-customer-360.png' })
  await assertResponsive(customer, [360, 768, 1440], 'customer dashboard')
  await customer.setViewportSize({ width: 360, height: 800 })

  await openSidebarOnMobile(customer)
  await customer.getByRole('button', { name: 'منوی حساب کاربری' }).click()
  await customer.getByRole('menuitem', { name: 'خروج از حساب' }).click()
  const customerSignOut = customer.getByRole('alertdialog')
  await customerSignOut.waitFor()
  await customerSignOut.getByRole('button', { name: 'انصراف' }).click()
  await customerSignOut.waitFor({ state: 'detached' })
  await customer.waitForFunction(
    () =>
      document.activeElement?.matches(
        'header [data-slot="sidebar-trigger"], [aria-label="منوی حساب کاربری"]'
      ) === true,
    null,
    { timeout: 1500 }
  )
  assert.equal((await currentSession(customer)).status, 200)

  await openSidebarOnMobile(customer)
  await customer.getByRole('button', { name: 'منوی حساب کاربری' }).click()
  await customer.getByRole('menuitem', { name: 'خروج از حساب' }).click()
  const customerSignOut2 = customer.getByRole('alertdialog')
  await customerSignOut2.waitFor()
  await customer.route('**/api/v1/logout', (route) => route.abort('failed'))
  await customerSignOut2.getByRole('button', { name: 'خروج از حساب' }).click()
  await customerSignOut2
    .getByText('خروج از حساب انجام نشد.', { exact: false })
    .waitFor()
  assert.equal((await currentSession(customer)).status, 200)
  await customer.unroute('**/api/v1/logout')
  await customerSignOut2.getByRole('button', { name: 'انصراف' }).click()
  await customerSignOut2.waitFor({ state: 'detached' })
  await customer.waitForFunction(
    () =>
      document.activeElement?.matches(
        'header [data-slot="sidebar-trigger"], [aria-label="منوی حساب کاربری"]'
      ) === true,
    null,
    { timeout: 1500 }
  )

  await openSidebarOnMobile(customer)
  await customer.getByRole('button', { name: 'منوی حساب کاربری' }).click()
  await customer.getByRole('menuitem', { name: 'خروج از حساب' }).click()
  const customerSignOut3 = customer.getByRole('alertdialog')
  await customerSignOut3.waitFor()
  const customerLoggedOut = customer.waitForResponse(
    (r) => r.url() === origin + '/api/v1/logout' && r.request().method() === 'POST'
  )
  await customerSignOut3.getByRole('button', { name: 'خروج از حساب' }).click()
  assert.equal((await customerLoggedOut).status(), 204)
  await customer.getByRole('button', { name: 'دریافت کد ورود' }).waitFor()
  assert.equal((await currentSession(customer)).status, 401)
  await customer.goBack()
  await customer.getByRole('button', { name: 'دریافت کد ورود' }).waitFor()
  assert.equal(await customer.getByText(IDS.accountB, { exact: true }).count(), 0)
  await customer.reload()
  await customer.getByRole('button', { name: 'دریافت کد ورود' }).waitFor()
  await customerContext.close()

  for (const item of cacheHeaders) {
    assertPrivateCache(item.cache)
  }
  console.log(
    'PASS guest responsive/password form/network error; owner admin users list loading/error/retry/empty/details; server navigation/settings hub/profile/under-construction/support restriction; P2-05..P2-10 five stat cards/status counters/date-range/Persian-Arabic-Latin-digit+separator search/debounce stale-response/sorting/pagination-per-page/scoped persistence/filter chips/reset/320px single-line rows and independent scroll/eye-last actions; support confirm validation/cancel/network/mismatch/late-response/double-submit/tamper/expiry/revoke/end/support-mode API boundaries; second-session target isolation; same-context two-tab broadcast and stale-tab 404; logout tabs/Back/Refresh; token privacy and password re-confirm; unauthorized admin; customer navigation/settings no-store and mobile sidebar logout/cancel/network/Back; private no-store on all API responses'
  )
} finally {
  try {
    if (seeded) {
      runFixture({
        action: 'cleanup',
        ids: IDS,
        sessions: [
          seeded.admin.sid,
          seeded.adminSecond.sid,
          seeded.otherAdmin.sid,
          seeded.customer.sid,
        ],
      })
    }
  } finally {
    await browser.close()
  }
}
