# AgriRent FastAPI Migration Plan & Phase 1 Audit Report

## 1. Executive Summary

This document captures the **Phase 1 Repository Audit** (`feature/fastapi-phase1-audit`, branched from `develop` at `ca055886`) and defines the complete **Express-to-FastAPI migration strategy**, **20-phase roadmap**, **8-agent swarm execution plan**, and **risk register**.

### Migration Mandate & Three-Folder Architecture
- **Target Backend (`backend/`)**: Python **FastAPI** (`backend/app/`, `:8000`, `backend/.venv`) with **SQLAlchemy 2.x (`>=2.0.36`) + `pyodbc`** connected to the existing SQL Server database **AgriRentDB** (`THEJAS\SQLEXPRESS`, **30 tables across 8 schemas**), plus native FastAPI WebSockets (`/api/v1/ws`).
- **Progressive Coexistence**: Legacy Express (`backend/server.js` on `:5000`) stays intact inside `backend/` alongside `backend/app/` (`:8000`) until every module achieves verified `/api/v1` parity. Once parity is verified, legacy Express/Mongoose files, `agrirent_ml/`, and `frontend/back/` are retired.
- **Target Intelligence Microservice (`intelligence/`)**: Dedicated Python **FastAPI** microservice (`intelligence/app/`, `:8001`, `intelligence/.venv`) replacing retired `agrirent_ml/` and `frontend/back/`, called internally by `backend/` via `httpx` and reading `AgriRentDB` **read-only** via SQLAlchemy 2.x + `pyodbc`.
- **Target Frontend (`frontend/`)**: Progressive completion of `frontend/` (already on Vite 8 + React 19 + TypeScript + Tailwind + `@tanstack/react-query`) from legacy `.jsx` pages to typed `/api/v1` feature modules.

---

## 2. Phase 1 Repository Audit

### 2.1 Git Branch Audit

Inspected via `git for-each-ref` in the workspace:

| Branch | Commit | Status & Observed Contents | Migration Role |
| :--- | :--- | :--- | :--- |
| **`main`** | `ee184816` *(local)* / `a1c9bd73` *(`origin/main`)* | Initial prototype commit locally; PR #1 merge on remote | Production release branch (do not commit directly; sync cleanly via PRs). |
| **`develop001`** | `ee184816` | Read-only pre-Phase 1 baseline snapshot (`first commit`) | Preserves original CRA + Express + MongoDB + ML prototype for historical diffing. |
| **`develop002`** | `a1c9bd73` *(`origin/develop002`)* | Merge PR #1 from `develop` | Remote integration snapshot from initial docs merge. |
| **`feature/phase1-architecture-docs`** | `ac8a2330` | Earlier Phase 1 Node/Prisma docs & `add-auth-token-tables.sql` | Superseded on architecture by FastAPI pivot; SQL DDL and schema reference retained. |
| **`feature/phase3-design-system-landing`** | `bf22aa89` | Vite + TS + Tailwind + TanStack Query + 13-section landing page | Already merged into `develop`. |
| **`develop`** | `ca055886` | `feat(frontend): merge redesigned landing page and Vite/TS setup` | Active integration branch for all FastAPI & frontend phases. |
| **`feature/fastapi-phase1-audit`** | `ca055886` | Branched from `develop`; target for updated FastAPI Phase 1 specs | Current documentation & audit branch. |

---

### 2.2 Legacy Express Backend Audit (`backend/`)

#### Structural & Database Mismatches
- `backend/package.json` describes `"AgriRent backend (Express + MySQL + Python ML)"` and lists `mysql2` (`^3.3.1`), and `backend/db_init.sql` defines MySQL `CREATE TABLE` DDL (`users`, `machines`, `rentals`).
- In reality, `backend/config/db.js` connects to **MongoDB** via `mongoose` (`MONGO_URL || "mongodb://localhost:27017/agrirent"`), using 5 Mongoose schemas:
  - `backend/models/User.js` (`role: ["owner", "renter"]`, `rentals` ref array)
  - `backend/models/Machine.js` (`ownerId`, `name`, `type`, `horsepower`, `ageYears`, `hoursUsed`, `pincode`, `rentPerHour`, `meta`, `ratings[]`, `averageRating`)
  - `backend/models/Rental.js` (`renterId`, `ownerId`, `machineId`, `startTime`, `endTime`, `totalPrice`, `status: ["pending", "active", "completed", "cancelled"]`)
  - `backend/models/Chat.js` (`rentalId`, `senderId`, `receiverId`, `message`, `seenBy[]`)
  - `backend/models/Prediction.js` (`machineAge`, `rentalDuration`, `basePrice`, `predictedPrice`, `recommendedPrice`, `upliftApplied`)

#### Critical Security & Reliability Findings
1. **Unverified `authMiddleware.js` & Unmounted Auth**: `backend/middleware/authMiddleware.js` imports `jsonwebtoken` and `User` but **only checks string presence** (`const token = req.header("Authorization")?.replace("Bearer ", ""); if (!token) return 401; next();`) without calling `jwt.verify()`. Furthermore, **none** of the 6 route files in `backend/routes/` even mount `authMiddleware.js`.
2. **Weak JWT Signing**: `backend/controllers/authController.js` signs 7-day tokens with `process.env.JWT_SECRET || "secret"`, lacks refresh token rotation, has no account lockout, and exposes `GET /api/auth/profile/:userId` and `PUT /api/auth/profile/:userId` without caller verification.
3. **Missing Ownership / IDOR Controls**: `backend/controllers/machineController.js` `deleteMachine` (`DELETE /api/machines/:id`) and `updateMachine` (`PUT /api/machines/:id`) perform zero ownership verification against `ownerId` and hardcode `http://localhost:5000/uploads/<filename>` on image upload.
4. **Booking Race Condition**: `backend/controllers/rentalController.js` `createRental` performs a non-transactional `Rental.findOne(...)` overlap check followed by `rental.save()`, leaving concurrent bookings vulnerable to double-booking.
5. **Unauthenticated Socket.IO & Static Uploads**: `backend/server.js` accepts unauthenticated `join-room` (`rentalId`) and `chat:message` socket events with `cors: { origin: "*" }`, and exposes `backend/uploads/` directly via `express.static("uploads")`.

#### Express Route Inventory (29 REST Endpoints + Socket.IO)

| Route Group (`backend/server.js`) | Router File | Endpoints Observed |
| :--- | :--- | :--- |
| **`/api/auth`** | `backend/routes/authRoutes.js` | `POST /register`, `POST /login`, `GET /profile/:userId`, `PUT /profile/:userId` |
| **`/api/machines`** | `backend/routes/machineRoutes.js` | `POST /` *(multer `image`)*, `GET /`, `POST /rate-machine/:machineId`, `GET /owner/:ownerId`, `GET /:id`, `DELETE /:id`, `PUT /:id` *(multer `image`)* |
| **`/api/rentals`** | `backend/routes/rentalRoutes.js` | `POST /`, `GET /booked/:machineId`, `GET /my/:renterId`, `GET /user/:userId`, `GET /owner/:ownerId/pending`, `GET /owner/:ownerId/active`, `GET /owner/:ownerId/earnings`, `PATCH /complete/:id`, `PATCH /cancel/:rentalId`, `PATCH /extend/:rentalId`, `PATCH /:rentalId/status`, `GET /owner/:ownerId/analytics`, `GET /renter/:renterId/analytics` |
| **`/api/chat`** | `backend/routes/chatRoutes.js` | `GET /:rentalId`, `POST /send`, `POST /:rentalId/seen` *(+ Socket.IO `join-room`, `chat:message`)* |
| **`/api/price`** | `backend/routes/priceRoutes.js` | `POST /predict` *(proxies to `ML_SERVICE_URL` `http://127.0.0.1:5001/predict`)* |
| **`/api/upload`** | `backend/routes/uploadRoutes.js` | `POST /profile` *(multer `photo` -> `/uploads/...`)* |

---

### 2.3 Retired Legacy ML Audit (`agrirent_ml/` & `frontend/back/`)

Two separate, redundant Python ML directories existed in the legacy prototype and are retired in favor of the dedicated `intelligence/` FastAPI microservice (`:8001`):

| Directory (Retired) | Entrypoint & Artifacts | Observed Legacy Behavior & Issues |
| :--- | :--- | :--- |
| **`agrirent_ml/`** *(retired)* | `api.py`, `train_demand_model.py`, `train_price_model.py`, `ml/{demand_model,price_model}.joblib`, `retrain/combined_data.csv`, `services/{drift,explain,feature_engineering,logger,predict}.py` | `api.py` defined 6 endpoints (`/predict/tractor`, `/predict/harvester`, `/predict/pump`, `/predict/trailer`, `/predict/sprayer`, `/predict/weeder`) using hardcoded base multipliers (`450`, `1800`, `120`, `300`, `200`, `250`) and returned fabricated `"High"`/`"Medium"`/`"Low"` confidence strings based on seasonal multiplier thresholds. |
| **`frontend/back/`** *(retired)* | `api.py`, `predict.py`, `smart_predict.py`, `train.py`, `retrain.py`, `weather.py`, `pincode.py`, `data/rentals_raw_150k.csv`, `data/rentals_raw_150k (1).csv` | Duplicate FastAPI server exposing `/health`, `/get_diesel` (scraping `dailyfuelpriceindia.com`), `/predict`, and `/smart_predict`. `predict.py` averaged pickled `xgb.pkl`, `lgbm.pkl`, `cat.pkl` trained on synthetic 150k CSVs and auto-filled historical demand fields from static stats. |

**Decision**: Retire both `agrirent_ml/` and `frontend/back/` (along with `backend/controllers/priceController.js`). Replace them with the dedicated **`intelligence/` FastAPI service (`:8001`, `intelligence/.venv`)** providing deterministic pricing (`RentalPricePerDay`, `SecurityDeposit`, `BookingCharges`, configured taxes), NL query parsing, KA/TN/KL context, and the 10-step explainable crop-operation recommendation engine over read-only `AgriRentDB`, invoked by `backend/app/modules/intelligence/` via `httpx`.

---

### 2.4 React Frontend Audit (`frontend/`)

- **Build & Tooling (`frontend/package.json`, `frontend/vite.config.ts`, `frontend/tsconfig.json`)**: Already migrated from CRA to **Vite 8.4.4**, **React 19.2.0**, **TypeScript 7.1.2** (`strict: true`, `allowJs: true`), **Tailwind CSS 3.4.1**, **@tanstack/react-query 5.108.8**, **react-router-dom 7.9.5**, and **Vitest 5.1.2**. `vite.config.ts` already configures the proxy split (`/api/v1` -> `:8000`, `/api` -> `:5000`, `/uploads` -> `:5000`).
- **Modernized TypeScript Layer**:
  - `src/pages/LandingPage.tsx` (13 sections under `src/components/landing/`), `src/pages/public/EquipmentMarketplace.tsx`, `src/pages/public/IntelligentSearchPage.tsx`, `src/pages/public/InfoPages.tsx` (About, Contact, Support, Terms, Privacy).
  - `src/components/ui/` primitives (`Accordion`, `Badge`, `BrandLogo`, `Button`, `CategoryCard`, `EmptyState`, `EquipmentCard`, `LoadingSkeleton`, `SearchField`, `SectionHeading`), `src/styles/tokens.css`, `src/types/marketplace.ts`.
  - **Fix Applied in `src/services/marketplaceApi.ts`**: Originally defaulted `API_ORIGIN` to `"http://localhost:5000"`, causing `v1Client` to bypass Vite's `/api/v1 -> :8000` proxy. Updated to default `API_ORIGIN` to `""` (empty string when `VITE_API_BASE_URL` is unset) so `/api/v1` routes to FastAPI `:8000`, while `legacyClient` continues targeting `${API_ORIGIN || "http://localhost:5000"}/api` (or `VITE_LEGACY_API_BASE_URL`) during progressive migration.
- **Legacy JSX & API Layer**:
  - **18 routed `.jsx` pages** in `src/App.tsx`: `Login.jsx`, `Register.jsx`, `RenterDashboard.jsx`, `BrowseMachines.jsx`, `MyRentals.jsx`, `RenterAnalytics.jsx`, `RateMachine.jsx`, `Booking.jsx`, `ViewMachine.jsx`, `OwnerDashboard.jsx`, `MyMachines.jsx`, `AddMachine.jsx`, `Earnings.jsx`, `Analytics.jsx`, `EditMachine.jsx`, `ChatSupport.jsx`, `Profile.jsx`, `PricePredictor.jsx`.
  - **3 orphaned `.jsx` files** on disk not routed in `App.tsx`: `Welcome.jsx`, `RentMachine.jsx`, `RenterProfile.jsx`.
  - **19 legacy per-page stylesheets** in `src/css/*.css`.
  - **Legacy API clients**: `src/api.js` and `src/api/axiosClient.js` hardcoded to `http://localhost:5000/api`; `src/api/machineApi.js` hardcodes `http://127.0.0.1:8000${endpoint}` for `predictPrice` (colliding with FastAPI's `:8000` port!); `src/api/weatherApi.js` calls OpenWeatherMap directly from the browser using `REACT_APP_OPENWEATHER_KEY`; `src/api/cropLogic.js` hardcodes 6 crops in JS; `src/api/fuelApi.js` calls external `fuelprice-api-india.vercel.app`; `src/utils/auth.js` reads raw `token`/`user`/`userId` from `localStorage`.

---

## 3. Express-to-FastAPI Endpoint Mapping

| Legacy Express / ML Endpoint | Target FastAPI Endpoint (`/api/v1`) | Compatibility & Migration Notes |
| :--- | :--- | :--- |
| `POST /api/auth/register` | `POST /api/v1/auth/register` | Maps role to `auth.Roles` (`Farmer`/`EquipmentOwner`), hashes password via `pwdlib` (Argon2id), audits to `core.AuditLogs`. |
| `POST /api/auth/login` | `POST /api/v1/auth/login` | Enforces lockout (`IsLocked`, `FailedLoginAttempts`), issues short-lived JWT + `httpOnly` `auth.RefreshTokens` cookie. |
| `GET /api/auth/profile/:userId` | `GET /api/v1/users/me` *(or `/api/v1/users/{user_id}` admin-gated)* | Eliminates IDOR; uses verified JWT principal + `core.Addresses`. |
| `PUT /api/auth/profile/:userId` | `PATCH /api/v1/users/me` | Validates via Pydantic v2; updates `auth.Users` with `RowVersion` check. |
| `GET /api/machines` | `GET /api/v1/equipment` | Paginated search over `market.Equipment` joined with `EquipmentCategories`, `States`/`Districts`, primary image, ratings. |
| `GET /api/machines/:id` | `GET /api/v1/equipment/{equipment_id}` | Full detail + availability blocks + owner verification status. |
| `GET /api/machines/owner/:ownerId` | `GET /api/v1/equipment/owner/me` | Owner-scoped fleet listing enforced by `require_roles("EquipmentOwner")`. |
| `POST /api/machines` | `POST /api/v1/equipment` + `POST /api/v1/equipment/{id}/images/upload-url` | Separates metadata creation from presigned S3/local upload; drops dynamic Mongo `meta` bag. |
| `PUT /api/machines/:id` | `PATCH /api/v1/equipment/{equipment_id}` | Enforces owner ownership (`OwnerUserId == current_user.id`) + `RowVersion` check. |
| `DELETE /api/machines/:id` | `DELETE /api/v1/equipment/{equipment_id}` | Soft-archive/status transition (`ARCHIVED`) with ownership check and active-booking guard. |
| `POST /api/machines/rate-machine/:machineId` | `POST /api/v1/reviews` | Restricted to verified renters of `COMPLETED` bookings in `engagement.Reviews`. |
| `POST /api/rentals` | `POST /api/v1/bookings` | Transactional `UPDLOCK, HOLDLOCK` overlap guard + `Idempotency-Key` + `booking.BookingCharges` + `BookingStatusHistory`. |
| `GET /api/rentals/booked/:machineId` | `GET /api/v1/availability/equipment/{equipment_id}` | Merges `market.EquipmentAvailabilityBlocks` and active `booking.Bookings`. |
| `GET /api/rentals/my/:renterId`, `/user/:userId` | `GET /api/v1/bookings?scope=farmer` | JWT-scoped to authenticated farmer (`FarmerUserId`). |
| `GET /api/rentals/owner/:ownerId/{pending,active}` | `GET /api/v1/bookings?scope=owner&status=...` | JWT-scoped to authenticated owner (`Equipment.OwnerUserId`). |
| `PATCH /api/rentals/{complete/:id, cancel/:id, extend/:id, :id/status}` | `POST /api/v1/bookings/{id}/{confirm,start,complete,cancel}` | Explicit state machine transitions validated against `booking.Bookings` CHECK constraints and logged to `BookingStatusHistory`. |
| `GET /api/rentals/owner/:ownerId/{earnings,analytics}` | `GET /api/v1/bookings/analytics/owner` | Aggregated from `booking.BookingCharges`, `billing.PaymentTransactions`, and `billing.Refunds`. |
| `GET /api/rentals/renter/:renterId/analytics` | `GET /api/v1/bookings/analytics/farmer` | Aggregated from `booking.Bookings` and `billing.PaymentTransactions`. |
| `GET /api/chat/:rentalId` | `GET /api/v1/messaging/conversations/{id}/messages` | Enforces `communication.ConversationParticipants` membership. |
| `POST /api/chat/send`, Socket.IO `chat:message` | `POST /api/v1/messaging/conversations/{id}/messages` + `WS /api/v1/ws` | Authenticated native FastAPI WebSocket + DB persistence first. |
| `POST /api/chat/:rentalId/seen` | `POST /api/v1/messaging/conversations/{id}/read` | Updates read cursor per participant. |
| `POST /api/upload/profile` | `POST /api/v1/users/me/avatar/upload-url` + `confirm` | Validated `StorageAdapter` upload (magic bytes, size limit, no raw `/uploads` static mount). |
| `POST /api/price/predict` & `agrirent_ml` / `frontend/back` `/predict*` | `POST /api/v1/intelligence/quote-preview` & `POST /api/v1/intelligence/recommendations` | **Retired ML endpoints**; replaced by deterministic pricing and 10-step explainable recommender. |

---

## 4. Twenty-Phase Migration Roadmap (Phases 1–20)

| Phase | Name | Branch (`feature/phaseN-*`) | Scope & Key Deliverables | Exit Criteria |
| :---: | :--- | :--- | :--- | :--- |
| **1** | **Phase 1 Audit & FastAPI Blueprint** | `feature/fastapi-phase1-audit` | Full audit of Express, MongoDB, `agrirent_ml/`, `frontend/back/`, and React frontend; updated FastAPI architecture, 30-table SQLAlchemy mapping, `/api/v1` contracts, security, intelligence, testing, deployment, and frontend specs. | All Phase 1 docs reviewed and merged into `develop`. |
| **2** | **FastAPI Scaffold & `AgriRentDB` Connection** | `feature/phase2-fastapi-db` | Initialize `backend/app/` (`requirements.txt`, `backend/.venv` with `sqlalchemy>=2.0.36`, `pyodbc`), `core/config.py` (`pydantic-settings`), `core/database.py` (`QueuePool`), `get_db()`, `/api/v1/health` & `/api/v1/health/db`, and all 30 SQLAlchemy 2.x ORM models in `backend/app/models/`. | `GET /api/v1/health/db` returns `('AgriRentDB', 30)` with zero `SAWarning` or schema mutation. |
| **3** | **Auth, Refresh Rotation & RBAC** | `feature/phase3-auth-rbac` | Execute approved `docs/sql/add-auth-token-tables.sql` (if approved by user); implement `auth` module (`pwdlib` Argon2id/bcrypt, JWT, `httpOnly` `RefreshTokens` rotation with `TokenFamilyId` replay detection, lockout, `require_roles(...)`) + `core.AuditLogs` helper. | Auth & RBAC Pytest integration suite passes; replay/lockout verified. |
| **4** | **User Profiles, Addresses & Storage Adapter** | `feature/phase4-users-storage` | Implement `users` module (`/users/me`, `core.Addresses`, `market.OwnerDocuments`), `StorageAdapter` (AWS S3 + local validated fallback with magic-byte checks), and frontend `services/httpClient.ts` + `useAuth` store. | Authenticated users manage addresses and validated avatar/KYC uploads. |
| **5** | **Categories & Public Marketplace API** | `feature/phase5-marketplace-api` | Implement `categories` (17 seeded) and public `equipment` search/detail endpoints (`/api/v1/categories`, `/api/v1/equipment`), location filters (`core.States`, `core.Districts`), pagination, and fix `frontend/src/services/marketplaceApi.ts` to route via `/api/v1`. | `EquipmentMarketplace.tsx` renders live `AgriRentDB` data from `:8000` with Express fallback disabled for v1. |
| **6** | **Owner Equipment & Availability Management** | `feature/phase6-owner-equipment` | Implement owner-only `equipment` CRUD, `market.EquipmentImages` (`UX_EquipmentImages_Primary`), `availability` calendar blocks (`EquipmentAvailabilityBlocks`), and `RowVersion` optimistic concurrency. | Owners edit only their own listings; concurrent `RowVersion` conflict returns `409`. |
| **7** | **Transactional Booking Engine** | `feature/phase7-bookings` | Implement `bookings` module: deterministic quote preview, `Idempotency-Key`, `UPDLOCK, HOLDLOCK` overlap guard, `BookingStatusHistory` state machine, and itemized `BookingCharges`. | Concurrent Pytest booking test blocks overlapping dates reliably with `409 Conflict`. |
| **8** | **Payments, Razorpay Webhooks & Refunds** | `feature/phase8-payments-refunds` | Implement `payments` and `refunds` modules via `PaymentAdapter` (`billing.PaymentOrders`, `PaymentTransactions`, `PaymentWebhookEvents`, `Refunds`) with HMAC-SHA256 verification and idempotency. | Duplicate webhook delivery is idempotent; refunds reconcile with `BookingCharges`. |
| **9** | **Native WebSockets, Messaging & Notifications** | `feature/phase9-comms-ws` | Implement `messaging` and `notifications` modules + `/api/v1/ws` (`ws_manager.py`, JWT auth, `ConversationParticipants` room check, DB-first persistence) and frontend `hooks/useWebSocket.ts`. | Non-participants rejected from rooms (`4403`); real-time chat & notifications verified. |
| **10** | **Reviews, Disputes & Saved Equipment** | `feature/phase10-engagement` | Implement `reviews` (`engagement.Reviews` gated to completed bookings), `disputes` (`engagement.Disputes`), and `SavedEquipment` endpoints. | Unverified users cannot post reviews; dispute transitions audited. |
| **11** | **Agriculture Taxonomy & Weather Intelligence** | `feature/phase11-agri-weather` | Implement `agriculture` module (`agri.Crops`, `CropOperations`, `OperationEquipmentCategories` + KA/TN/KL regional context) and `WeatherAdapter` (`/api/v1/intelligence/weather` with `source` & `fetched_at`). | Zero client-side OpenWeatherMap or hardcoded `cropLogic.js` calls remain. |
| **12** | **10-Step Recommender & Cost Intelligence (`intelligence/`)** | `feature/phase12-recommender-cost` | Build dedicated `intelligence/` FastAPI service (`:8001`, `intelligence/.venv`) reading `AgriRentDB` read-only (`recommendation.py`, `pricing.py`, `nl_parser.py`, `agri_context.py`) and wire `backend/app/modules/intelligence/` to call it via `httpx`. | Unavailable machines never marked bookable; zero fabricated confidence scores; `intelligence/tests/` 100% pass. |
| **13** | **NL Search & Grounded Gemini Assistant** | `feature/phase13-nl-assistant` | Implement `LlmAdapter` (Google Gemini + deterministic fallback): NL query -> Pydantic v2 filter validation -> parameterized SQLAlchemy query, plus tool-calling assistant separating DB facts from advice. | LLM never emits SQL; malformed LLM JSON falls back safely. |
| **14** | **Multilingual Voice Pipeline (`kn`/`ta`/`ml`/`en`)** | `feature/phase14-voice` | Implement `VoiceAdapter` STT -> intent -> grounded response -> TTS endpoints for Kannada, Tamil, Malayalam, and English with honest degraded-mode status reporting. | End-to-end voice turn tested across `kn`/`ta`/`ml`/`en` with mocked adapter. |
| **15** | **Admin & Support Portal API** | `feature/phase15-admin-api` | Implement `admin` module: user/owner KYC verification queue, listing moderation, taxonomy administration, platform analytics, and `core.AuditLogs` viewer. | Every admin/support mutation writes to `core.AuditLogs` and enforces `Admin`/`Support` RBAC. |
| **16** | **Frontend Auth & Farmer Portal Migration (17 Views)** | `feature/phase16-frontend-farmer` | Migrate legacy auth (`Login.jsx`, `Register.jsx`) and build/migrate all **17 Farmer views** in TypeScript + TanStack Query + Tailwind, retiring legacy CSS & `axiosClient.js`. | All 17 Farmer routes typecheck (`tsc --noEmit`) and run solely on `/api/v1`. |
| **17** | **Frontend Owner Portal Migration (18 Views)** | `feature/phase17-frontend-owner` | Migrate/build all **18 Owner views** (including fleet, availability calendar, booking approvals, earnings/payouts, analytics, chat), retiring `src/Owner/*` and `PricePredictor.jsx`. | All 18 Owner routes typecheck and run solely on `/api/v1` + `/api/v1/ws`. |
| **18** | **Frontend Admin Portal Migration (15 Views)** | `feature/phase18-frontend-admin` | Build all **15 Admin views** (`AdminDashboard`, KYC queue, moderation, payments/webhooks, disputes, audit logs, reports) + role-guarded navigation shell. | All 50 portal views + public/auth pages operate cleanly on `/api/v1`. |
| **19** | **Full-Stack Testing & OWASP Hardening** | `feature/phase19-testing-security` | Execute full Pytest + `httpx` + `AgriRentDB` rollback suite, Vitest + Playwright E2E critical paths, rate limiting, security headers, IDOR matrix audit, and performance indexing checks. | All 10 critical test scenarios and security gates pass with zero high/critical findings. |
| **20** | **Legacy Retirement & AWS Deployment Cutover** | `feature/phase20-cutover-aws` | Verify 100% parity; retire `backend/server.js`, `routes/`, `controllers/`, `models/`, `config/db.js`, `db_init.sql`, `agrirent_ml/`, `frontend/back/`, `backend/uploads/`; finalize Dockerfiles (`backend/`, `intelligence/`, `frontend/`), Compose, CI/CD, and AWS deployment runbooks. | Vite proxy drops `/api` -> `:5000`; staging Docker build & health probes pass cleanly. |

---

## 5. Eight-Agent Swarm Execution Plan

For parallel execution across implementation phases, work is partitioned across **8 strictly scoped agents** with explicit file-ownership boundaries and an author-verifier split:

| # | Agent Role | Strict File Ownership Boundary | Core Responsibilities |
| :---: | :--- | :--- | :--- |
| **1** | **Coordinator** | Swarm orchestration, PR gates, `docs/git-workflow.md`, branch merges | Assigns phase slices, enforces coexistence parity gates, merges verified worktrees into `feature/*` / `develop`. |
| **2** | **Architect** | `docs/{architecture,migration-plan,frontend-architecture}.md`, `backend/app/main.py`, `backend/app/api/v1/api.py` | Owns three-folder topology (`backend/`, `frontend/`, `intelligence/`), router registration, coexistence cutover checks, and cross-module contracts. |
| **3** | **DB Engineer** | `docs/database-*`, `docs/sql/*`, `backend/app/core/database.py`, `backend/app/models/*`, `backend/app/repositories/*` | Owns `AgriRentDB` SQLAlchemy 2.x mappings, `pyodbc` pooling, `RowVersion`, and `UPDLOCK, HOLDLOCK` locking helpers. |
| **4** | **Auth, Users & Admin Engineer** | `backend/app/core/{config,security,exceptions}.py`, `backend/app/middleware/*`, `backend/app/dependencies/*`, `backend/app/modules/{auth,users,admin}/*` | Owns `pwdlib`, JWT + refresh rotation, RBAC, rate limiting, security headers, `core.AuditLogs`, and admin endpoints. |
| **5** | **Marketplace, Booking & Billing Engineer** | `backend/app/modules/{categories,equipment,availability,bookings,payments,refunds}/*`, `backend/app/services/adapters/{storage,payment}.py` | Owns catalog CRUD, `StorageAdapter`, availability blocks, concurrency-safe bookings, Razorpay orders/webhooks, and refunds. |
| **6** | **Comms, Engagement & Intelligence Engineer** | `intelligence/*`, `backend/app/modules/{messaging,notifications,reviews,disputes,agriculture,intelligence}/*`, `backend/app/services/adapters/{weather,llm,voice}.py` | Owns `/api/v1/ws`, chat/notifications, reviews/disputes, dedicated `intelligence/` (`:8001`) service, deterministic pricing, KA/TN/KL, OpenWeatherMap, Gemini, and voice. |
| **7** | **Frontend Engineer** | `frontend/src/*`, `frontend/vite.config.ts`, `frontend/tailwind.config.ts`, `frontend/tsconfig.json` | Owns `httpClient`, `useWebSocket`, TanStack Query hooks, Vite proxy cleanup, and migration of all 17 Farmer / 18 Owner / 15 Admin views. |
| **8** | **QA, Security & DevOps Verifier** | `backend/tests/*`, `intelligence/tests/*`, `frontend/e2e/*`, `Dockerfile*`, `docker-compose.yml`, `.github/workflows/*`, `docs/{testing,deployment}.md` | Independent verifier: builds Pytest/Playwright suites, audits OWASP/IDOR controls, verifies Docker/CI readiness, and reports defects to authors. |

---

## 6. Identified Risks & Mitigations

| Risk | Severity | Impact | Mitigation Strategy |
| :--- | :---: | :--- | :--- |
| **SQL Server 2025 `SAWarning` on older SQLAlchemy** | Medium | `SQLAlchemy 2.0.29` emits `Unrecognized server version info '17.0.1000.7'` and may misdetect dialect capabilities. | Pin `sqlalchemy>=2.0.36` and `pyodbc>=5.3.0` inside `backend/.venv` and `intelligence/.venv`, and verify startup cleanly on `THEJAS\SQLEXPRESS`. |
| **Vite `:8000` Port Collision with Legacy `machineApi.js`** | High | `frontend/src/api/machineApi.js` currently posts directly to `http://127.0.0.1:8000${endpoint}` (old `agrirent_ml` port), which will hit the new FastAPI server with invalid payloads. | Remove `predictPrice` from `machineApi.js` early and route all `/api/v1` requests via relative Vite proxy paths (`/api/v1`). |
| **`marketplaceApi.ts` Hardcoded `API_ORIGIN` to `:5000`** | High | `frontend/src/services/marketplaceApi.ts` previously defaulted `API_ORIGIN` to `http://localhost:5000`, bypassing Vite's `/api/v1 -> :8000` proxy rule. | Fixed `marketplaceApi.ts` to default `API_ORIGIN` to `""` (relative `/api/v1` in dev, `VITE_API_BASE_URL` in prod) while keeping `legacyClient` on `:5000/api` during coexistence. |
| **MongoDB ObjectId vs `AgriRentDB` `bigint` IDs** | High | Legacy React `.jsx` pages expect 24-char MongoDB hex `_id` strings and `req.body` camelCase, while `AgriRentDB` uses `bigint` surrogate PKs. | Migrate frontend pages module-by-module alongside FastAPI parity; never mix Mongo IDs and SQL `bigint` IDs inside the same feature flow. |
| **Dual Auth Session Mismatch During Coexistence** | Medium | Legacy Express issues 7-day `localStorage` JWTs (`JWT_SECRET \|\| "secret"`), while FastAPI uses short-lived JWT + `httpOnly` refresh cookies. | Keep `/api/auth` strictly on legacy pages until Phase 3/16 cutover; once `/api/v1/auth` lands, switch auth globally so all migrated portals share one verified session. |
| **Pending Token Tables (`EmailVerificationTokens`, `PasswordResetTokens`)** | Medium | Both tables do not yet exist in the 30 live `AgriRentDB` tables. | Feature-gate email verification/password reset persistence behind user approval and execution of `docs/sql/add-auth-token-tables.sql`. |
| **Booking Concurrency & Double-Booking Races** | Critical | Legacy `rentalController.js` allows race conditions between concurrent requests. | Use `WITH (UPDLOCK, HOLDLOCK)` inside explicit SQLAlchemy transactions in `bookings` module and validate with concurrent Pytest integration tests. |
| **Client-Side Weather & Fuel API Exposure** | Medium | `weatherApi.js` exposes `REACT_APP_OPENWEATHER_KEY`; `fuelApi.js` calls unauthenticated third-party URLs. | Retire both browser clients in Phase 11 and serve weather/context exclusively through `/api/v1/intelligence/weather`. |
