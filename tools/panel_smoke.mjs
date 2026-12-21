// Serve local build files in the browser. All API traffic goes to the isolated real test stack.
// Synthetic fixtures are written only to the isolated test database/Redis and removed in finally.
import { chromium } from '../.zeenet/local/ui-test/node_modules/playwright-core/index.mjs'
import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'
import path from 'node:path'

const origin = 'http://127.0.0.1:18080'
const IDS = {
  accountA: '11111111-1111-4111-8111-111111111111',
  accountB: '22222222-2222-4222-8222-222222222222',
  admin: '33333333-3333-4333-8333-333333333333',
  customer: '44444444-4444-4444-8444-444444444444',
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

function cleanupFixture(array $ids, array $sessions): void
{
    foreach ($sessions as $sid) {
        if (is_string($sid) && preg_match('/\A[a-zA-Z0-9]{40}\z/', $sid)) {
            Cache::forget($sid);
        }
    }
    DB::table('panel_audit')->where(function ($q) use ($ids): void {
        $q->whereIn('actor_id', [$ids['admin'], $ids['customer']])
            ->orWhereIn('target_id', [$ids['accountA'], $ids['accountB']]);
    })->delete();
    DB::table('support_sessions')->where(function ($q) use ($ids): void {
        $q->whereIn('actor_id', [$ids['admin'], $ids['customer']])
            ->orWhereIn('account_id', [$ids['accountA'], $ids['accountB']]);
    })->delete();
    DB::table('panel_grants')->where(function ($q) use ($ids): void {
        $q->whereIn('principal_id', [$ids['admin'], $ids['customer']])
            ->orWhereIn('account_id', [$ids['accountA'], $ids['accountB']]);
    })->delete();
    DB::table('login_challenges')->whereIn('principal_id', [$ids['admin'], $ids['customer']])->delete();
    DB::table('otp_dispatches')->whereIn('actor_id', [$ids['admin'], $ids['customer']])->delete();
    DB::table('otp_settings')->where('owner_id', $ids['admin'])->delete();
    DB::table('panel_principals')->whereIn('id', [$ids['admin'], $ids['customer']])->delete();
    DB::table('accounts')->whereIn('id', [$ids['accountA'], $ids['accountB']])->delete();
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

if ($payload['action'] === 'seed') {
    if (DB::table('otp_settings')->where('id', 1)->where('owner_id', '!=', $ids['admin'])->exists()) {
        throw new RuntimeException('An unrelated local owner row exists; refusing to replace it.');
    }
    DB::transaction(function () use ($ids, $payload): void {
        cleanupFixture($ids, []);
        $now = now();
        DB::table('accounts')->insert([
            ['id' => $ids['accountA'], 'created_at' => $now, 'updated_at' => $now],
            ['id' => $ids['accountB'], 'created_at' => $now, 'updated_at' => $now],
        ]);
        DB::table('panel_principals')->insert([
            [
                'id' => $ids['admin'], 'account_id' => null, 'role' => 'admin',
                'password_hash' => Illuminate\Support\Facades\Hash::make(bin2hex(random_bytes(24))),
                'session_version' => 1,
            ],
            [
                'id' => $ids['customer'], 'account_id' => $ids['accountB'], 'role' => 'customer',
                'password_hash' => null, 'session_version' => 1,
            ],
        ]);
        foreach ([$ids['accountA'], $ids['accountB']] as $account) {
            foreach (['support.open', 'account.read'] as $ability) {
                DB::table('panel_grants')->insert([
                    'principal_id' => $ids['admin'], 'account_id' => $account,
                    'ability' => $ability, 'granted_at' => $now,
                ]);
            }
        }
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
    $adminCsrf = Str::random(40);
    $customerCsrf = Str::random(40);
    $admin = sessionCookie($ids['admin'], 'admin', null, 1, $adminCsrf);
    $customer = sessionCookie($ids['customer'], 'customer', $ids['accountB'], 1, $customerCsrf);
    echo json_encode([
        'status' => 'seeded', 'admin' => $admin, 'customer' => $customer,
        'ids' => $ids,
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
    const file = url.pathname === '/' ? 'index.html' : url.pathname.slice(1)
    if (!/^(index\.html|assets\/[\w.-]+|images\/[\w.-]+)$/.test(file))
      return route.abort()
    return route.fulfill({ path: path.resolve('web/dist', file) })
  })
  return page
}

async function browserFetch(page, path, options = {}) {
  return page.evaluate(
    async ({ path, options }) => {
      const response = await fetch('/api/v1/' + path, {
        cache: 'no-store',
        credentials: 'same-origin',
        ...options,
        headers: {
          Accept: 'application/json',
          ...(options.body ? { 'Content-Type': 'application/json' } : {}),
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
    { path, options }
  )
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

function assertPrivateCache(cache) {
  assert.match(cache, /no-store/i)
  assert.match(cache, /private/i)
}

const browser = await chromium.launch({ channel: 'msedge', headless: true })
let seeded = null
try {
  // Guest flow on the compiled build against the isolated test API.
  const guestContext = await browser.newContext({
    locale: 'fa-IR',
    serviceWorkers: 'block',
  })
  const page = await preparePage(guestContext)
  await page.goto(origin)
  const login = page.getByRole('button', { name: 'دریافت کد ورود' })
  await login.waitFor()
  for (const width of [320, 360, 375, 390, 400, 768, 1024, 1280, 1440]) {
    await page.setViewportSize({ width, height: width === 1440 ? 900 : 844 })
    await page.evaluate(() => document.fonts.ready)
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
    await page.screenshot({
      path: '.zeenet/local/ui/login-' + width + '.png',
    })
  }
  const reveal = page.getByRole('button', { name: 'نمایش رمز عبور' })
  await reveal.click()
  assert.equal(await reveal.getAttribute('aria-pressed'), 'true')
  await reveal.click()
  await page.locator('[name=mobile]').fill('invalid')
  await page.locator('[name=password]').fill(crypto.randomUUID())
  const response = page.waitForResponse((r) => r.url() === origin + '/api/v1/login')
  await login.click()
  assert.equal((await response).status(), 422)
  await page.getByRole('alert').waitFor()
  assert.equal(await page.locator('[name=challenge]').count(), 0)
  assert.equal(await page.locator('[name=code]').count(), 0)
  await page.route('**/api/v1/login', (route) => route.abort())
  await login.click()
  await page
    .getByText('ارتباط با سرویس برقرار نشد.', { exact: false })
    .waitFor()
  assert.equal((await page.request.get(origin + '/api/v1/session')).status(), 401)
  await guestContext.close()

  // Seed synthetic accounts, grants, OTP settings and real server sessions.
  const fixtureToken = 'synthetic-' + crypto.randomUUID()
  seeded = runFixture({
    action: 'seed',
    ids: IDS,
    fixture_token: fixtureToken,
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

  // Administrator: authenticated UI, settings privacy, support context switch and exit.
  const adminContext = await browser.newContext({
    locale: 'fa-IR',
    serviceWorkers: 'block',
    viewport: { width: 1280, height: 900 },
  })
  await addSession(adminContext, seeded.admin)
  const admin = await preparePage(adminContext)
  admin.on('response', recordResponse)
  assert.equal((await admin.request.get(origin + '/api/v1/session')).status(), 200)
  await admin.goto(origin)
  await admin
    .getByRole('heading', { name: 'داشبورد', exact: true })
    .waitFor()
  assert.equal(await admin.locator('[name=account]').count(), 1)
  await admin.getByRole('button', { name: 'تنظیمات پیامک ورود' }).waitFor()

  const settingsResponse = admin.waitForResponse(
    (r) => r.url() === origin + '/api/v1/settings/otp' && r.request().method() === 'GET'
  )
  await admin.getByRole('button', { name: 'تنظیمات پیامک ورود' }).click()
  const settings = await settingsResponse
  assert.equal(settings.status(), 200)
  const settingsJson = await settings.json()
  assert.equal(Object.prototype.hasOwnProperty.call(settingsJson, 'token'), false)
  assert.equal(JSON.stringify(settingsJson).includes(fixtureToken), false)
  await admin.locator('[name=from]').waitFor()
  assert.equal(await admin.locator('[name=from]').inputValue(), '1234')
  assert.equal((await admin.locator('body').innerText()).includes(fixtureToken), false)
  await admin.getByRole('button', { name: 'بستن تنظیمات' }).click()

  const openSupport = async (account, reason, label) => {
    await admin.locator('[name=account]').fill(account)
    await admin.locator('[name=reason]').fill(reason)
    const submitted = admin.waitForResponse(
      (r) =>
        r.url() === origin + '/api/v1/accounts/' + account + '/support' &&
        r.request().method() === 'POST'
    )
    await admin.getByRole('button', { name: 'ورود به پنل کاربر' }).click()
    const response = await submitted
    assert.equal(response.status(), 200)
    await admin.locator('header strong bdi').waitFor()
    await admin.getByText(account, { exact: true }).first().waitFor()
    await admin.getByRole('button', { name: 'پایان پشتیبانی' }).waitFor()
    assert.equal(
      await admin.getByRole('button', { name: 'تنظیمات پیامک ورود' }).count(),
      0
    )
    const session = (await browserFetch(admin, 'session')).body
    assert.equal(session.account_id, account)
    assert.ok(session.support_id)
    for (const width of [390, 768, 1280]) {
      await admin.setViewportSize({ width, height: 900 })
      await admin.evaluate(() => document.fonts.ready)
      assert(
        await admin.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth
        ),
        'support banner overflow at ' + width
      )
    }
    await admin.screenshot({
      path: '.zeenet/local/ui/auth-support-' + label + '.png',
    })
    return session
  }

  const closeSupport = async () => {
    const closed = admin.waitForResponse(
      (r) =>
        r.url() === origin + '/api/v1/support' &&
        r.request().method() === 'DELETE'
    )
    await admin.getByRole('button', { name: 'پایان پشتیبانی' }).click()
    const response = await closed
    assert.equal(response.status(), 200)
    await admin.getByRole('button', { name: 'تنظیمات پیامک ورود' }).waitFor()
    assert.equal(await admin.locator('header strong').count(), 0)
    const session = (await browserFetch(admin, 'session')).body
    assert.equal(session.support_id, null)
    assert.equal(session.actor_id, IDS.admin)
    return session
  }

  const supportA = await openSupport(
    IDS.accountA,
    'بازبینی محلی پشتیبانی الف',
    'a'
  )
  const queueDuringSupport = await browserFetch(admin, 'admin/queue')
  assert.equal(queueDuringSupport.status, 403)
  assertPrivateCache(queueDuringSupport.cache)
  const accountAWithSupport = await browserFetch(admin, 'accounts/' + IDS.accountA, {
    headers: { 'X-Support-Id': supportA.support_id },
  })
  assert.equal(accountAWithSupport.status, 200)
  assert.equal(accountAWithSupport.body.id, IDS.accountA)
  assertPrivateCache(accountAWithSupport.cache)
  const accountAWithoutHeader = await browserFetch(admin, 'accounts/' + IDS.accountA)
  assert.equal(accountAWithoutHeader.status, 404)
  const crossAccountB = await browserFetch(admin, 'accounts/' + IDS.accountB, {
    headers: { 'X-Support-Id': supportA.support_id },
  })
  assert.equal(crossAccountB.status, 404)
  const missingCsrf = await browserFetch(admin, 'logout', { method: 'POST', body: '{}' })
  assert.equal(missingCsrf.status, 419)
  assertPrivateCache(missingCsrf.cache)
  await closeSupport()

  const supportB = await openSupport(
    IDS.accountB,
    'بازبینی محلی پشتیبانی ب',
    'b'
  )
  const accountBWithSupport = await browserFetch(admin, 'accounts/' + IDS.accountB, {
    headers: { 'X-Support-Id': supportB.support_id },
  })
  assert.equal(accountBWithSupport.status, 200)
  assert.equal(accountBWithSupport.body.id, IDS.accountB)
  const staleSupportA = await browserFetch(admin, 'accounts/' + IDS.accountA, {
    headers: { 'X-Support-Id': supportB.support_id },
  })
  assert.equal(staleSupportA.status, 404)
  await closeSupport()
  const adminQueue = await browserFetch(admin, 'admin/queue')
  assert.equal(adminQueue.status, 200)
  assert.equal(adminQueue.body.transport, 'postgresql-outbox')
  assert.equal(adminQueue.body.horizon, false)
  assert.equal(Object.prototype.hasOwnProperty.call(adminQueue.body, 'payload'), false)
  assertPrivateCache(adminQueue.cache)
  await admin.screenshot({ path: '.zeenet/local/ui/auth-admin-dashboard.png' })

  // Same browser context second tab shares the server session; logout invalidates it.
  const adminTab2 = await preparePage(adminContext)
  await adminTab2.goto(origin)
  await adminTab2.getByRole('button', { name: 'خروج از حساب' }).waitFor()
  const loggedOut = admin.waitForResponse(
    (r) => r.url() === origin + '/api/v1/logout' && r.request().method() === 'POST'
  )
  await admin.getByRole('button', { name: 'خروج از حساب' }).click()
  assert.equal((await loggedOut).status(), 204)
  await admin.getByRole('button', { name: 'دریافت کد ورود' }).waitFor()
  await adminTab2.reload()
  await adminTab2.getByRole('button', { name: 'دریافت کد ورود' }).waitFor()
  const afterLogout = await browserFetch(adminTab2, 'session')
  assert.equal(afterLogout.status, 401)

  // Customer B cannot see admin controls or account A, and receives private/no-store responses.
  const customerContext = await browser.newContext({
    locale: 'fa-IR',
    serviceWorkers: 'block',
    viewport: { width: 390, height: 844 },
  })
  await addSession(customerContext, seeded.customer)
  const customer = await preparePage(customerContext)
  customer.on('response', recordResponse)
  await customer.goto(origin)
  await customer.getByRole('heading', { name: 'داشبورد حساب' }).waitFor()
  await customer.getByText(IDS.accountB, { exact: true }).waitFor()
  assert.equal(await customer.locator('[name=account]').count(), 0)
  assert.equal(
    await customer.getByRole('button', { name: 'تنظیمات پیامک ورود' }).count(),
    0
  )
  assert(
    await customer.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth
    ),
    'customer dashboard overflow at 390'
  )
  const customerQueue = await browserFetch(customer, 'admin/queue')
  assert.equal(customerQueue.status, 403)
  const customerCross = await browserFetch(customer, 'accounts/' + IDS.accountA)
  assert.equal(customerCross.status, 404)
  assert.equal(JSON.stringify(customerCross.body).includes(IDS.accountA), false)
  const customerOwn = await browserFetch(customer, 'accounts/' + IDS.accountB)
  assert.equal(customerOwn.status, 200)
  assert.equal(customerOwn.body.id, IDS.accountB)
  assertPrivateCache(customerOwn.cache)
  await customer.screenshot({
    path: '.zeenet/local/ui/auth-customer-390.png',
  })

  for (const item of cacheHeaders) {
    assertPrivateCache(item.cache)
  }
  console.log(
    'PASS guest, responsive mobile/password form, invalid login rejected and no session; synthetic authenticated admin/customer sessions, settings token privacy, support A/B context switch, CSRF/admin/cross-account authorization, cache no-store and logout across tabs'
  )
} finally {
  try {
    if (seeded) {
      runFixture({
        action: 'cleanup',
        ids: IDS,
        sessions: [seeded.admin.sid, seeded.customer.sid],
      })
    }
  } finally {
    await browser.close()
  }
}
