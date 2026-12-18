# AgriRent Development Roadmap (Phases 1–19) & Multi-Agent Plan

## 1. Overview

This roadmap sequences AgriRent's rebuild from legacy prototype (`ee184816`) to production-ready platform across **19 progressive phases**. Every phase maps to a `feature/phaseN-*` branch off `develop` and must satisfy explicit verification gates before merging.

```mermaid
flowchart TD
    P1["Phase 1: Audit & Architecture"] --> Cleanup["Legacy ML/Mongo Cleanup Branch"]
    P1 --> P2["Phase 2: DB Connectivity & Prisma Mapping"]
    P2 --> P3["Phase 3: Design System & Landing Page"]
    P2 --> P4["Phase 4: Auth & RBAC"]
    P3 --> P5["Phase 5: Public Marketplace"]
    P4 --> P5
    P4 --> P6["Phase 6: Farmer Dashboard"]
    P4 --> P7["Phase 7: Owner Dashboard"]
    P7 --> P8["Phase 8: Equipment Management"]
    P5 --> P9["Phase 9: Booking Management"]
    P6 --> P9
    P8 --> P9
    P9 --> P10["Phase 10: Payments & Refunds"]
    P9 --> P11["Phase 11: Communication & Notifications"]
    P4 --> P12["Phase 12: Admin Dashboard"]
    P8 --> P13["Phase 13: Recommendation Engine"]
    P13 --> P14["Phase 14: Agri Context & Weather"]
    P14 --> P15["Phase 15: NL Search & Assistant"]
    P15 --> P16["Phase 16: Voice Interaction"]
    P9 --> P17["Phase 17: Reviews, Disputes & Reports"]
    P10 --> P17
    P11 --> P18["Phase 18: Testing & Security Hardening"]
    P12 --> P18
    P16 --> P18
    P17 --> P18
    P18 --> P19["Phase 19: AWS Deployment Prep"]
```

---

## 2. Phase-by-Phase Execution Plan (Phases 1–19)

| Phase | Name | Branch | Scope & Key Deliverables | Exit Criteria |
| :---: | :--- | :--- | :--- | :--- |
| **1** | **Audit & Architecture** | `feature/phase1-architecture-docs` | Audit legacy `Backend/`, `frontend/`, `agrirent_ml/`, `frontend/back/`. Verify all 30 tables in `AgriRentDB`. Finalize architecture, schema reference, DB integration, auth/security, API conventions, intelligence architecture, Git workflow, and 19-phase roadmap. | All 10 `docs/` deliverables reviewed and merged into `develop`. |
| **1b** | **Legacy ML & Mongo Cleanup** | `feature/cleanup-legacy-ml-mongo` | Post-Phase 1 hygiene branch: remove `agrirent_ml/`, `frontend/back/` (150k CSVs), legacy MongoDB/MySQL stubs, and initialize clean TypeScript `backend/` scaffold. | Clean tree on `develop`; `develop001` retains baseline history. |
| **2** | **DB Connectivity & Mapping** | `feature/phase2-db-prisma` | Enable TCP/IP on `THEJAS\SQLEXPRESS`, execute user-approved `docs/sql/add-auth-token-tables.sql`, configure Prisma (`sqlserver` + `multiSchema`), run `prisma db pull`, implement `rowversion` helpers & `UPDLOCK, HOLDLOCK` query wrappers. | Prisma connects cleanly to `AgriRentDB`, generates typed client for all 30+2 tables, and passes DB health check. |
| **3** | **Design System & Landing Page** | `feature/phase3-design-system-landing` | Upgrade `frontend/` in-place from CRA to Vite + React 19 + TypeScript + Tailwind + shadcn/ui + Lucide React. Define `tokens.css`, shared UI primitives, and build the **13-section Public Landing Page**. | `vite build` succeeds with zero TypeScript errors; responsive 13-section landing page verified. |
| **4** | **Auth & RBAC** | `feature/phase4-auth-rbac` | Implement `auth` and `users` modules: register/login, bcrypt/argon2 hashing, JWT access tokens, `httpOnly` refresh token family rotation (`auth.RefreshTokens`), lockout, email verification & password reset, RBAC middleware (`Farmer`, `EquipmentOwner`, `Admin`, `Support`), frontend auth pages & `<ProtectedRoute>`. | Auth integration tests pass; `core.AuditLogs` records `LOGIN`/`LOGOUT`/`SECURITY` events. |
| **5** | **Public Marketplace** | `feature/phase5-public-marketplace` | Implement public `categories` and read-only `equipment` search/detail endpoints (`/api/v1/categories`, `/api/v1/equipment`), location filtering (`core.States`, `core.Districts`), pagination, and public browse/detail pages. | Public visitors can filter by category/district/price and view verified equipment details. |
| **6** | **Farmer Dashboard** | `feature/phase6-farmer-dashboard` | Build Farmer portal shell, dashboard overview, saved equipment (`engagement.SavedEquipment`), address book (`core.Addresses`), and Farmer profile management across the **18 Farmer views** scaffold. | Authenticated `Farmer` users access dashboard, saved items, and profile CRUD; unauthorized roles blocked (`403`). |
| **7** | **Owner Dashboard** | `feature/phase7-owner-dashboard` | Implement `market.OwnerProfiles` & `market.OwnerDocuments` onboarding/KYC endpoints (via `StorageAdapter`), Owner dashboard overview, and **18 Owner views** shell. | `EquipmentOwner` can submit profile/KYC docs and view owner KPIs. |
| **8** | **Equipment Management** | `feature/phase8-equipment-management` | Full Owner CRUD for `market.Equipment`, `EquipmentSpecifications`, `EquipmentImages` (enforcing `UX_EquipmentImages_Primary`), `availability` calendar blocks (`EquipmentAvailabilityBlocks`), and `rowversion` concurrency checks. | Owners edit only their own equipment; primary image uniqueness and availability blocks enforced. |
| **9** | **Booking Management** | `feature/phase9-booking-management` | Implement `bookings` module: deterministic quote preview, `Idempotency-Key` support, `UPDLOCK, HOLDLOCK` overlap prevention, booking state machine (`BookingStatusHistory`), itemized `BookingCharges`, and cancellations (`BookingCancellations`). | Concurrent double-booking integration test reliably blocks conflicting dates (`409 Conflict`). |
| **10** | **Payments & Refunds** | `feature/phase10-payments-refunds` | Implement `payments` and `refunds` modules behind `PaymentAdapter` (Razorpay + dev simulator): order creation, signature verification, idempotent HMAC webhook processing (`billing.PaymentWebhookEvents`), `billing.Refunds`, and `billing.OwnerPayouts`. | Webhook replay test is idempotent; ledger balances reconcile with `BookingCharges`. |
| **11** | **Communication & Notifications** | `feature/phase11-communication` | Implement `messaging` and `notifications` modules + authenticated Socket.IO rooms (`Conversations`, `Messages`, `Notifications`), unread counts, and real-time Farmer/Owner/Support chat UI. | Non-participants cannot join conversation rooms or read messages; real-time delivery verified. |
| **12** | **Admin Dashboard** | `feature/phase12-admin-dashboard` | Implement `admin` module and **15 Admin pages**: user/owner KYC approval, equipment moderation, category/agri taxonomy views, `SystemSettings`, and `core.AuditLogs` search. | `Admin`/`Support` workflows verified; every admin mutation writes to `core.AuditLogs`. |
| **13** | **Recommendation Engine** | `feature/phase13-recommendation-engine` | Implement `intelligence` module: 10-step explainable crop-operation-equipment pipeline (`agri.Crops`, `CropOperations`, `OperationEquipmentCategories`) + availability/location/budget filtering + deterministic price breakdown. | Recommendations never mark unavailable machines as bookable and contain zero fabricated confidence scores. |
| **14** | **Agri Context & Weather** | `feature/phase14-agri-weather` | Implement `agriculture` and `weather` modules: KA/TN/KL crop & seasonal guidance with explicit uncertainty disclosure, plus server-side OpenWeatherMap adapter with caching, source attribution, and scheduling advisories. | Zero client-side weather API keys remain; all weather responses include `source` and `fetchedAt`. |
| **15** | **NL Search & Assistant** | `feature/phase15-nl-assistant` | Implement server-side Google Gemini integration (`assistant` + NL search endpoint): NL query -> Zod-validated search filter -> parameterized Prisma query, plus tool-calling assistant separating DB facts from contextual advice. | LLM never emits SQL; malformed Gemini payloads are rejected by Zod and fall back safely. |
| **16** | **Voice Interaction** | `feature/phase16-voice` | Implement `voice` module supporting Kannada (`kn`), Tamil (`ta`), Malayalam (`ml`), and English (`en`) STT -> intent -> response -> TTS via `VoiceAdapter` (cloud/Web Speech fallback, and optional Python FastAPI audio bridge only if offline STT/TTS is required). | End-to-end voice query flow tested across supported languages with clear fallback status UI. |
| **17** | **Reviews, Disputes & Reports** | `feature/phase17-reviews-disputes` | Implement `reviews` (`engagement.Reviews` tied to completed bookings) and `disputes` (`engagement.Disputes`, `DisputeEvidence`), plus Farmer/Owner/Admin exportable analytics & reports. | Only verified renters of completed bookings can review; dispute state transitions audited. |
| **18** | **Testing & Security Hardening** | `feature/phase18-testing-security` | Full Vitest/Jest + Supertest API suite, Playwright E2E critical paths, OWASP security audit (rate limits, Helmet/CORS, XSS/SQLi verification, upload validation, ownership matrix tests), performance & query indexing checks. | All automated test suites pass with zero high/critical security findings. |
| **19** | **AWS Deployment Prep** | `feature/phase19-aws-prep` | Production Dockerfiles, environment variable contract validation, AWS S3 bucket/IAM policy templates, RDS/EC2 or ECS deployment runbooks, health/readiness probes, and CI/CD pipeline definitions (actual live AWS provisioning deferred until keys/account ready). | Staging dry-run passes locally with production-mode builds and documented deployment checklist. |

---

## 3. Nine-Agent Coordination Plan

When executing implementation phases with a coordinated multi-agent swarm, work is partitioned strictly by **file and domain ownership** to eliminate merge conflicts and guarantee independent verification:

| # | Agent Role | Primary Ownership Boundary | Core Responsibilities |
| :---: | :--- | :--- | :--- |
| **1** | **Coordinator** | Swarm orchestration, branch merges, PR gates | Assigns phase slices, resolves cross-module contract questions, merges verified worktrees into `feature/*` / `develop`. |
| **2** | **Architect** | `docs/architecture.md`, `docs/git-workflow.md`, `docs/development-roadmap.md` | Owns system topology, module boundaries, frontend/backend parity, and roadmap sequencing across Phases 1–19. |
| **3** | **DB Engineer** | `docs/database-*`, `docs/sql/*`, `backend/prisma/*`, `src/utils/dbLock*` | Owns `AgriRentDB` introspection (`prisma db pull`), TCP/IP setup, `rowversion` & `UPDLOCK, HOLDLOCK` data access patterns. |
| **4** | **Backend Core & Auth Engineer** | `backend/src/modules/{auth,users,admin}/*`, `backend/src/middleware/*` | Owns JWT/refresh rotation, RBAC, lockout, rate limiting, Helmet/CORS, and `core.AuditLogs` instrumentation. |
| **5** | **Marketplace & Booking Engineer** | `backend/src/modules/{equipment,categories,availability,bookings}/*` | Owns catalog CRUD, `StorageAdapter` uploads, availability blocks, and concurrency-safe booking transactions. |
| **6** | **Billing, Comms & Engagement Engineer** | `backend/src/modules/{payments,refunds,messaging,notifications,reviews,disputes}/*`, `src/sockets/*` | Owns `PaymentAdapter` (Razorpay/webhooks/refunds), Socket.IO real-time messaging, notifications, reviews, and disputes. |
| **7** | **Intelligence & Voice Engineer** | `backend/src/modules/{intelligence,agriculture,weather,assistant,voice}/*`, `backend/src/adapters/{weather,llm,voice}*` | Owns 10-step recommender, deterministic pricing, KA/TN/KL context, OpenWeatherMap, Gemini NL search/assistant, and `kn`/`ta`/`ml`/`en` voice pipeline. |
| **8** | **Frontend Engineer** | `frontend/src/*`, `frontend/vite.config.ts`, `frontend/tailwind.config.*` | Owns Vite + TypeScript + shadcn/ui migration, 13-section landing page, 18 Farmer + 18 Owner + 15 Admin pages, and Socket.IO client state. |
| **9** | **QA & Security Verifier** | `tests/*`, `frontend/e2e/*`, verification reports | Independent verifier: writes/runs unit, integration, concurrency, RBAC ownership, and E2E tests; reports defects back to owning authors rather than silently patching. |

### Coordination Rules for Parallel Execution
1. **Strict File Ownership**: No two agents edit the same file simultaneously; shared contract changes (API DTOs, Zod schemas, Prisma client) are finalized before downstream UI/consumer agents start.
2. **Adapter-First Mocking**: Frontend and QA agents work against mocked/dev-fallback adapters from Phase 3 onward without waiting for live Razorpay, AWS S3, OpenWeatherMap, or Gemini keys.
3. **Author-Verifier Split**: Code written by Agents 3–8 is verified by Agent 9 (QA & Security Verifier) before merging to `develop`.
