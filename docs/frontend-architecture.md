# Frontend Architecture (`frontend/`)

## 1. Stack & Tooling

- **Framework**: React 19 + TypeScript 5.7 (strict `noUnusedLocals`/`noUnusedParameters`, zero `any` in application contracts) + Vite 6 (`vite.config.ts`).
- **Styling & Icons**: Tailwind CSS 3 mapped to CSS custom variables (`tailwind.config.ts`, `styles.css`), `lucide-react` icons, locally bundled `@fontsource-variable/inter` and `@fontsource-variable/jetbrains-mono`.
- **Server State**: TanStack Query v5 (`@tanstack/react-query`) with bounded polling intervals per workspace, targeted query invalidation on mutations, and `retry: false` on HTTP 4xx errors.
- **Visualizations**: Recharts (`LineChart`, `BarChart` with `connectNulls={false}` for missing evaluation intervals) and `@xyflow/react` for directed service topology.
- **Testing**: Vitest 5 (`vitest.config.ts`) + `@testing-library/react` + `@testing-library/jest-dom` + `jsdom`.

## 2. Application Shell & Code-Split Routing

- **`frontend/src/layouts/nav.ts` & `AppShell.tsx`**:
  - 4 groups across 17 views (`WORKSPACE`, `INTELLIGENCE`, `OPERATIONS`, `SYSTEM`).
  - Collapsible desktop rail (`localStorage` key `prohori.ui.sidebarCollapsed`) + responsive mobile drawer (`< 1024px`).
  - Live contextual counts (`Incidents` active count, `Approval Inbox` pending count), Dark/Light theme switcher (`localStorage` key `prohori.ui.theme`), header Operator Session popover (`sessionStorage` key `prohori_operator_token`), confirmation-guarded Emergency Stop, and `Ctrl+K` Command Palette.
- **`frontend/src/app/App.tsx`**:
  - Hash router supporting deep links (`#incidents/{id}`, `#scenario-lab/run/{runId}`, `#traces/{traceId}`) and browser back/forward navigation.
  - Route-level `React.lazy` code splitting keeps heavy visualization bundles (`ServiceTopology` ~83.5 kB gzip, `CartesianChart` ~113.6 kB gzip) out of the initial entry chunk (`~110.9 kB gzip`).

## 3. Data Trust & Operational Boundaries

- All authorization checks, safety guard decisions, closure eligibility, and scenario acceptance checks originate strictly from backend responses.
- Untrusted log messages, spans, and change metadata are rendered purely through React text escaping (never `dangerouslySetInnerHTML`).
- All timestamps render in Bangladesh Standard Time (`Asia/Dhaka`, UTC+6) via `frontend/src/lib/format.ts`.
