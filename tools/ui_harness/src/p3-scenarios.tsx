import { useState } from 'react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import {
  RouterProvider,
  createMemoryHistory,
  createRootRoute,
  createRoute,
  createRouter,
} from '@tanstack/react-router'
import { ThemeProvider } from '@/context/theme-provider'
import { SidebarInset, SidebarProvider } from '@/components/ui/sidebar'
import { TooltipProvider } from '@/components/ui/tooltip'
import { PanelSessionProvider } from '@/features/auth/session-context'
import { SignUp } from '@/features/auth/sign-up'
import { ForgotPassword } from '@/features/auth/forgot-password'
import { IdentityPage } from '@/features/identity/identity-page'
import { ContactsPage } from '@/features/contacts/contacts-page'
import { RecipientsPage } from '@/features/recipients/recipients-page'
import { AdminIdentityPage } from '@/features/admin-identity/admin-identity-page'
import { OtpSettingsPage } from '@/features/auth/otp-settings-page'

const NOW = '2026-12-25T10:00:00.000Z'

const ACTOR_CUSTOMER = 'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb'
const ACTOR_ADMIN = 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa'
const ACCOUNT_CUSTOMER = 'dddddddd-dddd-4ddd-8ddd-dddddddddddd'
const SUPPORT_ID = 'cccccccc-cccc-4ccc-8ccc-cccccccccccc'

const NOTEBOOK_ID = '11111111-1111-4111-8111-111111111111'
const FIELD_ID = '22222222-2222-4222-8222-222222222222'
const CONTACT_1 = '33333333-3333-4333-8333-333333333333'
const CONTACT_2 = '44444444-4444-4444-8444-444444444444'
const CREATED_CONTACT = 'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee'
const SNAPSHOT_1 = '66666666-6666-4666-8666-666666666666'
const SNAPSHOT_NEW = '77777777-7777-4777-8777-777777777777'
const DOC_NATIONAL = '88888888-8888-4888-8888-888888888888'
const DOC_BIRTH = '99999999-9999-4999-8999-999999999999'
const REVIEW_ACCOUNT_1 = 'e1111111-1111-4111-8111-111111111111'
const REVIEW_ACCOUNT_2 = 'e2222222-2222-4222-8222-222222222222'
const IMPORT_ID = 'f1111111-1111-4111-8111-111111111111'

const MOBILE_1 = '09120000001'
const MOBILE_2 = '09120000002'
const MOBILE_3 = '09120000003'
const MOBILE_4 = '09120000004'
const MOBILE_5 = '09120000005'

type RecordedRequest = {
  method: string
  path: string
  body: any
  csrf: string | null
  support: string | null
}

type MockResult = {
  status?: number
  json?: unknown
  body?: BodyInit | null
  headers?: Record<string, string>
  networkError?: boolean
}

type MockHandler = (
  request: RecordedRequest,
  state: Record<string, any>
) => MockResult

function installMock(
  handler: MockHandler,
  initialState: Record<string, any> = {}
): Record<string, any> {
  const state: Record<string, any> = { requests: [], ...initialState }
  ;(window as any).__p3Harness = state
  window.fetch = async (input: RequestInfo | URL, init: RequestInit = {}) => {
    const isRequest = typeof Request !== 'undefined' && input instanceof Request
    const rawUrl = isRequest
      ? (input as Request).url
      : typeof input === 'string'
        ? input
        : input.toString()
    const method = String(
      init.method ?? (isRequest ? (input as Request).method : 'GET')
    ).toUpperCase()
    const parsed = new URL(rawUrl, window.location.origin)
    if (!parsed.pathname.startsWith('/api/v1/')) {
      throw new TypeError('Unexpected harness request: ' + rawUrl)
    }
    const path =
      parsed.pathname.slice('/api/v1/'.length) + parsed.search
    const headers = new Headers(
      init.headers ?? (isRequest ? (input as Request).headers : undefined)
    )
    let body: any = null
    if (typeof init.body === 'string') {
      try {
        body = JSON.parse(init.body)
      } catch {
        body = init.body
      }
    } else if (init.body instanceof FormData) {
      const formData: Record<string, any> = {}
      for (const [key, value] of init.body.entries()) {
        formData[key] =
          typeof value === 'string'
            ? value
            : {
                name: value.name,
                type: value.type,
                size: value.size,
              }
      }
      body = { formData }
    }
    const record: RecordedRequest = {
      method,
      path,
      body,
      csrf: headers.get('X-CSRF-TOKEN'),
      support: headers.get('X-Support-Id'),
    }
    state.requests.push(record)
    const result = handler(record, state)
    if (result.networkError) throw new TypeError('Failed to fetch')
    const status = result.status ?? 200
    if (result.body !== undefined) {
      return new Response(result.body, { status, headers: result.headers })
    }
    if (result.json !== undefined) {
      return new Response(JSON.stringify(result.json), {
        status,
        headers: {
          'Content-Type': 'application/json',
          ...(result.headers ?? {}),
        },
      })
    }
    return new Response(null, { status, headers: result.headers })
  }
  return state
}

function useMock(
  handler: MockHandler,
  initialState: Record<string, any> = {}
): Record<string, any> {
  const [state] = useState(() => installMock(handler, initialState))
  return state
}

function makeSession(overrides: Record<string, any> = {}) {
  return {
    diagnostics: false,
    can_configure: false,
    actor_id: ACTOR_CUSTOMER,
    role: 'customer',
    mobile_verified: true,
    identity_status: 'approved',
    admin_permissions: [] as string[],
    account_id: ACCOUNT_CUSTOMER,
    support_id: null as string | null,
    csrf: 'csrf-token',
    navigation: [],
    navigation_generation: 'gen-p3',
    ...overrides,
  }
}

function P3Router({ children }: { children: React.ReactNode }) {
  const [router] = useState(() => {
    const rootRoute = createRootRoute({ component: () => <>{children}</> })
    const indexRoute = createRoute({
      getParentRoute: () => rootRoute,
      path: '/',
      component: () => null,
    })
    const extraRoutes = [
      '/identity',
      '/contacts',
      '/recipients',
      '/admin/identity',
      '/sign-in',
      '/sign-up',
      '/forgot-password',
      '/users',
      '/settings',
    ].map((path) =>
      createRoute({
        getParentRoute: () => rootRoute,
        path,
        component: () => null,
      })
    )
    return createRouter({
      routeTree: rootRoute.addChildren([indexRoute, ...extraRoutes]),
      history: createMemoryHistory({ initialEntries: ['/'] }),
      defaultPendingMs: 0,
      defaultPendingMinMs: 0,
    })
  })
  return <RouterProvider router={router} />
}

function P3Providers({
  session,
  children,
  auth = false,
}: {
  session?: ReturnType<typeof makeSession>
  children: React.ReactNode
  auth?: boolean
}) {
  const [queryClient] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: { retry: false, staleTime: 0, gcTime: 0 },
          mutations: { retry: false },
        },
      })
  )
  if (auth || !session) {
    return (
      <P3Router>
        <QueryClientProvider client={queryClient}>
          {children}
        </QueryClientProvider>
      </P3Router>
    )
  }
  return (
    <P3Router>
      <QueryClientProvider client={queryClient}>
        <ThemeProvider defaultTheme='light'>
          <TooltipProvider>
            <SidebarProvider defaultOpen={false}>
              <PanelSessionProvider session={session as any}>
                <SidebarInset className='@container/content min-w-0'>
                  {children}
                </SidebarInset>
              </PanelSessionProvider>
            </SidebarProvider>
          </TooltipProvider>
        </ThemeProvider>
      </QueryClientProvider>
    </P3Router>
  )
}

const notebookFixture = {
  id: NOTEBOOK_ID,
  name: 'دفترچه آزمایشی',
  contact_count: 1,
  fields: [{ id: FIELD_ID, name: 'شهر' }],
  created_at: NOW,
  updated_at: NOW,
  deleted_at: null,
}

const ownerContacts = [
  {
    id: CONTACT_1,
    mobile: MOBILE_1,
    first_name: 'علی',
    last_name: 'رضایی',
    created_at: NOW,
    updated_at: NOW,
  },
  {
    id: CONTACT_2,
    mobile: MOBILE_2,
    first_name: 'مریم',
    last_name: 'کریمی',
    created_at: NOW,
    updated_at: NOW,
  },
]

const supportContacts = [
  {
    id: CONTACT_1,
    mobile_masked: '0912***0001',
    display_name_masked: 'علی ر***',
  },
]

const ownerContactDetail = {
  ...ownerContacts[0],
  notebooks: [
    {
      id: NOTEBOOK_ID,
      name: 'دفترچه آزمایشی',
      custom_values: { [FIELD_ID]: 'تهران' },
    },
  ],
}

const supportContactDetail = {
  id: CONTACT_1,
  mobile_masked: '0912***0001',
  display_name_masked: 'علی ر***',
}

const docNational = {
  id: DOC_NATIONAL,
  kind: 'national_id_card',
  original_name: 'id-card.pdf',
  mime: 'application/pdf',
  size: 1024,
  uploaded_at: NOW,
}

const docBirth = {
  id: DOC_BIRTH,
  kind: 'birth_certificate',
  original_name: 'birth-certificate.png',
  mime: 'image/png',
  size: 2048,
  uploaded_at: NOW,
}

// --- P3 recipients scenario -------------------------------------------------

function RecipientsScenario({ variant }: { variant: string }) {
  useMock(
    (request, state) => {
      const [base] = request.path.split('?')
      if (request.method === 'GET' && base === 'notebooks') {
        return { json: { notebooks: [notebookFixture] } }
      }
      if (request.method === 'GET' && base === 'contacts') {
        return {
          json: {
            contacts: ownerContacts,
            pagination: {
              page: 1,
              per_page: 10,
              total: ownerContacts.length,
              total_pages: 1,
            },
          },
        }
      }
      if (request.method === 'GET' && base === 'recipients/snapshots') {
        return { json: { snapshots: state.snapshots } }
      }
      if (
        request.method === 'GET' &&
        base.startsWith('recipients/snapshots/')
      ) {
        return {
          json: {
            id: SNAPSHOT_1,
            unique_count: 2,
            duplicate_count: 0,
            submitted_count: 2,
            created_at: NOW,
            items: [
              {
                mobile: MOBILE_1,
                first_name: 'علی',
                last_name: 'رضایی',
                source: 'notebook',
              },
              {
                mobile: MOBILE_4,
                first_name: null,
                last_name: null,
                source: 'manual',
              },
            ],
          },
        }
      }
      if (request.method === 'POST' && base === 'recipients/snapshots') {
        if (variant === 'error') {
          return { status: 422, json: { message: 'invalid' } }
        }
        state.lastCreatePayload = request.body
        const created = {
          id: SNAPSHOT_NEW,
          unique_count: 3,
          duplicate_count: 2,
          submitted_count: 5,
          created_at: NOW,
          items: [
            {
              mobile: MOBILE_1,
              first_name: 'علی',
              last_name: 'رضایی',
              source: 'notebook',
            },
            {
              mobile: MOBILE_3,
              first_name: null,
              last_name: null,
              source: 'manual',
            },
            {
              mobile: MOBILE_4,
              first_name: null,
              last_name: null,
              source: 'manual',
            },
          ],
        }
        state.snapshots = [
          {
            id: SNAPSHOT_NEW,
            unique_count: 3,
            duplicate_count: 2,
            created_at: NOW,
          },
          ...state.snapshots,
        ]
        return { status: 201, json: created }
      }
      return { status: 404, json: { message: 'not found: ' + request.path } }
    },
    {
      snapshots: [
        {
          id: SNAPSHOT_1,
          unique_count: 2,
          duplicate_count: 0,
          created_at: NOW,
        },
      ],
    }
  )

  const session = makeSession({
    identity_status: variant === 'unapproved' ? 'submitted' : 'approved',
  })

  return (
    <P3Providers session={session}>
      <RecipientsPage />
    </P3Providers>
  )
}

// --- P3 admin identity scenario ---------------------------------------------

const reviewItems = [
  {
    account_id: REVIEW_ACCOUNT_1,
    status: 'submitted',
    first_name: 'سارا',
    family_name: 'احمدی',
    national_id: '0012345678',
    birth_certificate_number: '123456',
    address: 'نشانی آزمایشی اول',
    birth_date: '1990-01-01',
    bank_card_masked: '6037-****-****-1234',
    mobile_verified: true,
    submitted_at: NOW,
    reviewed_at: null,
    rejection_reason: null,
    documents: [docNational, docBirth],
  },
  {
    account_id: REVIEW_ACCOUNT_2,
    status: 'submitted',
    first_name: 'حسن',
    family_name: 'رضایی',
    national_id: '0098765432',
    birth_certificate_number: '654321',
    address: 'نشانی آزمایشی دوم',
    birth_date: '1988-05-20',
    bank_card_masked: '6037-****-****-5678',
    mobile_verified: true,
    submitted_at: NOW,
    reviewed_at: null,
    rejection_reason: null,
    documents: [docNational, docBirth],
  },
]

function AdminIdentityScenario({ variant }: { variant: string }) {
  useMock(
    (request, state) => {
      const [base, query = ''] = request.path.split('?')
      if (request.method === 'GET' && base === 'admin/identity/reviews') {
        const status = new URLSearchParams(query).get('status') ?? 'submitted'
        if (status === 'submitted') {
          return { json: { items: state.items, total: state.items.length } }
        }
        if (status === 'approved') {
          return {
            json: {
              items: [
                {
                  ...reviewItems[0],
                  status: 'approved',
                  reviewed_at: NOW,
                },
              ],
              total: 1,
            },
          }
        }
        return { json: { items: [], total: 0 } }
      }
      const decisionMatch = base.match(
        /^admin\/identity\/reviews\/([^/]+)\/decision$/
      )
      if (request.method === 'POST' && decisionMatch) {
        const accountId = decisionMatch[1]
        state.decisions.push({
          accountId,
          body: request.body,
          csrf: request.csrf,
        })
        state.items = state.items.filter(
          (item: any) => item.account_id !== accountId
        )
        if (request.body?.decision === 'approve') {
          return {
            json: {
              status: 'approved',
              gift: { status: 'issued', credit_issued: true },
            },
          }
        }
        return { json: { status: 'rejected' } }
      }
      const docMatch = base.match(/^admin\/identity\/documents\/([^/]+)$/)
      if (request.method === 'GET' && docMatch) {
        return {
          status: 200,
          body: new Uint8Array([37, 80, 68, 70, 45, 49, 46, 52]),
          headers: {
            'Content-Type': 'application/pdf',
            'Content-Disposition': 'attachment; filename="id-card.pdf"',
          },
        }
      }
      return { status: 404, json: { message: 'not found: ' + request.path } }
    },
    {
      items: reviewItems.map((item) => ({ ...item })),
      decisions: [],
    }
  )

  let session
  if (variant === 'no-permission') {
    session = makeSession({
      role: 'admin',
      actor_id: ACTOR_ADMIN,
      account_id: null,
      identity_status: null,
      admin_permissions: ['contacts.restore'],
    })
  } else if (variant === 'support') {
    session = makeSession({
      role: 'admin',
      actor_id: ACTOR_ADMIN,
      account_id: null,
      support_id: SUPPORT_ID,
      identity_status: null,
      admin_permissions: ['identity.review', 'contacts.restore'],
    })
  } else {
    session = makeSession({
      role: 'admin',
      actor_id: ACTOR_ADMIN,
      account_id: null,
      identity_status: null,
      admin_permissions: ['identity.review'],
    })
  }

  return (
    <P3Providers session={session}>
      <AdminIdentityPage />
    </P3Providers>
  )
}

// --- P3 contacts scenario ---------------------------------------------------

function ContactsScenario({ variant }: { variant: string }) {
  const isSupport = variant === 'support'
  useMock(
    (request, state) => {
      const [base] = request.path.split('?')
      if (request.method === 'GET' && base === 'notebooks') {
        return {
          json: {
            notebooks: [
              isSupport
                ? {
                    id: NOTEBOOK_ID,
                    name: notebookFixture.name,
                    contact_count: 1,
                    created_at: NOW,
                    updated_at: NOW,
                    deleted_at: null,
                  }
                : notebookFixture,
            ],
          },
        }
      }
      if (request.method === 'GET' && base === 'contacts') {
        const contacts = isSupport ? supportContacts : state.contacts
        return {
          json: {
            contacts,
            pagination: {
              page: 1,
              per_page: 20,
              total: contacts.length,
              total_pages: 1,
            },
          },
        }
      }
      if (request.method === 'GET' && base === `contacts/${CONTACT_1}`) {
        return {
          json: isSupport ? supportContactDetail : state.contactDetail,
        }
      }
      if (request.method === 'PATCH' && base === `contacts/${CONTACT_1}`) {
        state.contactDetail = {
          ...state.contactDetail,
          first_name: request.body?.first_name ?? null,
          last_name: request.body?.last_name ?? null,
        }
        state.contacts = state.contacts.map((contact: any) =>
          contact.id === CONTACT_1
            ? {
                ...contact,
                first_name: state.contactDetail.first_name,
                last_name: state.contactDetail.last_name,
              }
            : contact
        )
        return { json: state.contactDetail }
      }
      if (request.method === 'POST' && base === 'contacts') {
        state.createdPayload = request.body
        const nextContact = {
          id: CREATED_CONTACT,
          mobile: request.body?.mobile ?? '',
          first_name: request.body?.first_name ?? null,
          last_name: request.body?.last_name ?? null,
          created_at: NOW,
          updated_at: NOW,
        }
        state.contacts = [...state.contacts, nextContact]
        return {
          status: 201,
          json: {
            created: true,
            contact: nextContact,
            notebook_id: request.body?.notebook_id ?? null,
          },
        }
      }
      if (request.method === 'GET' && base === 'contacts/imports/sample') {
        return {
          status: 200,
          body: 'mobile,first_name,last_name\n09XXXXXXXXX,نام,نام‌خانوادگی\n',
          headers: {
            'Content-Type': 'text/csv; charset=UTF-8',
            'Content-Disposition': 'attachment; filename="contacts-sample.csv"',
          },
        }
      }
      if (request.method === 'POST' && base === 'contacts/imports') {
        state.importUpload = request.body
        return { status: 201, json: state.importReport }
      }
      if (
        request.method === 'GET' &&
        base.match(/^contacts\/imports\/[^/]+$/)
      ) {
        return { json: state.importReport }
      }
      if (
        request.method === 'GET' &&
        base.match(/^contacts\/imports\/[^/]+\/errors\.csv$/)
      ) {
        return {
          status: 200,
          body: 'row_number,message\n2,شماره موبایل نامعتبر است\n',
          headers: {
            'Content-Type': 'text/csv; charset=UTF-8',
            'Content-Disposition':
              'attachment; filename="import-errors.csv"',
          },
        }
      }
      if (
        request.method === 'POST' &&
        base.match(/^contacts\/imports\/[^/]+\/commit$/)
      ) {
        state.importCommit = request.body
        state.importReport = {
          ...state.importReport,
          status: 'committed',
        }
        return {
          json: {
            status: 'committed',
            summary: state.importReport.summary,
            committed: {
              created: 1,
              attached: 0,
              updated: 0,
              skipped: 0,
              rejected: 1,
            },
          },
        }
      }
      if (
        request.method === 'DELETE' &&
        base.startsWith(`notebooks/${NOTEBOOK_ID}/contacts/`)
      ) {
        return { status: 204 }
      }
      return { status: 404, json: { message: 'not found: ' + request.path } }
    },
    {
      contacts: ownerContacts.map((contact) => ({ ...contact })),
      contactDetail: {
        ...ownerContactDetail,
        notebooks: ownerContactDetail.notebooks.map((membership) => ({
          ...membership,
          custom_values: { ...membership.custom_values },
        })),
      },
      importUpload: null,
      importCommit: null,
      importReport: {
        id: IMPORT_ID,
        status: 'previewed',
        summary: { total: 2, valid: 1, invalid: 1, duplicate: 0, conflict: 0 },
        columns: ['mobile', 'first_name', 'last_name'],
        mapping: {
          mobile: 'mobile',
          first_name: 'first_name',
          last_name: 'last_name',
        },
        rows: [
          {
            row_number: 1,
            status: 'valid',
            message: null,
            mobile: MOBILE_5,
            first_name: 'سارا',
            last_name: '',
          },
          {
            row_number: 2,
            status: 'invalid',
            message: 'شماره موبایل نامعتبر است',
            mobile: '123',
            first_name: '',
            last_name: '',
          },
        ],
      },
    }
  )

  const session = isSupport
    ? makeSession({
        role: 'admin',
        actor_id: ACTOR_ADMIN,
        account_id: null,
        support_id: SUPPORT_ID,
        identity_status: null,
        admin_permissions: ['identity.review', 'contacts.restore'],
      })
    : makeSession({ identity_status: 'approved' })

  return (
    <P3Providers session={session}>
      <ContactsPage />
    </P3Providers>
  )
}

// --- P3 identity scenario ---------------------------------------------------

function IdentityScenario({ variant }: { variant: string }) {
  useMock(
    (request, state) => {
      const [base] = request.path.split('?')
      if (request.method === 'GET' && base === 'identity') {
        return { json: state.profile }
      }
      if (request.method === 'PUT' && base === 'identity') {
        state.profileUpdates.push(request.body)
        const next = { ...state.profile }
        for (const [key, value] of Object.entries(request.body ?? {})) {
          if (key === 'bank_card') {
            next.bank_card_masked = '6037-****-****-1234'
          } else {
            next[key] = value
          }
        }
        state.profile = next
        return { json: state.profile }
      }
      if (request.method === 'POST' && base === 'identity/documents') {
        state.uploads.push(request.body)
        const kind = request.body?.formData?.kind
        const doc =
          kind === 'national_id_card'
            ? {
                id: DOC_NATIONAL,
                kind,
                original_name: request.body?.formData?.file?.name ?? 'id.pdf',
                mime:
                  request.body?.formData?.file?.type ?? 'application/pdf',
                size: request.body?.formData?.file?.size ?? 1024,
                uploaded_at: NOW,
              }
            : {
                id: DOC_BIRTH,
                kind,
                original_name:
                  request.body?.formData?.file?.name ?? 'birth.png',
                mime: request.body?.formData?.file?.type ?? 'image/png',
                size: request.body?.formData?.file?.size ?? 2048,
                uploaded_at: NOW,
              }
        state.profile = {
          ...state.profile,
          documents: [
            ...state.profile.documents.filter((d: any) => d.kind !== kind),
            doc,
          ],
        }
        return { status: 201, json: doc }
      }
      if (request.method === 'POST' && base === 'identity/submit') {
        if (
          !state.profile.address ||
          state.profile.documents.length < 2 ||
          !state.profile.mobile_verified
        ) {
          return { status: 409, json: { message: 'incomplete' } }
        }
        state.profile = {
          ...state.profile,
          status: 'submitted',
          submitted_at: NOW,
        }
        return { json: state.profile }
      }
      return { status: 404, json: { message: 'not found: ' + request.path } }
    },
    {
      profileUpdates: [],
      uploads: [],
      profile: {
        status: 'incomplete',
        first_name: null,
        family_name: null,
        national_id: null,
        birth_certificate_number: null,
        address: null,
        birth_date: null,
        bank_card_masked: null,
        mobile_verified: true,
        rejection_reason: null,
        submitted_at: null,
        reviewed_at: null,
        documents: [],
      },
    }
  )

  const session =
    variant === 'forbidden'
      ? makeSession({
          role: 'admin',
          actor_id: ACTOR_ADMIN,
          account_id: null,
          identity_status: null,
          admin_permissions: ['identity.review'],
        })
      : makeSession({ identity_status: 'incomplete' })

  return (
    <P3Providers session={session}>
      <IdentityPage />
    </P3Providers>
  )
}

// --- P3 auth lifecycle scenarios -------------------------------------------

function authHandler(mode: 'register' | 'recovery'): MockHandler {
  return (request, state) => {
    if (request.method === 'GET' && request.path === 'csrf') {
      state.csrfCount += 1
      const token = `csrf-${state.csrfCount}`
      state.lastCsrf = token
      return { json: { csrf: token } }
    }
    if (request.method === 'POST' && request.path === 'register') {
      if (state.variant === 'conflict') {
        return { status: 409, json: { message: 'conflict' } }
      }
      return {
        status: 202,
        json: { expires_in: 120, resend_after: 60 },
      }
    }
    if (request.method === 'POST' && request.path === 'register/resend') {
      return { status: 202, json: { expires_in: 120, resend_after: 60 } }
    }
    if (request.method === 'POST' && request.path === 'register/verify') {
      return { status: 401, json: { message: 'invalid code' } }
    }
    if (request.method === 'POST' && request.path === 'recovery/request') {
      return { status: 202, json: { expires_in: 120, resend_after: 60 } }
    }
    if (request.method === 'POST' && request.path === 'recovery/verify') {
      return { status: 204 }
    }
    void mode
    return { status: 404, json: { message: 'not found: ' + request.path } }
  }
}

function SignUpScenario({ variant }: { variant: string }) {
  useMock(authHandler('register'), { variant, csrfCount: 0 })
  return (
    <P3Providers auth>
      <SignUp />
    </P3Providers>
  )
}

function ForgotPasswordScenario() {
  useMock(authHandler('recovery'), { csrfCount: 0 })
  return (
    <P3Providers auth>
      <ForgotPassword />
    </P3Providers>
  )
}

function OtpSettingsScenario() {
  useMock(
    (request, state) => {
      if (request.method === 'GET' && request.path === 'settings/otp') {
        return { json: state.settings }
      }
      if (request.method === 'PUT' && request.path === 'settings/otp') {
        state.updates.push(request.body)
        const body = request.body ?? {}
        state.settings = {
          from: body.from ?? state.settings.from,
          mode: body.mode ?? state.settings.mode,
          pattern_id: body.pattern_id ?? state.settings.pattern_id,
          variable: body.variable ?? state.settings.variable,
          format: body.format ?? state.settings.format,
          template: body.template ?? state.settings.template,
        }
        return { json: state.settings }
      }
      return { status: 404, json: { message: 'not found: ' + request.path } }
    },
    {
      updates: [],
      settings: {
        from: '500010',
        mode: 'pattern',
        pattern_id: 1891,
        variable: 'verification-code',
        format: 'string',
        template: 'کد ورود شما: {code}',
      },
    }
  )
  const session = makeSession({
    role: 'admin',
    can_configure: true,
    actor_id: ACTOR_ADMIN,
    account_id: null,
    identity_status: null,
  })
  return (
    <P3Providers session={session}>
      <OtpSettingsPage />
    </P3Providers>
  )
}

export function P3Scenario({
  scenario,
  variant,
}: {
  scenario: string
  variant: string
}) {
  if (scenario === 'p3-otp-settings') return <OtpSettingsScenario />
  if (scenario === 'p3-recipients')
    return <RecipientsScenario variant={variant} />
  if (scenario === 'p3-admin-identity')
    return <AdminIdentityScenario variant={variant} />
  if (scenario === 'p3-contacts')
    return <ContactsScenario variant={variant} />
  if (scenario === 'p3-identity')
    return <IdentityScenario variant={variant} />
  if (scenario === 'p3-sign-up')
    return <SignUpScenario variant={variant} />
  if (scenario === 'p3-forgot-password') return <ForgotPasswordScenario />
  return <main>سناریوی ناشناخته</main>
}
