# AgriRent Testing & Verification Strategy

> **Backend & Intelligence Test Stack:** `pytest`, `pytest-asyncio`, `httpx` (`AsyncClient` + `ASGITransport`), FastAPI `TestClient`, SQLAlchemy 2.x + `pyodbc` against `AgriRentDB` (`backend/tests/` & `intelligence/tests/`)  
> **Frontend Test Stack:** `Vitest` (`^5.1.2`), `@testing-library/react` (`^16.3.0`), `@testing-library/jest-dom`, `jsdom`, `Playwright`  
> **Scope:** Unit, API contract, rolled-back SQLAlchemy integration, SQL Server concurrency (`UPDLOCK, HOLDLOCK`), RBAC/security, intelligence engine & read-only `AgriRentDB` checks, mocked external adapters, and all 10 critical end-to-end scenarios.

---

## 1. Testing Principles & Non-Negotiable Rules

1. **Test Real Invariants, Not Mocks of Your Own Logic:** Pure pricing math, recommendation scoring, state-machine transitions, and SQLAlchemy `AgriRentDB` constraints (`CHECK`, `FK`, `UNIQUE`, filtered indexes, `RowVersion`) must be tested against real implementations—never stubbed away in integration suites.
2. **Database Immutability During Tests:** Integration tests run against `AgriRentDB` using rolled-back outer transactions (`SAVEPOINT` isolation) or isolated synthetic test rows cleaned up in `finally` blocks. Tests **never** mutate pre-seeded reference data (`auth.Roles`, `core.States`, `core.Districts`, `market.EquipmentCategories`, `agri.Crops`, `agri.CropOperations`, `agri.OperationEquipmentCategories`) and **never** execute `Base.metadata.create_all()` or `DROP TABLE`.
3. **External APIs Always Mocked in CI:** OpenWeatherMap, Google Gemini, Razorpay HTTP calls, AWS S3, and Cloud Voice STT/TTS are mocked via FastAPI dependency overrides or `respx` / `unittest.mock.AsyncMock` so tests are deterministic and require zero live third-party credentials.
4. **No Relaxed Assertions or Silent Skips:** Every failure path (validation `422`, unauthorized `401`, forbidden `403`, overlap `409`, invalid webhook HMAC, unconfigured adapter) is asserted explicitly. Tests that require SQL Server (`@pytest.mark.db`) fail loudly when DB tests are invoked without a reachable SQL Server rather than silently passing.

---

## 2. Test Directory Layout

```text
backend/
└── tests/
    ├── conftest.py                  # Engine, rolled-back Session SAVEPOINT fixture, httpx AsyncClient, mock adapters
    ├── factories.py                 # Deterministic SQLAlchemy test entity builders (Users, Addresses, Equipment, Bookings)
    ├── unit/
    │   ├── test_pricing.py          # Decimal calculations, BookingCharges mapping, GST/service fee/discount bounds
    │   ├── test_nl_search_schema.py # NlSearchFilters Pydantic v2 strictness (extra='forbid', SQL-injection rejection)
    │   ├── test_security_utils.py   # pwdlib Argon2id/bcrypt verify, JWT claims, Razorpay HMAC-SHA256 verification
    │   └── test_state_machines.py   # Bookings.Status & Equipment.Status allowed transitions
    ├── api/
    │   ├── test_health.py           # /api/v1/health & /api/v1/health/db
    │   ├── test_auth_rbac.py        # Register, login, refresh rotation, replay detection, lockout, RBAC dependencies
    │   ├── test_intelligence_api.py # Gateway tests (/api/v1/intelligence/* -> mocked httpx to intelligence/ :8001)
    │   └── test_weather_agri_api.py # KA/TN/KL context uncertainty disclosures & OpenWeatherMap attribution/fallback
    ├── integration/
    │   ├── test_database.py         # Live AgriRentDB connectivity (30 tables) & ORM mappings
    │   ├── test_db_constraints.py   # Live AgriRentDB CHECKs, filtered unique indexes, RowVersion optimistic concurrency
    │   ├── test_booking_flow.py     # End-to-end quote -> booking -> BookingCharges -> status history in rolled-back session
    │   └── test_webhooks_refunds.py # Razorpay HMAC + PaymentWebhookEvents idempotency + Refunds constraints
    └── concurrency/
        └── test_booking_overlap.py  # Parallel asyncio/threaded POST /bookings against SQL Server UPDLOCK, HOLDLOCK

intelligence/
└── tests/
    ├── test_health.py               # /api/v1/health & /api/v1/health/db -> read-only AgriRentDB (30 tables)
    └── test_engines.py              # NL parser, Paddy crop-operation lookup, deterministic pricing, KA/TN/KL, availability exclusion

frontend/
├── src/
│   ├── App.test.tsx                 # Existing Vitest suite (landing page, honest empty states, listings)
│   └── **/*.test.{ts,tsx}           # Component, hook, TanStack Query, and form validation unit tests
└── e2e/
    ├── auth-rbac.spec.ts            # Playwright login, refresh session, role-protected navigation
    ├── marketplace-booking.spec.ts  # Playwright search -> recommendation -> price breakdown -> booking checkout
    └── messaging-reviews.spec.ts    # Playwright WebSocket messaging & post-booking review flow
```

---

## 3. Backend & Intelligence Pytest Strategy (`backend/tests/` & `intelligence/tests/`)

### 3.1 `httpx` (`AsyncClient` / `TestClient`) + `pytest-asyncio`

- **Unit & API Tests** use `httpx.AsyncClient(transport=ASGITransport(app=app), base_url="http://test")` inside `@pytest.mark.asyncio` tests (or synchronous `fastapi.testclient.TestClient` for simple schema/header checks).
- **Adapter Overrides:** `conftest.py` overrides `get_weather_adapter`, `get_llm_adapter`, `get_payment_adapter`, `get_storage_adapter`, and `get_voice_adapter` via `app.dependency_overrides` with deterministic test doubles, verifying both normal responses and `UNCONFIGURED` / timeout failures.
- **Envelope & Header Assertions:** API tests verify the standard response envelope (`success`, `data` / `error`, `meta.requestId`), `X-Request-Id` echo, and FastAPI `422` validation structures.

### 3.2 SQLAlchemy `AgriRentDB` Integration Tests (Rolled-Back Sessions)

To test real SQL Server `T-SQL` queries, `CHECK` constraints, `FK` relationships, and `RowVersion` tokens without polluting `AgriRentDB`:

```python
# backend/tests/conftest.py (reference pattern)
import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session

@pytest.fixture(scope="session")
def db_engine():
    engine = create_engine(settings.TEST_DATABASE_URL, future=True)
    yield engine
    engine.dispose()

@pytest.fixture()
def db_session(db_engine):
    connection = db_engine.connect()
    outer_tx = connection.begin()
    session = Session(
        bind=connection,
        join_transaction_mode="create_savepoint",
    )
    try:
        yield session
    finally:
        session.close()
        outer_tx.rollback()
        connection.close()
```

- FastAPI routes under test receive `app.dependency_overrides[get_db] = lambda: db_session`.
- When a FastAPI service calls `db.commit()`, SQLAlchemy 2.x with `join_transaction_mode="create_savepoint"` commits only the nested `SAVEPOINT`, keeping everything inside `outer_tx` so `outer_tx.rollback()` restores `AgriRentDB` to its exact pre-test state.

### 3.3 Dedicated Multi-Connection Concurrency Tests (`UPDLOCK, HOLDLOCK`)

Because two concurrent HTTP requests testing SQL Server locking (`WITH (UPDLOCK, HOLDLOCK)`) **must** run on two independent database connections (an uncommitted savepoint on one connection cannot test lock contention against a second connection):

- `@pytest.mark.concurrency` tests create uniquely prefixed test rows (`Equipment`, `Users`, `Addresses`) committed cleanly in setup, run two parallel `asyncio.gather` / `ThreadPoolExecutor` `POST /api/v1/bookings` calls with overlapping `[StartAt, EndAt)` windows, assert **1 HTTP `201`** and **1 HTTP `409`**, and delete the created test rows (`BookingStatusHistory`, `BookingCharges`, `Bookings`, `EquipmentAvailabilityBlocks`, `Equipment`, `Addresses`, `UserRoles`, `Users`) in a `finally` cleanup block.

---

## 4. Frontend Testing Strategy (Vitest + Playwright)

### 4.1 Vitest + React Testing Library (`frontend/`)

Configured in [frontend/vite.config.ts](../frontend/vite.config.ts) (`environment: "jsdom"`, `setupFiles: "./src/setupTests.ts"`) and [frontend/package.json](../frontend/package.json) (`npm test` -> `vitest run`):

- **API Service Mocking:** Mock `@/services/*` (as established in [frontend/src/App.test.tsx](../frontend/src/App.test.tsx)) or intercept HTTP with `msw` to validate TanStack Query loading, honest empty states, error banners, and optimistic UI updates.
- **Role & Form Validation:** Test `<ProtectedRoute>` redirects, React Hook Form + Zod client validation matching FastAPI Pydantic constraints, deterministic quote breakdowns (rental days, deposit separation, GST line items), and KA/TN/KL uncertainty banners.
- **Type Safety Gate:** `npm run typecheck` (`tsc --noEmit`) must pass with zero errors alongside `vitest run`.

### 4.2 Playwright End-to-End Tests (`frontend/e2e/`)

- Executed against running Vite (`:3000`) + FastAPI (`:8000`) + local SQL Server `AgriRentDB` with isolated test user fixtures (`Farmer`, `EquipmentOwner`, `Admin`).
- Verifies real `httpOnly` cookie refresh across page reloads, WebSocket `/api/v1/ws` chat delivery, file upload flow, and booking checkout with the mock `PaymentAdapter`.

---

## 5. Coverage Matrix: All 10 Critical Scenarios

| # | Critical Scenario | Test Layers | `AgriRentDB` Tables & Endpoints | Required Setup & Assertions |
| :-: | :--- | :--- | :--- | :--- |
| **1** | **Auth Registration, Login, Refresh Rotation & Replay Detection** | API + DB Integration (`pytest`) | `auth.Users`, `auth.Roles`, `auth.UserRoles`, `auth.RefreshTokens`, `core.AuditLogs`<br>`POST /api/v1/auth/{register,login,refresh,logout}` | Register `Farmer` (verified `pwdlib` Argon2id hash + bcrypt legacy compatibility); login issues short-lived JWT + `httpOnly` refresh cookie (`TokenFamilyId`); `/refresh` rotates token (`ReplacedByTokenId`, `RevokedAt`); replaying the old revoked token returns `401`, revokes the entire `TokenFamilyId`, and logs `SECURITY` to `core.AuditLogs`; repeated bad passwords trigger `IsLocked`, `FailedLoginAttempts`, `LockoutEnd`. |
| **2** | **RBAC & Ownership / IDOR Enforcement** | API + DB Integration (`pytest`) | `auth.UserRoles`, `market.Equipment`, `communication.Conversations`, `communication.ConversationParticipants`<br>`PATCH /api/v1/equipment/{id}`, `/api/v1/admin/*`, `/api/v1/ws` | `Farmer` calling owner/admin endpoints receives `403`. `EquipmentOwner` A attempting `PATCH`/`DELETE` or availability block creation on `EquipmentOwner` B's equipment receives `403`/`404`. Non-participant attempting to read messages or join WebSocket room `conversation:{id}` is rejected. Stale `RowVersion` on `market.Equipment` update returns `409 Conflict`. |
| **3** | **Equipment Publishing, Primary Image & Availability Blocks** | DB Integration + API (`pytest`) | `market.Equipment`, `market.EquipmentImages`, `market.EquipmentAvailabilityBlocks`<br>`POST /api/v1/equipment`, `POST .../availability-blocks` | New equipment starts in `DRAFT` (`IsVerified = 0`); owner cannot self-set `IsVerified = 1`; setting two `IsPrimary = 1` images on one `EquipmentId` respects `UX_EquipmentImages_Primary` by demoting/failing safely; invalid dates (`EndAt <= StartAt`) violate `CK_AvailabilityBlocks_Date` (`422`); `MAINTENANCE` / `OWNER_BLOCK` windows block recommendations and bookings. |
| **4** | **Booking Concurrency Overlap Prevention (`UPDLOCK, HOLDLOCK`)** | Concurrency (`pytest` two-connection) | `booking.Bookings`, `booking.BookingStatusHistory`, `market.EquipmentAvailabilityBlocks`<br>`POST /api/v1/bookings` | Fire two concurrent `POST /api/v1/bookings` requests for the same `EquipmentId` and overlapping dates `[2026-08-01, 2026-08-04)`. Assert **exactly 1 returns `201 Created`** and **1 returns `409 Conflict`**; assert zero overlapping `PENDING`/`CONFIRMED`/`ONGOING`/`DISPUTED` rows exist; also assert duplicate `Idempotency-Key` returns the original `201`/`200` booking without creating a second row. |
| **5** | **Deterministic Rental Cost & Booking Reconciliation** | Unit + DB Integration (`pytest`) | `market.Equipment`, `booking.Bookings`, `booking.BookingCharges`<br>`POST /api/v1/intelligence/price-breakdown`, `POST /api/v1/bookings` | Verify `Decimal` arithmetic across multi-day rentals, `SecurityDeposit` (`IsRefundable = 1`), optional `DELIVERY`/`PICKUP`, `SERVICE_FEE`, configured `TAX`, and `DISCOUNT`. Assert `price-breakdown` totals equal persisted `Bookings.SubTotal`, `Bookings.SecurityDeposit`, `Bookings.TotalAmount`, and sum of `BookingCharges`; verify `RentalPricePerDay` is never modified and `CK_Bookings_Amounts` holds. |
| **6** | **Idempotent Razorpay Orders, HMAC Webhooks & Refunds** | API + DB Integration (`pytest` + mocked Razorpay) | `billing.PaymentOrders`, `billing.PaymentTransactions`, `billing.PaymentWebhookEvents`, `billing.Refunds`<br>`POST /api/v1/payments/orders`, `POST /api/v1/payments/webhooks/razorpay`, `POST /api/v1/refunds` | Valid `IdempotencyKey` prevents duplicate `PaymentOrders` (`UQ_PaymentOrders_IdempotencyKey`). Webhook with valid HMAC-SHA256 sets `SignatureVerified = 1`, records `PaymentTransactions` (`UX_PaymentTransactions_ProviderTransaction`), and transitions booking; replaying identical `(Provider, ProviderEventId)` hits `UQ_PaymentWebhookEvents_ProviderEvent` and returns `200` idempotently without duplicate transaction/booking writes; invalid HMAC fails with `401` and does not mutate booking state; refund obeys `CK_Refunds_Amount`. |
| **7** | **Explainable Recommendation & Availability Truthfulness** | Unit + API + DB Integration (`pytest`) | `agri.Crops`, `agri.CropOperations`, `agri.OperationEquipmentCategories`, `market.Equipment`, `market.EquipmentAvailabilityBlocks`, `booking.Bookings`<br>`POST /api/v1/intelligence/recommendations` | Query `Paddy (Rice)` + operation + dates + district (`Mandya`). Assert `DRAFT`, `PENDING_APPROVAL`, `UNAVAILABLE`, and `IsVerified = 0` listings are excluded; assert equipment with overlapping `Bookings` or `EquipmentAvailabilityBlocks` **never** appears in `recommendations[]` (`bookable: true`), appearing only in `unavailableAlternatives[]` when requested; assert `scoreBreakdown` components sum to `deterministicScore` with zero fabricated confidence labels. |
| **8** | **KA/TN/KL Agri Context & Weather Source Attribution** | API + Mocked External (`pytest` + `respx`) | `agri.*`, `core.States`, `core.Districts`<br>`GET /api/v1/agriculture/regions/{state_code}/context`, `GET /api/v1/weather/advisory` | Verify `KA` (13 seeded districts), `TN` (10), `KL` (9) return seasonal context; unseeded district returns `coverageStatus: "STATE_LEVEL_FALLBACK"` with non-empty `limitations[]`; unsupported crop triggers explicit uncertainty message; mocked OpenWeatherMap returns `source: "OpenWeatherMap"`, `observedAt`, `fetchedAt`, and sprayer/harvester warnings; unconfigured `OPENWEATHER_API_KEY` or OWM `500`/timeout returns `UNCONFIGURED`/`UNAVAILABLE` (`weather: null`), never fake `28°C` weather. |
| **9** | **NL Search SQL-Safety & Assistant Tool-Calling Guardrails** | Unit + API (`pytest` + mocked Gemini) | `market.Equipment`, `agri.*`, `booking.Bookings`<br>`POST /api/v1/intelligence/nl-search`, `POST /api/v1/assistant/chat` | Mock Gemini returning valid filter JSON, invalid extra keys, and SQL-injection string (`"'; DROP TABLE booking.Bookings; --"`): strict Pydantic v2 rejects invalid payloads and SQLAlchemy parameterizes all text filters; unconfigured `GEMINI_API_KEY` triggers `KEYWORD_FALLBACK`. For Assistant, verify max 4 tool rounds, strict Pydantic tool argument validation, server-side `current_user.user_id` injection (ignoring any LLM-supplied `userId`), and zero mutation of `booking.Bookings`. |
| **10** | **WebSockets, Verified Reviews, Disputes, Voice & E2E Flow** | API + Vitest + Playwright | `communication.Messages`, `engagement.Reviews`, `engagement.Disputes`, `core.AuditLogs`<br>`/api/v1/ws`, `/api/v1/reviews`, `/api/v1/disputes`, `/api/v1/voice/turn` | Verify WebSocket rejects unauthenticated handshake and persists valid participant messages to `communication.Messages`; `POST /api/v1/reviews` rejects `PENDING`/`CANCELLED` bookings (`409`/`403`) and succeeds after `COMPLETED`; `Disputes` status transitions write `core.AuditLogs`; `Voice` reports honest `UNCONFIGURED` / `TRANSCRIBED` states; Playwright executes public landing -> filter -> quote -> booking checkout smoke test. |

---

## 6. Test Execution Commands

### Backend (`backend/`)

```powershell
# Activate backend virtual environment
.\backend\.venv\Scripts\Activate.ps1

# 1. Fast unit & mocked API tests (no SQL Server required)
pytest tests/unit tests/api -v

# 2. Live AgriRentDB rolled-back integration tests (requires THEJAS\SQLEXPRESS reachable)
pytest tests/integration -m db -v

# 3. Concurrency overlap test (isolated two-connection test)
pytest tests/concurrency -m concurrency -v

# 4. Full suite with coverage gate
pytest --cov=app --cov-report=term-missing
```

### Intelligence Microservice (`intelligence/`)

```powershell
# Activate intelligence virtual environment
.\intelligence\.venv\Scripts\Activate.ps1

# Run intelligence health & engine verification suite against read-only AgriRentDB
pytest tests -v
```

### Frontend (`frontend/`)

```powershell
# Typecheck
npm run typecheck

# Vitest unit & component suite
npm test

# Production build check
npm run build

# Playwright E2E suite (after backend + frontend dev/preview servers are running)
npx playwright test
```
