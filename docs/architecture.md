# AgriRent System Architecture

## 1. Executive Summary

AgriRent is an agricultural equipment rental marketplace connecting farmers (`Farmer`), equipment providers (`EquipmentOwner`), and platform operators (`Admin`, `Support`) across India, with specialized agricultural context for Karnataka, Tamil Nadu, and Kerala.

This document defines the target production architecture and documents the audit findings from the legacy prototype codebase so all engineering streams build against a single, verified blueprint.

### Related Architecture Specifications

| Document | Owner | Scope |
| :--- | :--- | :--- |
| `docs/architecture.md` | Architect | System topology, legacy audit, backend/frontend/adapter architecture |
| `docs/git-workflow.md` | Architect | Branch model, PR rules, commit standards, legacy cleanup branch plan |
| `docs/development-roadmap.md` | Architect | Phases 1–19 implementation plan and 9-agent coordination plan |
| `docs/database-schema-reference.md` | DB Engineer | Verified 30-table `AgriRentDB` schema across 8 SQL Server schemas |
| `docs/database-integration.md` | DB Engineer | SQL Server TCP/IP setup, Prisma `db pull`, concurrency & locking |
| `docs/sql/add-auth-token-tables.sql` | DB Engineer | Non-destructive DDL for `auth.EmailVerificationTokens` & `auth.PasswordResetTokens` |
| `docs/api-conventions.md` | Backend & Security | `/api/v1` routes across 18 modules, envelopes, pagination, Zod errors |
| `docs/authentication.md` | Backend & Security | JWT + refresh token family rotation, lockout, RBAC, email/reset flows |
| `docs/security.md` | Backend & Security | Rate limiting, CORS/Helmet, HMAC webhooks, ownership & `core.AuditLogs` |
| `docs/intelligent-system-architecture.md` | Intelligence Engineer | Rule-based recommendations, deterministic pricing, KA/TN/KL, weather, Gemini NL/assistant, voice |

---

## 2. Legacy Prototype Audit Findings

An inspection of the initial repository (`ee184816`) identified structural mismatches, security gaps, and non-production ML prototypes that must be replaced rather than patched incrementally:

| Area | Observed Legacy State | Key Findings | Target Resolution |
| :--- | :--- | :--- | :--- |
| **Backend Runtime & DB** | `Backend/server.js`, `Backend/package.json`, `Backend/config/db.js`, `Backend/db_init.sql` | `Backend/package.json` declares `"AgriRent backend (Express + MySQL + Python ML)"` with `mysql2` and ships a MySQL DDL file (`Backend/db_init.sql`), yet `Backend/config/db.js` actually connects to MongoDB via `mongoose` (`MONGO_URL`). | Replace with Node.js + Express + TypeScript backed by SQL Server `AgriRentDB` (`THEJAS\SQLEXPRESS`) via Prisma ORM (`sqlserver` + `multiSchema`). |
| **Authentication & Authz** | `Backend/middleware/authMiddleware.js`, `Backend/controllers/authController.js` | `authMiddleware.js` imports `jsonwebtoken` and `User` but **only checks whether a `Bearer` token string exists** (`if (!token) return 401; next();`) without calling `jwt.verify()`. `authController.js` falls back to `process.env.JWT_SECRET \|\| "secret"` with a 7-day static token and no refresh rotation or RBAC. | Implement verified short-lived JWT access tokens, `httpOnly` refresh token rotation (`auth.RefreshTokens`), lockout enforcement, and DB-backed RBAC (`Farmer`, `EquipmentOwner`, `Admin`, `Support`). |
| **Frontend Stack** | `frontend/package.json`, `frontend/src/App.js`, `frontend/src/pages/*`, `frontend/src/Owner/*`, `frontend/src/Renter/*` | Create React App (`react-scripts` 5.0.1) with React 19.2.0, `react-router-dom` 7.9.5, Tailwind 3.4.1, and `lucide-react` 0.553.0, using untyped `.js`/`.jsx` files and per-page CSS files (`frontend/src/css/`). | Upgrade `frontend/` in-place to Vite + React 19 + TypeScript + React Router v7 + Tailwind CSS + shadcn/ui + Lucide React. |
| **Client-Side Secrets / Weather** | `frontend/src/api/weatherApi.js` | Calls `https://api.openweathermap.org/data/2.5/weather` directly from the browser using `REACT_APP_OPENWEATHER_KEY`, exposing the API key and lacking forecast/caching. | Move OpenWeatherMap calls behind `/api/v1/weather` on the backend with server-side caching and source/timestamp attribution. |
| **Legacy ML & Pricing** | `agrirent_ml/api.py`, `frontend/back/api.py`, `Backend/controllers/priceController.js`, `frontend/src/api/cropLogic.js`, `frontend/back/data/rentals_raw_150k.csv` | `agrirent_ml/api.py` runs hardcoded seasonal/multiplier pricing formulas while returning fabricated `"High"`/`"Medium"`/`"Low"` confidence labels. `frontend/back/` contains standalone Python scripts and 150k synthetic CSVs. `frontend/src/api/cropLogic.js` hardcodes 6 crops in browser JS. | Retire `agrirent_ml/` and `frontend/back/` in a dedicated post-Phase 1 cleanup branch. Consolidate deterministic pricing, rule-based recommendations, and KA/TN/KL crop intelligence into Express TypeScript services using `AgriRentDB` (`agri.*`). |
| **Uploads & Socket.IO** | `Backend/server.js`, `Backend/uploads/` | `server.js` serves local `uploads/` directly and accepts unauthenticated Socket.IO `join-room` / `chat:message` events. | Authenticate Socket.IO handshakes with JWT, enforce participant checks via `communication.Conversations`, and abstract file storage behind an AWS S3 adapter with local-dev fallback. |

---

## 3. Target System Architecture

### 3.1 High-Level Component Diagram

```mermaid
flowchart LR
    Client["Web Client<br/>Vite + React 19 + TypeScript<br/>Tailwind + shadcn/ui"]
    API["Express API Server (TypeScript)<br/>/api/v1 REST + Zod + RBAC<br/>+ Authenticated Socket.IO"]
    DB[("SQL Server: AgriRentDB<br/>THEJAS\\SQLEXPRESS<br/>30 Tables / 8 Schemas")]
    VoiceSvc["Optional Voice Bridge<br/>Python FastAPI (Phase 16)<br/>Offline STT/TTS only if needed"]

    subgraph Adapters["Server-Side External Service Adapters (with Local-Dev Fallbacks)"]
        S3["Object Storage Adapter<br/>AWS S3 / Local FS"]
        RZP["Payment Gateway Adapter<br/>Razorpay / Dev Mock"]
        OWM["Weather Adapter<br/>OpenWeatherMap / Fallback"]
        GEM["LLM Adapter<br/>Google Gemini API / Dev Stub"]
        STT["Voice STT/TTS Adapter<br/>Cloud / Web Speech / FastAPI"]
    end

    Client <-->|"HTTPS JSON (/api/v1) + WSS"| API
    API <-->|"Prisma ORM (sqlserver + multiSchema)"| DB
    API --> S3
    API --> RZP
    API --> OWM
    API --> GEM
    API --> STT
    STT -.->|"Optional local audio bridge"| VoiceSvc
```

### 3.2 Core Architectural Principles

1. **Single Source of Truth Database (`AgriRentDB`)**: The existing SQL Server database on `THEJAS\SQLEXPRESS` is authoritative. Prisma connects using `provider = "sqlserver"` and `previewFeatures = ["multiSchema"]`. Schema updates flow via `prisma db pull` introspection only—`prisma db push` and `prisma migrate` are strictly prohibited to protect constraints, filtered unique indexes, and seeded reference data.
2. **Modular Layered Monolith**: The Express TypeScript backend is organized into 18 domain modules, each following strict separation of concerns (`routes -> controllers -> services -> repositories`) with Zod schemas at the API boundary.
3. **Server-Side Intelligence & Security**: All external API keys (OpenWeatherMap, Google Gemini, Razorpay, AWS S3) remain strictly server-side. No LLM generates raw SQL; NL search translates natural language into Zod-validated filter objects executed via parameterized Prisma queries.
4. **Adapter-Driven External Dependencies**: Because live third-party credentials and AWS infrastructure are deferred during initial development, every external integration implements a clean TypeScript interface with a deterministic local-dev fallback adapter.
5. **Explainable & Deterministic Economics**: Owner-configured `RentalPricePerDay`, `SecurityDeposit`, duration, `booking.BookingCharges`, and verified tax config drive all pricing calculations—no black-box ML pricing or fabricated confidence scores.

---

## 4. Database Architecture (`AgriRentDB`)

`AgriRentDB` contains **30 tables across 8 schemas** (`317` columns, `49` foreign keys, `77` CHECK constraints) on SQL Server (`THEJAS\SQLEXPRESS`, Windows Authentication).

| Schema | Tables | Purpose & Key Entities |
| :--- | :--- | :--- |
| **`auth`** | `Users`, `Roles`, `UserRoles`, `RefreshTokens` *(+ pending `EmailVerificationTokens`, `PasswordResetTokens` via `docs/sql/add-auth-token-tables.sql`)* | Identity, bcrypt/argon2 password hashes, lockout state, RBAC roles (`Farmer`, `EquipmentOwner`, `Admin`, `Support`), token family rotation. |
| **`core`** | `States` (36 seeded), `Districts` (233 seeded), `Addresses`, `AuditLogs`, `SystemSettings` | Geographic hierarchy, user/equipment addresses, immutable security/mutation audit trail, platform configuration. |
| **`market`** | `EquipmentCategories` (17 seeded), `Equipment`, `EquipmentImages`, `EquipmentSpecifications`, `EquipmentAvailabilityBlocks`, `OwnerProfiles`, `OwnerDocuments` | Equipment catalog, primary-image filtered index (`UX_EquipmentImages_Primary`), specs, calendar blocks, KYC/owner verification. |
| **`agri`** | `Crops` (17 seeded), `CropOperations` (138 seeded), `OperationEquipmentCategories` (341 seeded), `SeasonalRecommendations` *(or context mappings)* | Curated crop-operation-equipment taxonomy powering explainable equipment recommendations and KA/TN/KL seasonal guidance. |
| **`booking`** | `Bookings`, `BookingStatusHistory`, `BookingCharges`, `BookingCancellations` | Rental lifecycle, itemized charges, cancellation records, and `UPDLOCK, HOLDLOCK` transactional booking conflict prevention. |
| **`billing`** | `PaymentTransactions`, `PaymentWebhookEvents`, `Refunds`, `OwnerPayouts` | Razorpay order/payment tracking, webhook idempotency (`UX_PaymentTransactions_ProviderTransaction`), refunds, owner disbursements. |
| **`communication`** | `Conversations`, `Messages`, `Notifications` | Real-time buyer/owner/support threads and multi-channel notification records. |
| **`engagement`** | `Reviews`, `Disputes`, `DisputeEvidence`, `SavedEquipment` *(or favorites/reports)* | Verified renter reviews, structured dispute workflows, evidence attachments, and saved listings. |

> [!IMPORTANT]
> Exact column names, data types, constraints, and `rowversion` concurrency rules for all 30 tables are verified directly against `sys.*` catalogs in [`docs/database-schema-reference.md`](file:///docs/database-schema-reference.md) and [`docs/database-integration.md`](file:///docs/database-integration.md).

---

## 5. Backend Architecture (Node.js + Express + TypeScript)

### 5.1 Layered Module Pattern

The backend exposes versioned REST endpoints under `/api/v1/*` alongside an authenticated Socket.IO server sharing the HTTP listener. Every domain module adheres to the following directory structure:

```text
backend/
├── prisma/
│   └── schema.prisma            # Generated strictly via `prisma db pull`
├── src/
│   ├── config/                  # Env validation (Zod), Prisma client, logger, CORS
│   ├── adapters/                # Storage (S3/local), Payment (Razorpay/mock), Weather, Gemini, Voice
│   ├── middleware/              # auth (JWT verify), rbac, validate (Zod), rateLimit, audit, errorHandler
│   ├── sockets/                 # Socket.IO auth handshake, room authorization, event handlers
│   ├── types/                   # Shared Express Request extensions, pagination, API envelopes
│   ├── utils/                   # Crypto hashing, date ranges, decimal money math, error classes
│   └── modules/
│       └── <module>/
│           ├── <module>.routes.ts
│           ├── <module>.controller.ts
│           ├── <module>.service.ts
│           ├── <module>.repository.ts
│           └── <module>.validator.ts
├── app.ts
└── server.ts
```

### 5.2 The 18 Backend Modules

| # | Module | Primary Schemas | Responsibilities |
| :--- | :--- | :--- | :--- |
| 1 | `auth` | `auth` | Registration, login, JWT access tokens, refresh token rotation (`TokenFamilyId`), lockout, email verification & password reset. |
| 2 | `users` | `auth`, `core` | Current user profile, saved addresses (`core.Addresses`), owner onboarding/KYC documents (`market.OwnerProfiles`, `market.OwnerDocuments`). |
| 3 | `equipment` | `market`, `core` | CRUD for equipment listings, specifications, images (S3/local), public search & filtering, owner ownership checks. |
| 4 | `categories` | `market` | Read/admin management of the 17 `market.EquipmentCategories` and category metadata. |
| 5 | `availability` | `market`, `booking` | Owner maintenance/unavailable blocks (`market.EquipmentAvailabilityBlocks`) and calendar conflict checks. |
| 6 | `bookings` | `booking`, `market` | Booking quote, transactional creation (`UPDLOCK, HOLDLOCK`), status state machine, history, cancellations. |
| 7 | `payments` | `billing`, `booking` | Razorpay order creation, client payment verification, HMAC webhook ingestion (`billing.PaymentWebhookEvents`), payouts. |
| 8 | `refunds` | `billing`, `booking` | Cancellation/dispute refund calculation, initiation, status tracking (`billing.Refunds`). |
| 9 | `intelligence` | `agri`, `market`, `booking` | 10-step explainable equipment recommendation engine and deterministic rental price breakdown service. |
| 10 | `agriculture` | `agri`, `core` | Crops (17), crop operations (138), category mappings (341), and KA/TN/KL regional seasonal context. |
| 11 | `weather` | `core` | Server-side OpenWeatherMap integration, pincode/district weather & forecast caching, agricultural scheduling advisories. |
| 12 | `assistant` | `agri`, `market`, `booking` | Server-side Google Gemini tool-calling assistant with strict Zod tool validation and factual/contextual grounding. |
| 13 | `voice` | `agri`, `market` | Multilingual STT -> intent -> response -> TTS pipeline supporting `kn`, `ta`, `ml`, `en` (with optional FastAPI bridge if offline STT/TTS is needed). |
| 14 | `messaging` | `communication` | Participant-authorized conversation threads (`Conversations`, `Messages`) + Socket.IO real-time delivery. |
| 15 | `notifications` | `communication` | Persistent in-app notifications, read/unread state, and Socket.IO push events. |
| 16 | `reviews` | `engagement`, `booking` | Verified post-booking equipment & owner ratings/reviews (`engagement.Reviews`). |
| 17 | `disputes` | `engagement`, `booking` | Dispute filing, evidence upload, admin/support investigation, and resolution (`engagement.Disputes`). |
| 18 | `admin` | All schemas | User/owner verification, listing moderation, platform analytics, `core.SystemSettings`, and `core.AuditLogs` viewer. |

### 5.3 Real-Time Socket.IO Architecture

- **Handshake Authentication**: Clients pass the JWT access token in `socket.handshake.auth.token`; unauthenticated connections are rejected before joining any namespace or room.
- **Room Authorization**: Joining `conversation:<conversationId>` verifies membership in `communication.Conversations` against `req.user.userId` (or `Admin`/`Support` role). Joining `user:<userId>` delivers personal `notification:new` and booking status events.
- **Persistence First**: Messages are validated with Zod and persisted to `communication.Messages` before being emitted to room subscribers.

---

## 6. Frontend Architecture (Vite + React 19 + TypeScript)

### 6.1 Stack & In-Place Upgrade Strategy

The existing `frontend/` workspace (CRA `react-scripts` 5.0.1) is upgraded **in-place** to preserve the folder continuity while modernizing tooling and type safety:

- **Build Tool**: Vite + `@vitejs/plugin-react` (replacing `react-scripts`).
- **Core UI**: React 19, TypeScript (`strict: true`), React Router v7 (`react-router-dom`), Tailwind CSS, **shadcn/ui** (Radix primitives), and **Lucide React**.
- **Server State & Forms**: TanStack Query (API caching/invalidation), React Hook Form + Zod (matching backend DTO schemas), Socket.IO Client (`socket.io-client`).
- **Styling**: Design tokens in `src/styles/tokens.css` + Tailwind theme configuration, replacing legacy per-page `.css` files (`frontend/src/css/*`).

### 6.2 Page Inventory & Route Architecture (64 Views)

| Portal | Scope & Route Prefix | Page Count & Coverage |
| :--- | :--- | :--- |
| **Public & Auth** | `/`, `/equipment`, `/login`, `/register`, `/verify-email`, `/reset-password` | **13-section Public Landing Page** (hero, search bar, crop/operation finder, featured categories, KA/TN/KL seasonal highlights, how-it-works, owner value prop, pricing transparency, weather advisory preview, AI assistant/voice preview, testimonials, FAQ, footer) + public marketplace browse/detail + auth flows. |
| **Farmer Portal** | `/farmer/*` | **18 Farmer pages**: Dashboard, Browse/NL Search, Equipment Detail, Crop-Operation Recommender, Price & Quote Calculator, Booking Checkout, My Bookings, Booking Detail/Tracking, Payments & Invoices, Refunds, Saved Equipment, Weather & Crop Advisory, AI Assistant, Voice Assistant (`kn`/`ta`/`ml`/`en`), Messages, Notifications, Reviews, Disputes & Profile/Addresses. |
| **Owner Portal** | `/owner/*` | **18 Owner pages**: Dashboard, Fleet List, Add Equipment, Edit Equipment, Availability Calendar & Blocks, Equipment Images & Specs, Incoming Booking Requests, Active Rentals, Completed Rentals, Earnings Overview, Payouts, Price Intelligence Guidance, Owner Analytics, Messages, Notifications, Reviews Received, Disputes, KYC/Documents & Profile. |
| **Admin & Support Portal** | `/admin/*` | **15 Admin pages**: Executive Dashboard, User Management, Owner Verification Queue, Equipment Moderation, Categories & Agri Taxonomy, Bookings Monitor, Payments & Webhooks, Refunds & Payouts, Dispute Resolution Center, Reviews Moderation, Weather/Intelligence Health, Audit Logs (`core.AuditLogs`), System Settings (`core.SystemSettings`), Support Tickets/Messages, Platform Reports. |

### 6.3 Role-Based Route Guards

Routes are wrapped in `<ProtectedRoute allowedRoles={[...]} />` backed by verified `/api/v1/auth/me` session hydration. Role enforcement in React Router is purely UX convenience; authoritative RBAC is enforced on every `/api/v1/*` endpoint.

---

## 7. External Service Adapter Architecture

All third-party integrations are defined as TypeScript interfaces in `backend/src/adapters/` and selected via environment configuration so local development and automated tests run cleanly without live keys:

| Adapter Interface | Production Provider | Local-Dev Fallback Adapter | Key Guardrails |
| :--- | :--- | :--- | :--- |
| `StorageAdapter` | AWS S3 (presigned PUT/GET URLs) | Local disk storage (`/uploads` served via signed/validated route) | Strict MIME allowlist, file size limits, DB metadata in `market.EquipmentImages` / `OwnerDocuments`. |
| `PaymentAdapter` | Razorpay Orders, Refunds & HMAC Webhooks | Deterministic local-dev simulator (`rzp_dev_*` mock orders & signed test webhooks) | Idempotency via `billing.PaymentWebhookEvents` and `UX_PaymentTransactions_ProviderTransaction`. |
| `WeatherAdapter` | OpenWeatherMap Current + 5-day Forecast API | Cached/static regional sample provider with `source: "dev-fallback"` | Server-side only; always returns `fetchedAt` timestamp and `source` attribution. |
| `LlmAdapter` | Google Gemini API (structured JSON + tool calling) | Deterministic rule-based parser / canned response stub | Strict Zod validation on structured filter extraction & tool arguments; no raw SQL generation. |
| `VoiceAdapter` | Cloud STT/TTS (Google/Sarvam) or optional Python FastAPI offline bridge | Web Speech API client fallback + server-side text intent passthrough | Supports `kn`, `ta`, `ml`, `en`; explicitly reports degraded/unsupported audio modes. |

---

## 8. Intelligence & Agri-Context Boundary

Intelligence capabilities are consolidated in the Express TypeScript backend (`intelligence`, `agriculture`, `weather`, `assistant`, `voice` modules) rather than maintaining `agrirent_ml/` or `frontend/back/`:

- **Rule-Based Recommendations**: 10-step explainable pipeline joining `agri.Crops` (17), `agri.CropOperations` (138), and `agri.OperationEquipmentCategories` (341) with live `market.Equipment` availability, location, and farmer budget.
- **Deterministic Pricing**: Exact calculation from owner `RentalPricePerDay`, duration, `SecurityDeposit`, `booking.BookingCharges`, and verified tax settings—never modifying owner rates or fabricating confidence scores.
- **Regional Context (KA/TN/KL)**: Explicit crop/season knowledge with transparent disclosure when district-level data is absent.
- **Optional Python FastAPI Service**: Excluded from Phase 1–15; introduced in Phase 16 **only** if offline multilingual STT/TTS processing cannot run natively in Node.js or via cloud/browser APIs.

Detailed specifications are maintained in [`docs/intelligent-system-architecture.md`](file:///docs/intelligent-system-architecture.md).

---

## 9. Cross-Cutting Concerns

- **Error Handling & Observability**: Structured JSON logging (correlation IDs per request), centralized Express error middleware mapping Zod validation errors (`400`/`422`), auth failures (`401`/`403`), concurrency conflicts (`409`), and unhandled faults (`500`).
- **Concurrency & Idempotency**:
  - Booking creation locks equipment rows using SQL Server `WITH (UPDLOCK, HOLDLOCK)` inside Prisma `$transaction`.
  - Equipment/user updates check `RowVersion` (`rowversion`/`timestamp`) to prevent lost updates.
  - Payment and booking creation endpoints support `Idempotency-Key` headers.
- **Auditability**: Security events (`LOGIN`, `LOGOUT`, `SECURITY`) and critical mutations (`INSERT`, `UPDATE`, `DELETE`) write structured before/after JSON snapshots to `core.AuditLogs`.
