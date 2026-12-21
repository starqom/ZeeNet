# Local dashboard review — 2026-12-21

Reviewed web_digest `264d3373a804281b778405539bed283c8b235dde30279aa8789066c20e5b4aea`. QA PASS and Police PASS independently for this local UI. This is a development capture taken on a modified checkout. It does not certify a fixed release or deployed system. The exact reviewed web tree is preserved at Git revision 0f67ba5726f80902064881ea3549c89b5628c365 and unchanged at 27c8018. In a separate clean checkout of that revision run `python -B tools/zn_template.py verify`. The digest is the file manifest checksum, distinct from the Git revision. Later login changes require their own review.

## Execution and source

The web entry index.html loads src/main.tsx. React mounts the original theme, font, direction and TanStack Router providers. routeTree.gen.ts selects __root, the authenticated layout and the dashboard index. The existing Header, AppSidebar, Main, Overview, Card and Table render the live view. Only / is enabled. Authentication is not yet implemented. Only local synthetic-safe service diagnostics are returned. No customer records are exposed.

The initial transfer matched 247 blobs. See [source evidence](p1-06-source.md). The 23 distinct baseline URLs included the dashboard, tasks, users, apps, chats, help, settings and nested settings, auth and error screens. Clerk was excluded to prevent external requests. No example route is enabled in the product. The reference and RTL builds were captured before replacing synthetic content. Use the original mirror for historical reference, never install the banned lock.

## Dependencies and build

The initial dependency audit reported 99 findings. Resolution within the reviewed ranges used Vite 7.3.8 and Axios 1.22.0. tools/check_web_lock.mjs matched 521 integrity entries against the npm registry. Postinstall hooks for SWC and esbuild and the optional fsevents install hook were disabled. Frozen pnpm 12.23.0 install with ignore-scripts. Final audit reported zero vulnerabilities. No Clerk runtime, remote sample avatars or Google font requests. Local Inter, Manrope and Vazirmatn are OFL packages.

TypeScript, ESLint and the Vite production build succeeded after correcting initial mobile state initialization. Vite completed in 17.52 seconds. Largest chunk 513.88 kB, gzip 150.57 kB. The chunk warning and Zod comment warnings remain. The development server is local Windows Node, behind Docker Nginx, with a static build fallback.

## UI comparison

| Region | Reference and RTL | Connected |
|---|---|---|
| Desktop shell | 256 px sidebar, 1176 by 64 header | Same dimensions, Persian controls |
| Card | 274 by 150 desktop, 358 by 150 at 390 | Same dimensions, measured values |
| Body | Synthetic sales and random chart | Service status, timestamp, version and recorded response times |
| Narrow screens | Original exceeded 320, RTL exceeded 320 and 360 | No page overflow on the six checked widths |

Run tools/ui_smoke.mjs result with playwright-core 1.66.1 installed under the ignored .zeenet/local/ui-test directory and Microsoft Edge. Browser checks covered direct navigation, six viewports, light and dark, history, mobile menu and Escape, a deliberately aborted dashboard request, reload and successful retry. Local files under .zeenet/local/ui contain the six viewport PNGs, extra menu and history views, error state and regional metrics. Raw captures remain outside Git. PHPUnit passed 9 tests with 44 assertions. The test profile rejected UI access even with the development Host header.

## Changes

| File | Purpose |
|---|---|
| `index.html` | Bundle licensed fonts locally and apply Persian typography without changing the template palette or spacing |
| `package.json` | Pin reviewed dependencies, include local fonts and remove Clerk |
| `pnpm-lock.yaml` | Pin reviewed dependencies, include local fonts and remove Clerk |
| `src/components/command-menu.tsx` | Localize visible and assistive strings in the existing component for Persian RTL |
| `src/components/config-drawer.tsx` | Localize visible and assistive strings in the existing component for Persian RTL |
| `src/components/layout/app-sidebar.tsx` | Retain the original layout, restrict navigation to working routes and adapt narrow RTL controls |
| `src/components/layout/app-title.tsx` | Retain the original layout, restrict navigation to working routes and adapt narrow RTL controls |
| `src/components/layout/authenticated-layout.tsx` | Retain the original layout, restrict navigation to working routes and adapt narrow RTL controls |
| `src/components/layout/data/sidebar-data.ts` | Retain the original layout, restrict navigation to working routes and adapt narrow RTL controls |
| `src/components/layout/main.tsx` | Retain the original layout, restrict navigation to working routes and adapt narrow RTL controls |
| `src/components/layout/top-nav.tsx` | Retain the original layout, restrict navigation to working routes and adapt narrow RTL controls |
| `src/components/search.tsx` | Localize visible and assistive strings in the existing component for Persian RTL |
| `src/components/skip-to-main.tsx` | Localize visible and assistive strings in the existing component for Persian RTL |
| `src/components/theme-switch.tsx` | Localize visible and assistive strings in the existing component for Persian RTL |
| `src/components/ui/command.tsx` | Localize visible and assistive strings in the existing component for Persian RTL |
| `src/components/ui/dialog.tsx` | Localize visible and assistive strings in the existing component for Persian RTL |
| `src/components/ui/sheet.tsx` | Localize visible and assistive strings in the existing component for Persian RTL |
| `src/components/ui/sidebar.tsx` | Localize visible and assistive strings in the existing component for Persian RTL |
| `src/config/fonts.ts` | Bundle licensed fonts locally and apply Persian typography without changing the template palette or spacing |
| `src/context/direction-provider.tsx` | Localize visible and assistive strings in the existing component for Persian RTL |
| `src/features/chats/data/convo.json` | Remove external sample portraits |
| `src/features/dashboard/components/overview.tsx` | Display PostgreSQL measurements from Laravel in the existing dashboard with explicit operational states |
| `src/features/dashboard/index.tsx` | Display PostgreSQL measurements from Laravel in the existing dashboard with explicit operational states |
| `src/features/errors/general-error.tsx` | Localize visible and assistive strings in the existing component for Persian RTL |
| `src/features/errors/not-found-error.tsx` | Localize visible and assistive strings in the existing component for Persian RTL |
| `src/hooks/use-mobile.tsx` | Initialize the breakpoint state without a synchronous update inside an effect |
| `src/main.tsx` | Restrict the application graph to the actual dashboard and remove sample redirects and external integrations |
| `src/routeTree.gen.ts` | Restrict the application graph to the actual dashboard and remove sample redirects and external integrations |
| `src/routes/__root.tsx` | Restrict the application graph to the actual dashboard and remove sample redirects and external integrations |
| `src/styles/index.css` | Bundle licensed fonts locally and apply Persian typography without changing the template palette or spacing |
| `src/styles/theme.css` | Bundle licensed fonts locally and apply Persian typography without changing the template palette or spacing |
| `tsconfig.app.json` | Restrict the application graph to the actual dashboard and remove sample redirects and external integrations |
| `vite.config.ts` | Restrict the application graph to the actual dashboard and remove sample redirects and external integrations |
## Clean revision verification on 2026-12-21

At 0f67ba5726f80902064881ea3549c89b5628c365 the fixed revision Vite build passed in 4.32 seconds with the same chunk warning. ESLint and TypeScript returned zero. PHP syntax checks passed in the application container. The live Laravel version endpoint returned that full revision. The independent reviewer accepted P1-12 for local execution only. The capacity baseline is [P1-01](p1-01-capacity-report.md).

The TypeScript import trace runs from main.tsx to routeTree.gen.ts, then routes/_authenticated/route.tsx to components/layout/authenticated-layout.tsx and routes/_authenticated/index.tsx to features/dashboard/index.tsx. The browser rendered the sidebar, header, main, h1 and table. A temporary attribute on the reference Header appeared and disappeared in the live page over Vite HMR without navigation. The checkout returned to clean state, with the six-image local receipt still valid. The trace is retained locally under .zeenet/local/ui/runtime.json. On port 8282, search, appearance settings and theme menus opened and closed with Escape.
