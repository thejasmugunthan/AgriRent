# AgriRent System Architecture

## 1. Executive Summary

AgriRent is an agricultural equipment rental marketplace connecting farmers (`Farmer`), equipment owners (`EquipmentOwner`), and platform operators (`Admin`, `Support`) across India, with specialized agricultural context for **Karnataka**, **Tamil Nadu**, and **Kerala** and multilingual voice support (`kn`, `ta`, `ml`, `en`).

This document defines the target **three-folder architecture** (`backend/`, `frontend/`, `intelligence/`) built on **Python FastAPI + SQLAlchemy 2.x + React 19 + TypeScript** and the **progressive coexistence model** that replaces the legacy Node.js/Express + MongoDB prototype (`backend/server.js`) and retired ML prototypes (`agrirent_ml/`, `frontend/back/`) without breaking active routes during migration.

### Related Architecture Specifications

| Document | Owner | Scope |
| :--- | :--- | :--- |
| `docs/architecture.md` | Architect (`@docs-arch`) | Three-folder topology (`backend/`, `frontend/`, `intelligence/`), Express coexistence, WebSockets, adapters |
| `docs/migration-plan.md` | Architect (`@docs-arch`) | Phase 1 audit report, Express-to-FastAPI mapping, 20-phase roadmap, swarm plan, risks |
| `docs/frontend-architecture.md` | Architect (`@docs-arch`) | Target `frontend/src/` structure, Vite proxy split, TanStack Query, HTTP/WS clients, 50-view migration map |
| `docs/database-schema-reference.md` | DB Engineer (`@docs-db`) | Verified 30-table `AgriRentDB` schema across 8 schemas + SQLAlchemy 2.x model-to-table map |
| `docs/database-integration.md` | DB Engineer (`@docs-db`) | `THEJAS\SQLEXPRESS` ODBC setup, SQLAlchemy `>=2.0.36` + `pyodbc`, pooling, `rowversion`, `UPDLOCK, HOLDLOCK` |
| `docs/sql/add-auth-token-tables.sql` | DB Engineer (`@docs-db`) | Non-destructive DDL for pending `auth.EmailVerificationTokens` & `auth.PasswordResetTokens` |
| `docs/api-contracts.md` | API & Security (`@docs-api-sec`) | `/api/v1` REST + `/api/v1/ws` contracts, Pydantic v2 envelopes, 422 errors, OpenAPI -> TypeScript |
| `docs/authentication.md` | API & Security (`@docs-api-sec`) | `pwdlib` (Argon2id/bcrypt), JWT access tokens, `httpOnly` refresh rotation, lockout, RBAC |
| `docs/security.md` | API & Security (`@docs-api-sec`) | CORS, rate limits, security headers, SQLi/IDOR protection, uploads, HMAC webhooks, `core.AuditLogs` |
| `docs/intelligent-system.md` | Intelligence & Ops (`@docs-intel-ops`) | Dedicated `intelligence/` (`:8001`) + `backend/` intelligence gateway (recommendations, pricing, KA/TN/KL, weather, NL search, assistant, voice) |
| `docs/testing.md` | Intelligence & Ops (`@docs-intel-ops`) | Pytest + `httpx` + `pytest-asyncio` + rolled-back `AgriRentDB` tests (`backend/tests/`, `intelligence/tests/`) + Vitest/Playwright strategy |
| `docs/deployment.md` | Intelligence & Ops (`@docs-intel-ops`) | `backend/`, `intelligence/`, and `frontend/` Dockerfiles, Compose, `.env` contracts, CI/CD, health probes, AWS topology |
| `docs/git-workflow.md` | Coordinator / Architect | Branch model (`main`, `develop`, `develop001`, `feature/*`), PR rules, commit standards |

---

## 2. Target System Topology & Coexistence Model

During migration, the Vite development server (`frontend/vite.config.ts` on `:3000`) splits API traffic between the new Python FastAPI backend (`:8000`) and the legacy Express server (`:5000`) until every module achieves verified parity:

```mermaid
flowchart LR
    Browser["Web Client (:3000)<br/>Vite 8 + React 19 + TypeScript<br/>Tailwind + TanStack Query v5"]

    subgraph Proxy["Vite Dev Proxy / Production Reverse Proxy"]
        P1["/api/v1/* & /api/v1/ws"]
        P2["/api/* & /uploads/* (Legacy)"]
    end

    FastAPI["Python FastAPI Backend (:8000)<br/>backend/app/main.py<br/>Pydantic v2 + Native WebSockets"]
    Intel["Intelligence Microservice (:8001)<br/>intelligence/app/main.py<br/>Engines + Read-Only AgriRentDB"]
    Express["Legacy Express Server (:5000)<br/>backend/server.js (Coexistence Only)<br/>Retires after full parity"]

    SQLDB[("SQL Server: AgriRentDB<br/>THEJAS\\SQLEXPRESS<br/>30 Tables / 8 Schemas")]
    MongoDB[("Legacy MongoDB<br/>Retired at Cutover")]

    subgraph Adapters["Server-Side External Service Adapters (Local-Dev Fallbacks Included)"]
        S3["Storage Adapter<br/>AWS S3 / Local FS"]
        RZP["Payment Adapter<br/>Razorpay / Dev Simulator"]
        OWM["Weather Adapter<br/>OpenWeatherMap / Fallback"]
        GEM["LLM Adapter<br/>Google Gemini / Deterministic Stub"]
        VOICE["Voice Adapter<br/>STT/TTS (kn, ta, ml, en)"]
    end

    Browser --> Proxy
    P1 -->|"REST JSON + WSS"| FastAPI
    P2 -.->|"Unmigrated legacy routes only"| Express
    FastAPI <-->|"httpx internal REST (:8001)"| Intel
    FastAPI <-->|"SQLAlchemy >=2.0.36 + pyodbc (R/W)"| SQLDB
    Intel -->|"SQLAlchemy + pyodbc (Read-Only)"| SQLDB
    Express -.->|"Mongoose (Legacy)"| MongoDB
    FastAPI --> S3
    FastAPI --> RZP
    FastAPI --> OWM
    FastAPI --> GEM
    FastAPI --> VOICE
```

### Core Architectural Principles

1. **Authoritative Database (`AgriRentDB`)**: The existing SQL Server database on `THEJAS\SQLEXPRESS` (**30 tables across 8 schemas**) is the single source of truth. SQLAlchemy 2.x maps explicitly to existing tables and columns. **Never** call `Base.metadata.create_all()`, rename columns, or run destructive migrations against `AgriRentDB`.
2. **Three-Folder Architecture & Progressive Coexistence (`backend/`, `frontend/`, `intelligence/`)**:
   - `backend/` houses the primary Python FastAPI API (`backend/app/`, `:8000`, `backend/.venv`) alongside legacy `backend/server.js` (`:5000`) during progressive migration. Legacy Express routes (`/api/auth`, `/api/machines`, `/api/rentals`, `/api/chat`, `/api/price`, `/api/upload`) are retired only after every target module reaches verified `/api/v1` parity.
   - `frontend/` houses the Vite + React 19 + TypeScript + TanStack Query client (`:3000`), routing `/api/v1` and `/api/v1/ws` to `backend/` (`:8000`).
   - `intelligence/` houses the dedicated Python FastAPI intelligence microservice (`intelligence/app/`, `:8001`, `intelligence/.venv`) replacing retired `agrirent_ml/` and `frontend/back/`. `backend/` calls `intelligence/` internally over `httpx`, and `intelligence/` reads `AgriRentDB` read-only via SQLAlchemy + `pyodbc`.
3. **Strict Layer Separation**: FastAPI routers (`api/v1` or module routers) handle HTTP/WebSocket transport and Pydantic v2 validation; services enforce business rules, ownership, transactions, and external/intelligence adapter calls; repositories encapsulate SQLAlchemy 2.x queries and SQL Server locking primitives.
4. **Server-Side Secrets & Intelligence**: External keys (OpenWeatherMap, Google Gemini, Razorpay, AWS S3) never enter the browser bundle. No LLM generates raw SQL; Natural Language Search extracts a strict Pydantic v2 filter object translated into parameterized SQLAlchemy queries.
5. **Deterministic Pricing & Explainable Recommendations**: Owner-configured `RentalPricePerDay`, duration, `SecurityDeposit`, `booking.BookingCharges`, and configured tax rules determine all pricing—implemented inside `intelligence/` and `backend/`, replacing the retired `agrirent_ml/` and `frontend/back/` heuristic/synthetic ML models.

---

## 3. Python FastAPI Backend (`backend/app/`) & Intelligence Service (`intelligence/app/`)

### 3.1 Target `backend/` Directory Layout

The core backend lives inside `backend/app/` with its own isolated virtual environment (`backend/.venv`) running `fastapi`, `uvicorn[standard]`, `sqlalchemy>=2.0.36`, `pyodbc>=5.3.0`, `pydantic-settings`, `pwdlib`, `python-jose`, and `httpx`:

```text
backend/
├── .venv/                         # Isolated Python runtime (fastapi, sqlalchemy, pyodbc, httpx)
├── requirements.txt               # Pinned runtime dependencies
├── requirements-dev.txt           # Pytest & developer dependencies
├── pytest.ini                     # Pytest configuration
├── Dockerfile                     # Production Uvicorn/FastAPI container (:8000)
├── app/
│   ├── main.py                    # FastAPI app factory, lifespan, middleware, router mounting
│   ├── core/
│   │   ├── config.py              # pydantic-settings typed configuration & INTELLIGENCE_SERVICE_URL
│   │   ├── database.py            # SQLAlchemy 2.x Engine (QueuePool, pyodbc), SessionLocal, Base
│   │   ├── logging.py             # Structured JSON logging + X-Request-Id contextvar
│   │   ├── security.py            # Argon2id/bcrypt pwdlib context, JWT encode/decode, HMAC helpers
│   │   └── exceptions.py          # Domain exceptions -> standardized JSON error responses
│   ├── api/
│   │   └── v1/
│   │       ├── api.py             # Aggregates /api/v1 endpoint routers
│   │       └── endpoints/
│   │           └── health.py      # GET /api/v1/health & GET /api/v1/health/db
│   ├── dependencies/
│   │   ├── auth.py                # get_current_user, require_roles(...), optional_current_user
│   │   ├── db.py                  # get_db() session generator with rollback on exception
│   │   └── pagination.py          # Shared page/page_size query dependency & sort validation
│   ├── middleware/
│   │   ├── request_context.py     # X-Request-Id / X-Correlation-Id propagation
│   │   ├── security_headers.py    # HSTS, X-Content-Type-Options, X-Frame-Options, Referrer-Policy
│   │   ├── rate_limit.py          # Endpoint-tiered rate limiting (auth, search, webhooks, LLM)
│   │   └── audit.py               # Request metadata capture for core.AuditLogs
│   ├── models/                    # SQLAlchemy 2.x Declarative ORM mapped to AgriRentDB [schema].[Table]
│   │   ├── auth.py                # auth.Users, auth.Roles, auth.UserRoles, auth.RefreshTokens
│   │   ├── core.py                # core.States, core.Districts, core.Addresses, core.AuditLogs
│   │   ├── market.py              # market.{EquipmentCategories,Equipment,EquipmentImages,EquipmentAvailabilityBlocks,OwnerDocuments}
│   │   ├── agri.py                # agri.{Crops,CropOperations,OperationEquipmentCategories}
│   │   ├── booking.py             # booking.{Bookings,BookingStatusHistory,BookingCharges}
│   │   ├── billing.py             # billing.{PaymentOrders,PaymentTransactions,PaymentWebhookEvents,Refunds}
│   │   ├── communication.py       # communication.{Conversations,ConversationParticipants,Messages,Notifications}
│   │   └── engagement.py          # engagement.{Reviews,Disputes,SavedEquipment}
│   ├── schemas/                   # Shared Pydantic v2 envelopes, pagination, error models
│   ├── repositories/              # Base CRUD / SQL Server lock helpers (UPDLOCK, HOLDLOCK, RowVersion)
│   ├── services/                  # Cross-cutting adapters (Storage, Payment, Weather, LLM, Voice, Intelligence HTTP client)
│   ├── utils/                     # Money Decimal math, date overlap checks, magic-byte file validators
│   └── modules/                   # 15 domain modules (router + service + repository + schemas per module)
│       ├── auth/                  # Registration, login, refresh rotation, lockout, RBAC
│       ├── users/                 # User profile, saved addresses (core.Addresses), KYC docs
│       ├── equipment/             # Catalog search, owner CRUD, S3 images, saved equipment
│       ├── categories/            # 17 EquipmentCategories + hierarchy metadata
│       ├── availability/          # EquipmentAvailabilityBlocks & calendar conflict queries
│       ├── bookings/              # Deterministic quotes, UPDLOCK/HOLDLOCK booking creation, state machine
│       ├── payments/              # Razorpay orders, verification, idempotent HMAC webhook ingestion
│       ├── refunds/               # Cancellation/dispute refunds (billing.Refunds)
│       ├── messaging/             # Conversations, participants, messages + WebSocket hub
│       ├── notifications/         # Persistent in-app notifications + real-time push
│       ├── reviews/               # Verified post-booking reviews (engagement.Reviews)
│       ├── disputes/              # Dispute lifecycle & evidence (engagement.Disputes)
│       ├── agriculture/           # Crops (17), operations (138), category mappings (341), KA/TN/KL context
│       ├── intelligence/          # /api/v1/intelligence/* gateway calling intelligence/ (:8001) via httpx
│       └── admin/                 # User/KYC verification, moderation, taxonomy, audit logs, reports
├── tests/                         # Pytest + httpx AsyncClient + rolled-back AgriRentDB integration suite
├── server.js                      # Legacy Express server (:5000) kept intact until parity cutover
├── routes/, controllers/, models/ # Legacy Express/Mongo files (retired post-parity)
└── uploads/                       # Legacy local uploads (retired post-parity)
```

### 3.2 Dedicated `intelligence/` Microservice Layout (`:8001`)

Replacing the retired `agrirent_ml/` and `frontend/back/` prototypes, `intelligence/` runs as an independent FastAPI microservice on port `8001` with its own `intelligence/.venv`, reading `AgriRentDB` **read-only** via SQLAlchemy 2.x + `pyodbc` and exposing internal engines consumed by `backend/` via `httpx`:

```text
intelligence/
├── .venv/                         # Isolated Python runtime (fastapi, sqlalchemy, pyodbc, httpx, pytest)
├── requirements.txt               # Same pinned FastAPI/SQLAlchemy/pyodbc/pydantic-settings/httpx versions as backend/
├── requirements-dev.txt           # Pytest & developer dependencies
├── pytest.ini
├── .env.example                   # Read-only AgriRentDB ODBC settings (THEJAS\SQLEXPRESS)
├── Dockerfile                     # Standalone intelligence container (:8001)
├── README.md
├── app/
│   ├── main.py                    # FastAPI app (:8001), /api/v1 router, X-Request-Id middleware
│   ├── core/
│   │   ├── config.py              # pydantic-settings (read-only DB, pricing bps, adapter keys)
│   │   ├── database.py            # SQLAlchemy 2.x + pyodbc read-only engine & session
│   │   ├── exceptions.py          # Standardized validation & domain error responses
│   │   └── logging.py             # Structured JSON logging
│   ├── engines/
│   │   ├── nl_parser.py           # Deterministic/structured NL query -> ParsedSearchFilters
│   │   ├── pricing.py             # Deterministic rental cost breakdown (Decimal, never overrides owner rate)
│   │   ├── agri_context.py        # Regional KA/TN/KL context with explicit uncertainty/limitation disclosures
│   │   └── recommendation.py      # 10-step explainable recommender querying live AgriRentDB tables
│   └── api/v1/endpoints/
│       ├── health.py              # GET /api/v1/health & GET /api/v1/health/db
│       ├── recommend.py           # POST /api/v1/recommend
│       ├── search.py              # POST /api/v1/search/parse & POST /api/v1/search
│       ├── pricing.py             # POST /api/v1/pricing/estimate
│       └── agriculture.py         # GET /api/v1/agriculture/context
└── tests/
    ├── test_health.py             # /api/v1/health & /api/v1/health/db -> AgriRentDB (30 tables)
    └── test_engines.py            # NL parser, Paddy crop-operation lookup, pricing, KA/TN/KL, availability exclusion
```

### 3.3 Domain Modules & `AgriRentDB` Schema Mapping

| # | Module (`backend/app/modules/`) | `AgriRentDB` Schemas & Tables | Core Responsibilities |
| :---: | :--- | :--- | :--- |
| 1 | `auth` | `auth.{Users, Roles, UserRoles, RefreshTokens}` *(+ pending token tables)* | Registration, login, `pwdlib` hashing, JWT access tokens, `httpOnly` refresh rotation (`TokenFamilyId`), lockout, audit events. |
| 2 | `users` | `auth.Users`, `core.Addresses`, `market.OwnerDocuments` | Current profile (`/users/me`), address book CRUD, owner KYC document submission. |
| 3 | `equipment` | `market.{Equipment, EquipmentImages}`, `engagement.SavedEquipment` | Public filtered catalog, owner-only CRUD, primary image index (`UX_EquipmentImages_Primary`), `RowVersion` optimistic concurrency. |
| 4 | `categories` | `market.EquipmentCategories` | Public read of 17 seeded categories + admin taxonomy management. |
| 5 | `availability` | `market.EquipmentAvailabilityBlocks`, `booking.Bookings` | Maintenance/owner blackout blocks and merged calendar availability windows. |
| 6 | `bookings` | `booking.{Bookings, BookingStatusHistory, BookingCharges}` | Deterministic quote calculation, `Idempotency-Key`, `UPDLOCK, HOLDLOCK` double-booking prevention, state transitions. |
| 7 | `payments` | `billing.{PaymentOrders, PaymentTransactions, PaymentWebhookEvents}` | Razorpay order creation, signature verification, idempotent webhook processing. |
| 8 | `refunds` | `billing.Refunds`, `booking.Bookings` | Refund policy calculation, initiation via `PaymentAdapter`, refund status tracking. |
| 9 | `messaging` | `communication.{Conversations, ConversationParticipants, Messages}` | Participant-authorized threads, REST history/send, and real-time `/api/v1/ws` delivery. |
| 10 | `notifications` | `communication.Notifications` | Persistent notifications, unread count (`IX_Notifications_User_Unread`), WebSocket push. |
| 11 | `reviews` | `engagement.Reviews`, `booking.Bookings` | Post-completion verified renter reviews (`Reviews`), equipment rating aggregation. |
| 12 | `disputes` | `engagement.Disputes`, `booking.Bookings` | Dispute filing, evidence attachments, Support/Admin investigation & resolution. |
| 13 | `agriculture` | `agri.{Crops, CropOperations, OperationEquipmentCategories}`, `core.{States, Districts}` | Crop-operation taxonomy (17 / 138 / 341 rows) and Karnataka/Tamil Nadu/Kerala regional guidance. |
| 14 | `intelligence` | `agri.*`, `market.*`, `booking.*`, `core.*` *(read-only via `intelligence/` `:8001`)* | `/api/v1/intelligence/*` gateway calling `intelligence/` via `httpx` for 10-step recommendations, NL search, deterministic cost breakdown, plus weather/assistant/voice adapters. |
| 15 | `admin` | All 8 schemas + `core.AuditLogs` | Owner KYC approval, listing moderation, platform analytics, immutable `core.AuditLogs` queries. |

---

## 4. Native FastAPI WebSocket Architecture (`/api/v1/ws`)

The legacy `backend/server.js` runs an unauthenticated Socket.IO listener allowing any client to emit `join-room` or `chat:message`. FastAPI replaces this with a native ASGI WebSocket gateway mounted at `/api/v1/ws`:

```mermaid
sequenceDiagram
    participant UI as React Client (useWebSocket)
    participant WS as FastAPI /api/v1/ws
    participant Auth as JWT & Participant Guard
    participant DB as AgriRentDB (communication.*)

    UI->>WS: WebSocket Connect (/api/v1/ws) + Bearer / First-Frame Auth
    WS->>Auth: Validate JWT access token & extract UserId + Roles
    Auth-->>WS: Verified principal (or close 4401)
    WS->>WS: Register socket in user:{UserId} channel
    UI->>WS: {"type": "conversation.join", "conversationId": 42}
    WS->>DB: Check communication.ConversationParticipants (or Admin/Support)
    DB-->>WS: Authorized
    UI->>WS: {"type": "message.send", "conversationId": 42, "body": "..."}
    WS->>DB: Persist to communication.Messages first
    DB-->>WS: Saved MessageId + CreatedAt
    WS-->>UI: Broadcast message.created to conversation:42 subscribers
```

- **Connection Manager (`backend/app/modules/messaging/ws_manager.py`)**: Tracks active `WebSocket` connections by `user_id` and `conversation_id` rooms; closes unauthorized handshakes with WebSocket close code `4401`/`4403`.
- **Persistence Before Broadcast**: Incoming chat frames validate against Pydantic v2 schemas and commit to `communication.Messages` before fanning out to room participants.
- **Multi-Worker Scaling Note**: Single-instance in-memory room registry handles local and single-node deployments; horizontal scaling across multiple Uvicorn workers uses a Redis pub/sub fan-out adapter behind the same `ConnectionManager` interface.

---

## 5. External Service Adapter Architecture

All third-party integrations reside behind typed Python `Protocol` / ABC interfaces in `backend/app/services/adapters/`, selected via `pydantic-settings` environment flags so local development and automated `pytest` runs require zero live external keys:

| Adapter Interface | Production Provider | Local-Dev / Test Fallback | Key Guardrails |
| :--- | :--- | :--- | :--- |
| **`StorageAdapter`** | AWS S3 (`boto3` presigned PUT/GET URLs) | Local validated disk adapter (signed/scoped route, outside legacy `backend/uploads`) | Magic-byte + MIME allowlist (`image/jpeg`, `image/png`, `image/webp`, `application/pdf`), max size limits, metadata in `market.EquipmentImages` / `OwnerDocuments`. |
| **`PaymentAdapter`** | Razorpay Orders, Payments, Refunds & HMAC-SHA256 Webhooks | Deterministic `rzp_dev_*` simulator with signed test webhook payloads | `billing.PaymentWebhookEvents` idempotency and `UX_PaymentTransactions_ProviderTransaction` uniqueness. |
| **`WeatherAdapter`** | OpenWeatherMap Current + 5-day Forecast via `httpx` | Cached regional fallback (`source: "dev-fallback"`) | Server-side API key only; every payload carries `source` and `fetched_at` UTC attribution. |
| **`LlmAdapter`** | Google Gemini API (structured JSON extraction & tool calling) | Deterministic rule-based keyword parser / grounded stub | Strict Pydantic v2 validation on extracted search filters & tool args; **never** generates raw SQL. |
| **`VoiceAdapter`** | Cloud Multilingual STT/TTS (Sarvam / Google Cloud) | Browser Web Speech API hint + server-side text intent passthrough | Supports `kn`, `ta`, `ml`, `en`; explicitly reports degraded audio capabilities when offline. |

---

## 6. Frontend Target Architecture Summary

The frontend (`frontend/`) is already running **Vite 8.4.4 + React 19 + TypeScript 7 + Tailwind CSS 3.4 + TanStack Query v5 (`@tanstack/react-query`)** on branch `develop` (`ca055886`). Remaining work progressively migrates the 18 legacy `.jsx` pages and per-page `src/css/*.css` files into modular feature slices under `frontend/src/{app,assets,components,features,pages,services,hooks,store,types,utils,styles}`:

- **Proxy Split (`frontend/vite.config.ts`)**: `/api/v1` (REST & WebSockets) -> `http://localhost:8000` (FastAPI); `/api` and `/uploads` -> `http://localhost:5000` (legacy Express during coexistence).
- **Typed HTTP & Query Layer**: Centralized `httpClient` with `httpOnly` cookie refresh rotation, `AbortController` cancellation, bounded timeouts, safe idempotent retries, and TanStack Query key factories.
- **Role Portals**: **17 Farmer views**, **18 Owner views**, and **15 Admin views** (plus public marketplace, intelligent search, info pages, and auth flows) guarded by `<ProtectedRoute />` and authoritative backend RBAC.

Full frontend specifications are maintained in [`docs/frontend-architecture.md`](./frontend-architecture.md).

---

## 7. Cross-Cutting Reliability & Security Controls

1. **Error Envelope & OpenAPI**: FastAPI automatically generates OpenAPI 3.1 (`/api/v1/openapi.json` and `/api/v1/docs`) from Pydantic v2 models; centralized exception handlers normalize validation errors (`422`), auth failures (`401`/`403`), concurrency conflicts (`409`), and server faults (`500`).
2. **Concurrency & Locking**:
   - Booking overlap checks run inside SQLAlchemy transactions with SQL Server `WITH (UPDLOCK, HOLDLOCK)` table hints to prevent double-booking races.
   - Mutable entities (`market.Equipment`, `auth.Users`, `booking.Bookings`, `auth.RefreshTokens`, etc.) enforce optimistic concurrency using `RowVersion` (`BINARY(8)` / `rowversion`).
   - Mutating financial/booking endpoints accept `Idempotency-Key`.
3. **Immutable Audit Trail**: Authentication events, role changes, KYC approvals, payment webhooks, and booking/equipment mutations write structured snapshots with `CorrelationId` (`X-Request-Id`) to `core.AuditLogs`.
