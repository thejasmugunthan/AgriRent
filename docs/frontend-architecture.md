# AgriRent Frontend Architecture (`frontend/`)

## 1. Executive Summary & Current Baseline

The `frontend/` workspace on `develop` (`ca055886`) runs **Vite 8.4.4**, **React 19.2.0**, **TypeScript 7.1.2** (`strict: true`, `allowJs: true`), **React Router v7.9.5**, **Tailwind CSS 3.4.1**, **@tanstack/react-query 5.108.8**, and **Vitest 5.1.2**.

It already includes the redesigned **13-section Public Landing Page** (`src/pages/LandingPage.tsx` + `src/components/landing/*`), public marketplace & intelligent search pages (`EquipmentMarketplace.tsx`, `IntelligentSearchPage.tsx`, `InfoPages.tsx`), design tokens (`src/styles/tokens.css`), and shared UI primitives (`src/components/ui/*`). Alongside them sit **18 routed legacy `.jsx` pages**, **3 orphaned `.jsx` pages** (`Welcome.jsx`, `RentMachine.jsx`, `RenterProfile.jsx`), **19 per-page `.css` files** (`src/css/*`), and legacy untyped API modules (`src/api.js`, `src/api/*`) targeting Express (`:5000`) and retired ML endpoints.

This specification defines the target modular architecture, proxy split, TanStack Query conventions, typed HTTP/WebSocket clients, and the complete **17 Farmer / 18 Owner / 15 Admin** portal migration map.

---

## 2. Target Directory Structure (`frontend/src/`)

```text
frontend/src/
├── app/
│   ├── App.tsx                  # Root router, Suspense boundaries, ErrorBoundary, QueryClientProvider
│   ├── queryClient.ts           # TanStack QueryClient defaults, retry/error policy, query key factories
│   ├── routes/                  # PublicRoutes, AuthRoutes, FarmerRoutes, OwnerRoutes, AdminRoutes
│   └── guards/
│       └── ProtectedRoute.tsx   # Role-aware route guard backed by /api/v1/auth/me
├── assets/                      # Static photography & optimized WebP assets (landing/, icons)
├── components/
│   ├── ui/                      # Shared accessible primitives (Button, Badge, Accordion, Card, Skeleton, etc.)
│   ├── landing/                 # 13-section landing page modules
│   └── layout/                  # AppShell, PortalSidebar, TopBar, RoleSwitcher, NotificationBell
├── features/                    # Domain-colocated feature modules (components + query hooks + schemas)
│   ├── auth/                    # Login, Register, VerifyEmail, ResetPassword, session hydration
│   ├── marketplace/             # Catalog filters, equipment detail, saved items, categories
│   ├── bookings/                # Quote preview, date conflict calendar, checkout, status timeline
│   ├── payments/                # Razorpay checkout bridge, payment history, receipts, refunds
│   ├── equipment/               # Owner fleet CRUD, image uploader (presigned S3), availability blocks
│   ├── intelligence/            # 10-step recommender UI, cost breakdown, weather, NL search, AI & voice
│   ├── messaging/               # Conversation list, real-time thread, read receipts (/api/v1/ws)
│   ├── notifications/           # Real-time notification center & unread badge
│   ├── reviews/                 # Verified post-booking rating & review submission/moderation
│   ├── disputes/                # Dispute filing, evidence upload, Support/Admin resolution
│   └── admin/                   # KYC queue, listing moderation, taxonomy, audit logs, reports
├── pages/                       # Thin route-level page wrappers composing features/ + layout/
│   ├── public/                  # LandingPage, EquipmentMarketplace, IntelligentSearchPage, InfoPages
│   ├── auth/                    # LoginPage, RegisterPage, VerifyEmailPage, ResetPasswordPage
│   ├── farmer/                  # 17 Farmer portal route entrypoints
│   ├── owner/                   # 18 Owner portal route entrypoints
│   └── admin/                   # 15 Admin portal route entrypoints
├── services/
│   ├── httpClient.ts            # Typed /api/v1 HTTP client (refresh rotation, AbortSignal, timeouts, retries)
│   ├── legacyClient.ts          # Temporary Express (/api) adapter for unmigrated JSX pages (retired Phase 20)
│   ├── marketplaceApi.ts        # Public marketplace + intelligence API functions (migrated onto httpClient)
│   └── *.api.ts                 # Domain service modules generated/aligned with FastAPI OpenAPI schemas
├── hooks/
│   ├── useWebSocket.ts          # Native WebSocket (/api/v1/ws) hook with reconnect & query sync
│   ├── useScrollReveal.ts       # Existing scroll reveal hook
│   └── useDebounce.ts           # Search/filter debounce hook
├── store/
│   ├── authStore.ts             # In-memory access token + authenticated user/roles state (no raw token in localStorage)
│   └── uiStore.ts               # Sidebar state, active portal preference, language (en/kn/ta/ml)
├── types/
│   ├── api.ts                   # Standard API envelope, PaginationMeta, FastAPI 422 ValidationError types
│   ├── openapi.generated.ts     # Generated from FastAPI /api/v1/openapi.json
│   └── marketplace.ts           # Domain UI models
├── utils/
│   ├── currency.ts              # INR formatting & deterministic day/deposit breakdown helpers
│   ├── dates.ts                 # ISO date-range formatting & overlap helpers
│   └── errors.ts                # Normalized API error message extractor
└── styles/
    ├── tokens.css               # Brand palette, typography, spacing, radii, elevation tokens
    └── index.css                # Tailwind @layer base/components/utilities
```

---

## 3. Vite Proxy Split & Coexistence Configuration

`frontend/vite.config.ts` already routes `/api/v1` to `:8000` and `/api` + `/uploads` to `:5000`. Two adjustments are required for full WebSocket and FastAPI coexistence:

1. **Enable WebSocket Proxying on `/api/v1`**: Add `ws: true` on the `/api/v1` proxy entry so `/api/v1/ws` tunnels cleanly to FastAPI (`http://localhost:8000`):
   ```ts
   server: {
     port: 3000,
     proxy: {
       "/api/v1": {
         target: "http://localhost:8000",
         changeOrigin: true,
         ws: true, // Required for native FastAPI WebSockets (/api/v1/ws)
       },
       "/api": {
         target: "http://localhost:5000",
         changeOrigin: true,
       },
       "/uploads": {
         target: "http://localhost:5000",
         changeOrigin: true,
       },
     },
   }
   ```
2. **Fix `src/services/marketplaceApi.ts` & Retire `src/api/machineApi.js` `:8000` Collision**:
   - `marketplaceApi.ts` defaults `API_ORIGIN` to `""` (empty string when `VITE_API_BASE_URL` is unset) so `v1Client` (`/api/v1`) routes cleanly through Vite's dev proxy to FastAPI `:8000`, while `legacyClient` stays pointed at `${API_ORIGIN || "http://localhost:5000"}/api` (or `VITE_LEGACY_API_BASE_URL`) for Express `/api/machines` fallback during progressive migration.
   - `queryIntelligentSearch` invokes `POST /api/v1/intelligence/search` on `backend/` (`:8000`), which delegates internally via `httpx` to the dedicated `intelligence/` FastAPI service (`:8001`).
   - `src/api/machineApi.js` currently calls `http://127.0.0.1:8000${endpoint}` for legacy ML `predictPrice`. Remove that call immediately so legacy JSX pages do not collide with the new FastAPI server on `:8000`.

---

## 4. TanStack Query Server-State Conventions

Server state is owned exclusively by `@tanstack/react-query` (`v5`), configured in `src/app/queryClient.ts`:

### 4.1 `QueryClient` Defaults
- **`staleTime`**: `30_000` ms default for catalogs/lists; `5 * 60_000` ms for static reference tables (`categories`, `agri/crops`, `core/states`, `core/districts`); `0` ms for live availability checks and booking checkout quotes.
- **`gcTime`**: `5 * 60_000` ms.
- **`retry`**: Retry **only** safe read queries (`false` on `400`, `401`, `403`, `404`, `409`, `422`), max 2 retries with exponential backoff on `5xx`/network errors. Mutations default to `retry: 0` unless an `Idempotency-Key` is supplied.
- **`refetchOnWindowFocus`**: Enabled for authenticated portal dashboards/bookings/notifications; disabled for multi-step forms.

### 4.2 Query Key Factory Convention

Every feature module exports a deterministic query key factory to prevent cache collisions and enable targeted invalidation:

```ts
export const equipmentKeys = {
  all: ["equipment"] as const,
  lists: () => [...equipmentKeys.all, "list"] as const,
  list: (filters: MarketplaceSearchParams) => [...equipmentKeys.lists(), filters] as const,
  details: () => [...equipmentKeys.all, "detail"] as const,
  detail: (id: string | number) => [...equipmentKeys.details(), String(id)] as const,
  availability: (id: string | number, month: string) =>
    [...equipmentKeys.detail(id), "availability", month] as const,
};
```

### 4.3 Mutation Invalidation Matrix
- **Booking created / confirmed / cancelled**: Invalidate `bookingKeys.lists()`, `bookingKeys.detail(id)`, `equipmentKeys.availability(equipmentId, *)`, and `notificationKeys.unreadCount()`.
- **Equipment created / updated / image uploaded**: Invalidate `equipmentKeys.lists()`, `ownerKeys.fleet()`, and `equipmentKeys.detail(id)`.
- **Message sent / read**: Update `messagingKeys.messages(conversationId)` cache immediately on WebSocket `message.created` event and invalidate `messagingKeys.conversations()`.

---

## 5. Typed HTTP Client (`services/httpClient.ts`)

All `/api/v1` requests flow through a single typed client (`services/httpClient.ts`) replacing `src/api.js`, `src/api/axiosClient.js`, and direct `axios` usage:

| Capability | Design Specification |
| :--- | :--- |
| **Base URL & Credentials** | Relative `/api/v1` in dev (Vite proxy -> `:8000`) or `VITE_API_V1_BASE_URL`; `credentials: "include"` (`withCredentials: true`) so `httpOnly` refresh cookies travel securely on auth endpoints. |
| **Access Token Injection** | Reads short-lived JWT access token from in-memory `authStore` (avoiding persistent `localStorage.getItem("token")` XSS exposure once Phase 4/16 auth cutover lands). |
| **Single-Flight Refresh Rotation** | On `401 Unauthorized` (excluding `/auth/login`, `/auth/refresh`), a shared `refreshPromise` mutex calls `POST /api/v1/auth/refresh` once, updates the in-memory token, and replays queued concurrent requests. If refresh fails (`401`/`403`), clears session state and redirects to `/login`. |
| **Request Cancellation** | Accepts `signal?: AbortSignal` on all query functions (`queryFn: ({ signal }) => fetchEquipment(params, { signal })`) so TanStack Query cancels stale in-flight searches on rapid filter/route changes. |
| **Bounded Timeouts** | Default `8_000` ms (`15_000` ms for LLM/assistant/voice endpoints; `30_000` ms for presigned file uploads), wired cleanly via `AbortSignal.timeout` + caller signal composition. |
| **Safe Retries** | Retries only idempotent `GET`/`HEAD` requests on transient network/`502`/`503`/`504` responses (max 2 attempts with jitter), or `POST` requests carrying an explicit `Idempotency-Key` header. Never retries `400`/`401`/`403`/`404`/`409`/`422`. |
| **Correlation & Error Normalization** | Attaches `X-Request-Id` UUID per call; normalizes FastAPI `422` `detail` arrays and standard `{ success: false, error: { code, message, details } }` envelopes into a typed `ApiClientError` class. |

---

## 6. Native WebSocket Hook (`hooks/useWebSocket.ts`)

Replaces `socket.io-client` (`backend/server.js` legacy Socket.IO) with a lightweight native browser `WebSocket` hook targeting FastAPI's `/api/v1/ws`:

```mermaid
stateDiagram-v2
    [*] --> Disconnected
    Disconnected --> Connecting: Authenticated session available
    Connecting --> Connected: Socket open + auth accepted
    Connecting --> Reconnecting: Transient close / network drop
    Connected --> Connected: Heartbeat ping/pong + room events
    Connected --> Reconnecting: Unexpected close (not 4401/4403)
    Connected --> Disconnected: Logout / unmount / auth rejected (4401)
    Reconnecting --> Connecting: Exponential backoff (1s -> 2s -> 4s -> max 30s)
```

### Key Responsibilities
1. **Endpoint Resolution**: Resolves `ws(s)://${location.host}/api/v1/ws` in development (through Vite `ws: true` proxy) or `VITE_WS_BASE_URL` in production.
2. **Authentication**: Sends the JWT access token cleanly during connection/first-frame auth (`{ type: "auth", token }`); if the server closes with `4401`/`4403`, halts reconnect and triggers token refresh or logout.
3. **Room Lifecycle**: Exposes `joinConversation(conversationId)`, `leaveConversation(conversationId)`, and `sendMessage(conversationId, body)`. Re-subscribes active rooms automatically after reconnect.
4. **Query Cache Sync**: Dispatches incoming `message.created`, `message.read`, `notification.new`, and `booking.updated` events directly into `queryClient.setQueryData(...)` and invalidates unread counters.

---

## 7. Portal View Migration Map (17 Farmer / 18 Owner / 15 Admin Views)

### Public & Auth Routes (Shared Foundation)
- `/` & `/welcome` -> `src/pages/LandingPage.tsx` (13 sections, complete)
- `/equipment` & `/equipment/:id` -> `src/pages/public/EquipmentMarketplace.tsx` & detail view
- `/intelligent-search` -> `src/pages/public/IntelligentSearchPage.tsx`
- `/about`, `/contact`, `/support`, `/terms`, `/privacy` -> `src/pages/public/InfoPages.tsx`
- `/login`, `/register`, `/verify-email`, `/reset-password` -> migrating `Login.jsx` & `Register.jsx` + new verification/reset pages

---

### 7.1 Farmer Portal Views (17 Views — `/farmer/*`)

| # | Target Route | View Name | Legacy Source | Target Feature Slice | Primary `/api/v1` Endpoints |
| :---: | :--- | :--- | :--- | :--- | :--- |
| 1 | `/farmer/dashboard` | Farmer Dashboard | `RenterDashboard.jsx` | `features/bookings`, `features/notifications` | `GET /bookings?scope=farmer`, `GET /notifications/unread-count` |
| 2 | `/farmer/browse` | Browse & Filter Equipment | `BrowseMachines.jsx` | `features/marketplace` | `GET /equipment`, `GET /categories`, `GET /agriculture/locations` |
| 3 | `/farmer/equipment/:id` | Equipment Detail & Specs | `Renter/ViewMachine.jsx` | `features/marketplace`, `features/reviews` | `GET /equipment/{id}`, `GET /availability/equipment/{id}`, `GET /reviews?equipmentId={id}` |
| 4 | `/farmer/recommender` | Crop-Operation Recommender | *New (replaces `cropLogic.js`)* | `features/intelligence` | `GET /agriculture/crops`, `POST /intelligence/recommendations` |
| 5 | `/farmer/quote` | Rental Cost & Quote Calculator | *New (replaces `PricePredictor.jsx`)* | `features/intelligence`, `features/bookings` | `POST /intelligence/quote-preview` |
| 6 | `/farmer/book/:equipmentId` | Booking Checkout & Dates | `Booking.jsx` *(+ orphaned `RentMachine.jsx`)* | `features/bookings`, `features/payments` | `POST /bookings`, `POST /payments/orders` |
| 7 | `/farmer/bookings` | My Bookings List | `MyRentals.jsx` | `features/bookings` | `GET /bookings?scope=farmer` |
| 8 | `/farmer/bookings/:id` | Booking Detail & Timeline | *New* | `features/bookings` | `GET /bookings/{id}`, `POST /bookings/{id}/cancel` |
| 9 | `/farmer/payments` | Payments & Invoices | *New* | `features/payments` | `GET /payments?scope=farmer`, `POST /payments/verify` |
| 10 | `/farmer/refunds` | Refund Requests & Status | *New* | `features/payments` | `GET /refunds?scope=farmer` |
| 11 | `/farmer/saved` | Saved Equipment | *New* | `features/marketplace` | `GET /equipment/saved`, `POST/DELETE /equipment/{id}/save` |
| 12 | `/farmer/weather` | Weather & Crop Advisory | *New (replaces `weatherApi.js`)* | `features/intelligence` | `GET /intelligence/weather`, `GET /agriculture/advisory` |
| 13 | `/farmer/assistant` | AgriRent AI Assistant | *New* | `features/intelligence` | `POST /intelligence/assistant/chat` |
| 14 | `/farmer/voice` | Multilingual Voice (`kn`/`ta`/`ml`/`en`) | *New* | `features/intelligence` | `POST /intelligence/voice/turn` |
| 15 | `/farmer/messages` | Messages & Owner Chat | `ChatSupport.jsx` | `features/messaging` | `GET /messaging/conversations`, `WS /api/v1/ws` |
| 16 | `/farmer/reviews` | Rate & Review Bookings | `RateMachine.jsx` | `features/reviews` | `POST /reviews`, `GET /reviews?author=me` |
| 17 | `/farmer/profile` | Profile, Addresses & Disputes | `Profile.jsx`, `RenterAnalytics.jsx` *(+ orphaned `RenterProfile.jsx`)* | `features/auth`, `features/disputes` | `GET/PATCH /users/me`, `GET/POST /users/me/addresses`, `GET/POST /disputes` |

*(Note: Notifications drawer/page and analytics widgets integrate directly within Dashboard/Header and Profile/Bookings without adding unmapped routes; legacy `/renter-dashboard`, `/browse-machines`, `/my-rentals`, `/renter-analytics`, `/rate-machine/:machineId`, `/rent-machine/:machineId`, and `/machine/:id` redirect smoothly to `/farmer/*` during transition.)*

---

### 7.2 Owner Portal Views (18 Views — `/owner/*`)

| # | Target Route | View Name | Legacy Source | Target Feature Slice | Primary `/api/v1` Endpoints |
| :---: | :--- | :--- | :--- | :--- | :--- |
| 1 | `/owner/dashboard` | Owner Dashboard | `OwnerDashboard.jsx` | `features/equipment`, `features/bookings` | `GET /bookings?scope=owner`, `GET /bookings/analytics/owner` |
| 2 | `/owner/equipment` | My Equipment Fleet | `MyMachines.jsx` | `features/equipment` | `GET /equipment/owner/me` |
| 3 | `/owner/equipment/new` | Add Equipment Listing | `AddMachine.jsx` | `features/equipment` | `POST /equipment`, `GET /categories` |
| 4 | `/owner/equipment/:id/edit` | Edit Equipment & Specs | `EditMachine.jsx` | `features/equipment` | `GET /equipment/{id}`, `PATCH /equipment/{id}` |
| 5 | `/owner/equipment/:id/images` | Equipment Images Manager | *New (split from `AddMachine.jsx`)* | `features/equipment` | `POST /equipment/{id}/images/upload-url`, `PATCH /equipment/{id}/images/{imgId}/primary` |
| 6 | `/owner/equipment/:id/availability` | Availability Calendar & Blocks | *New* | `features/equipment` | `GET/POST/DELETE /availability/equipment/{id}/blocks` |
| 7 | `/owner/bookings/requests` | Incoming Booking Requests | *New (split from `OwnerDashboard.jsx`)* | `features/bookings` | `GET /bookings?scope=owner&status=PENDING` |
| 8 | `/owner/bookings/active` | Active Rentals & Handover | *New* | `features/bookings` | `GET /bookings?scope=owner&status=ACTIVE`, `POST /bookings/{id}/start`, `POST /bookings/{id}/complete` |
| 9 | `/owner/bookings/history` | Completed & Cancelled Rentals | *New* | `features/bookings` | `GET /bookings?scope=owner&status=COMPLETED,CANCELLED` |
| 10 | `/owner/bookings/:id` | Owner Booking Detail | *New* | `features/bookings` | `GET /bookings/{id}`, `POST /bookings/{id}/confirm` |
| 11 | `/owner/earnings` | Earnings & Ledger Overview | `Owner/Earnings.jsx` | `features/payments` | `GET /bookings/analytics/owner`, `GET /payments?scope=owner` |
| 12 | `/owner/payouts` | Payouts & Refunds Impact | *New* | `features/payments` | `GET /payments/payouts`, `GET /refunds?scope=owner` |
| 13 | `/owner/pricing-guide` | Rate & Cost Guidance | `PricePredictor.jsx` *(retired ML replaced)* | `features/intelligence` | `POST /intelligence/quote-preview`, `GET /agriculture/regional-rates` |
| 14 | `/owner/analytics` | Fleet Utilization Analytics | `Owner/Analytics.jsx` | `features/equipment` | `GET /bookings/analytics/owner` |
| 15 | `/owner/messages` | Renter & Support Messages | `ChatSupport.jsx` | `features/messaging` | `GET /messaging/conversations`, `WS /api/v1/ws` |
| 16 | `/owner/notifications` | Owner Notifications | *New* | `features/notifications` | `GET /notifications`, `PATCH /notifications/{id}/read` |
| 17 | `/owner/reviews` | Reviews Received | *New* | `features/reviews` | `GET /reviews?owner=me` |
| 18 | `/owner/kyc-profile` | KYC Documents, Disputes & Profile | `Profile.jsx` *(KYC new)* | `features/auth`, `features/disputes` | `GET/PATCH /users/me`, `POST /users/me/documents`, `GET/POST /disputes` |

*(Legacy `/owner-dashboard`, `/my-machines`, `/add-machine`, `/edit-machine/:id`, `/earnings`, and `/analytics` redirect to `/owner/*` during transition.)*

---

### 7.3 Admin & Support Portal Views (15 Views — `/admin/*`)

All 15 Admin views are **new** (zero admin views existed in the legacy prototype) and require `Admin` (or `Support` where noted) via `<ProtectedRoute allowedRoles={["Admin", "Support"]} />`:

| # | Target Route | View Name | Target Feature Slice | Primary `/api/v1` Endpoints |
| :---: | :--- | :--- | :--- | :--- |
| 1 | `/admin/dashboard` | Executive Platform Dashboard | `features/admin` | `GET /admin/analytics/overview` |
| 2 | `/admin/users` | User & Role Management | `features/admin` | `GET /admin/users`, `PATCH /admin/users/{id}/lock`, `PATCH /admin/users/{id}/roles` |
| 3 | `/admin/kyc` | Owner Verification (KYC) Queue | `features/admin` | `GET /admin/kyc-documents`, `POST /admin/kyc-documents/{id}/review` |
| 4 | `/admin/equipment` | Equipment Listing Moderation | `features/admin` | `GET /admin/equipment`, `PATCH /admin/equipment/{id}/status` |
| 5 | `/admin/categories` | Equipment Categories Taxonomy | `features/admin` | `GET/POST/PATCH /categories` |
| 6 | `/admin/agriculture` | Crops, Operations & Regional Rules | `features/admin`, `features/intelligence` | `GET/POST/PATCH /agriculture/{crops,operations,mappings}` |
| 7 | `/admin/bookings` | Global Bookings Monitor | `features/admin` | `GET /admin/bookings` |
| 8 | `/admin/payments` | Payments & Razorpay Webhooks | `features/admin`, `features/payments` | `GET /admin/payments`, `GET /admin/payment-webhooks` |
| 9 | `/admin/refunds` | Refunds & Adjustments Queue | `features/admin`, `features/payments` | `GET /admin/refunds`, `POST /refunds/{id}/process` |
| 10 | `/admin/disputes` | Dispute Resolution Center | `features/disputes` | `GET /admin/disputes`, `POST /disputes/{id}/resolve` |
| 11 | `/admin/reviews` | Reviews Moderation | `features/reviews` | `GET /admin/reviews`, `PATCH /admin/reviews/{id}/moderate` |
| 12 | `/admin/intelligence-health` | Weather, Gemini & Voice Health | `features/admin`, `features/intelligence` | `GET /api/v1/health/db`, `GET /admin/intelligence/status` |
| 13 | `/admin/audit-logs` | Immutable Audit Log Viewer | `features/admin` | `GET /admin/audit-logs` (`core.AuditLogs`) |
| 14 | `/admin/support` | Support Conversations & Tickets | `features/messaging` | `GET /messaging/conversations?scope=support`, `WS /api/v1/ws` |
| 15 | `/admin/reports` | Platform & Tax Reports | `features/admin` | `GET /admin/reports/export` |
