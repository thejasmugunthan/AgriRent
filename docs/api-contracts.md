# AgriRent API Contracts (`/api/v1`)

This document defines the REST and WebSocket API contracts for the AgriRent **Python FastAPI** backend (`backend/app/`, port `8000`) backed by **SQLAlchemy 2.x + pyodbc** on SQL Server `AgriRentDB` (`THEJAS\SQLEXPRESS`), and its internal `httpx` delegation to the dedicated **`intelligence/`** FastAPI microservice (`intelligence/app/`, port `8001`). It specifies response envelopes, Pydantic v2 validation schemas, pagination/filtering, `422` error normalization, `Idempotency-Key`, `RowVersion` optimistic concurrency, all `/api/v1` module routes, `/api/v1/ws`, OpenAPI-to-TypeScript generation, and Express-to-FastAPI compatibility notes.

---

## 1. Base URL, Versioning & Transport

- **REST Base Prefix:** `/api/v1` (mounted on FastAPI `APIRouter(prefix="/api/v1")`).
- **Health & Readiness Probes:**
  - `GET /api/v1/health` — Lightweight process liveness check (`200 OK`; verifies FastAPI worker responsiveness without touching SQL Server).
  - `GET /api/v1/health/db` — Database readiness check (`200 OK` / `503 Service Unavailable`; executes `SELECT DB_NAME(), COUNT(*) FROM sys.tables` against `AgriRentDB` via SQLAlchemy session).
- **Native WebSocket Endpoint:**
  - `WS /api/v1/ws` — Native FastAPI/Starlette WebSocket gateway for real-time messaging (`communication.Messages`) and notifications (`communication.Notifications`).
- **Interactive API Docs (FastAPI Built-in):**
  - `GET /api/v1/openapi.json` — Auto-generated OpenAPI 3.1.0 schema.
  - `GET /api/v1/docs` — Swagger UI (enabled in `development`/`staging`; disabled or `Admin`-gated in `production`).
  - `GET /api/v1/redoc` — ReDoc UI (same gating as `/api/v1/docs`).
- **Content Types:**
  - Standard requests and JSON responses: `application/json; charset=utf-8`.
  - Razorpay webhook receiver (`POST /api/v1/payments/webhooks/razorpay`): raw request bytes (`await request.body()`) verified against `X-Razorpay-Signature` before JSON parsing.
  - Voice audio endpoints (`POST /api/v1/voice/stt`, `POST /api/v1/voice/turn`): `multipart/form-data` (`UploadFile`, bounded size/MIME) or JSON metadata.
  - Equipment images and KYC documents: **Presigned S3 upload flow** (`POST .../upload-url` -> direct `PUT` to S3 or local-dev adapter -> `POST ...` confirmation), keeping large binary uploads off FastAPI worker threads.
- **Correlation & Tracing Headers:**
  - Inbound header: `X-Request-Id` (or `X-Correlation-Id`). If absent or not a valid UUID v4, middleware generates `str(uuid.uuid4())`.
  - Outbound header: `X-Request-Id` echoed on every HTTP response, bound to structured logs, and persisted to `core.AuditLogs.CorrelationId` (`uniqueidentifier`).

---

## 2. Pydantic v2 Request/Response Envelopes

All FastAPI Pydantic v2 models inherit from a shared base schema configured with `alias_generator=to_camel`, `populate_by_name=True`, and `from_attributes=True`:

```python
from datetime import datetime
from typing import Generic, TypeVar
from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel

T = TypeVar("T")

class CamelModel(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        from_attributes=True,
        str_strip_whitespace=True,
    )
```

> **Note on `bigint` IDs:** All 30 tables in `AgriRentDB` use `bigint IDENTITY(1,1)` primary keys (`UserId`, `EquipmentId`, `BookingId`, etc.). To avoid IEEE-754 precision loss in TypeScript/JavaScript clients (`Number.MAX_SAFE_INTEGER = 2^53 - 1`), primary/foreign keys are serialized as JSON strings (or `Annotated[str, ...]` / coerced from `int` or numeric `str` on input) consistently across response DTOs.

### 2.1 Single Resource / Action Success (`ApiResponse[T]`)

```json
{
  "success": true,
  "data": {
    "equipmentId": "1042",
    "equipmentName": "Mahindra 575 DI Tractor",
    "version": "AAAAAAAAB9E="
  },
  "meta": {
    "requestId": "9f8b2d3a-4c12-4e7a-9b1f-1a2b3c4d5e6f",
    "timestamp": "2026-12-18T10:15:30Z"
  }
}
```

### 2.2 Paginated Collection Success (`PaginatedResponse[T]`)

Used for catalog, booking, payment, review, dispute, and admin list endpoints:

```json
{
  "success": true,
  "data": [
    {
      "equipmentId": "1042",
      "equipmentName": "Mahindra 575 DI Tractor"
    }
  ],
  "pagination": {
    "page": 1,
    "limit": 20,
    "totalItems": 145,
    "totalPages": 8,
    "hasNextPage": true,
    "hasPrevPage": false
  },
  "meta": {
    "requestId": "9f8b2d3a-4c12-4e7a-9b1f-1a2b3c4d5e6f",
    "timestamp": "2026-12-18T10:15:30Z"
  }
}
```

### 2.3 Cursor-Paginated Feed Success (`CursorPaginatedResponse[T]`)

Used for real-time feeds (`GET /api/v1/conversations/{conversation_id}/messages`, `GET /api/v1/notifications`):

```json
{
  "success": true,
  "data": [],
  "pagination": {
    "limit": 30,
    "nextCursor": "5890",
    "hasMore": true
  },
  "meta": {
    "requestId": "9f8b2d3a-4c12-4e7a-9b1f-1a2b3c4d5e6f",
    "timestamp": "2026-12-18T10:15:30Z"
  }
}
```

### 2.4 Standard Error Envelope (`ErrorResponse`)

```json
{
  "success": false,
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Request validation failed",
    "details": [
      {
        "field": "body.startAt",
        "code": "datetime_from_date_parsing",
        "message": "startAt must be a valid ISO-8601 UTC timestamp in the future"
      }
    ],
    "requestId": "9f8b2d3a-4c12-4e7a-9b1f-1a2b3c4d5e6f",
    "timestamp": "2026-12-18T10:15:30Z"
  }
}
```

---

## 3. Pagination, Sorting & Filtering Conventions

FastAPI endpoints bind query parameters via dedicated Pydantic v2 / `Annotated[..., Query(...)]` dependency classes:

| Query Parameter | Default | Bounds / Validation | Description |
| :--- | :--- | :--- | :--- |
| `page` | `1` | `int >= 1` | 1-indexed page number (offset pagination) |
| `limit` | `20` | `int` in `1..100` | Items per page |
| `cursor` | `None` | Numeric ID / opaque cursor | Keyset cursor for `messages` & `notifications` |
| `sortBy` | Endpoint default | `Literal[...]` / `StrEnum` | Allowlisted sortable column per resource |
| `sortOrder` | `"desc"` | `Literal["asc", "desc"]` | Sort direction |
| `q` | `None` | `str` trimmed, `max_length=120` | Parameterized keyword search |

**Rules:**
- **Allowlisted Sorting:** Every `sortBy` enum maps through a Python `dict[SortField, ColumnElement]` to SQLAlchemy column objects. Unrecognized `sortBy` values fail Pydantic validation with `422`.
- **UTC Timestamps:** Date/time filters (`startAt`, `endAt`, `from`, `to`) require timezone-aware ISO-8601 UTC timestamps (`YYYY-MM-DDTHH:mm:ssZ`), normalized to UTC `datetime` and stored as SQL Server `datetime2(0)` (or `datetime2(3)` for `core.AuditLogs.CreatedAt`).
- **Marketplace Filters (`GET /api/v1/equipment`):** `categoryId`, `stateId`, `districtId`, `condition` (`NEW` | `EXCELLENT` | `GOOD` | `FAIR`), `minPrice`, `maxPrice`, `startAt`, `endAt`, `isVerified`, `q`.
- **Strict Input Models:** Request body models set `extra="forbid"` (`ConfigDict(extra="forbid")`) so unknown/unexpected fields (such as client-supplied `ownerId`, `isVerified`, or `role`) are rejected with `422`.

---

## 4. `422` Validation Error Format

FastAPI's default `RequestValidationError` returns `{"detail": [...]}`. AgriRent overrides this globally in `backend/app/core/exceptions.py` so every validation failure returns the standard `ErrorResponse` envelope with HTTP `422 Unprocessable Entity`:

1. **Registered Exception Handlers:**
   - `@app.exception_handler(RequestValidationError)` — normalizes FastAPI query/path/header/body Pydantic v2 errors.
   - `@app.exception_handler(ValidationError)` — normalizes service-layer Pydantic v2 validation errors (such as LLM tool-call or NL filter schema validation).
2. **Error Item Normalization:** Each Pydantic `ErrorDetails` dict (`loc`, `type`, `msg`) is transformed into:
   - `field`: dot-joined location tuple (e.g. `("body", "startAt")` -> `"body.startAt"`, `("query", "limit")` -> `"query.limit"`, `("path", "equipmentId")` -> `"path.equipmentId"`).
   - `code`: Pydantic v2 error `type` (e.g., `"missing"`, `"string_too_short"`, `"greater_than"`, `"extra_forbidden"`, `"value_error"`).
   - `message`: sanitized, human-readable `msg` (stripping internal stack traces or Python class names).
3. **Malformed JSON vs Schema Failure:**
   - Invalid JSON syntax (`json_invalid` in `RequestValidationError` `loc` or raw JSON parse failure) returns **`400 Bad Request`** with `error.code = "MALFORMED_JSON"`.
   - Syntactically valid JSON failing Pydantic field/type/constraint rules returns **`422 Unprocessable Entity`** with `error.code = "VALIDATION_ERROR"`.
4. **OpenAPI Error Schema Registration:** FastAPI `responses={422: {"model": ErrorResponse}, ...}` is attached globally so Swagger UI and `openapi-typescript` expose the exact normalized error contract instead of FastAPI's default `HTTPValidationError`.

---

## 5. `Idempotency-Key` Header & Optimistic Concurrency

### 5.1 `Idempotency-Key` Header

Required on state-creating booking and financial endpoints:
- `POST /api/v1/bookings`
- `POST /api/v1/payments/orders`
- `POST /api/v1/refunds`

**FastAPI Dependency (`require_idempotency_key`):**
- **Header Name:** `Idempotency-Key`
- **Format:** `16..100` URL-safe ASCII characters (`^[A-Za-z0-9._-]{16,100}$`, recommended UUID v4), matching `billing.PaymentOrders.IdempotencyKey` (`varchar(100)`, `UQ_PaymentOrders_IdempotencyKey`).
- **Missing or Invalid Format:** Returns `400 Bad Request` (`IDEMPOTENCY_KEY_REQUIRED`) or `422` (`VALIDATION_ERROR`).
- **Replay Match:** Same `(userId, method, path, Idempotency-Key)` with identical SHA-256 request body hash returns the stored status code and JSON response body with header `Idempotency-Replayed: true` without re-executing database writes or Razorpay calls.
- **Payload Mismatch:** Same key with a different request body SHA-256 hash returns `409 Conflict` (`IDEMPOTENCY_KEY_REUSE_MISMATCH`).
- **In-Flight Race:** Concurrent duplicate request while the first transaction is still executing returns `409 Conflict` (`IDEMPOTENCY_REQUEST_IN_PROGRESS`) with `Retry-After: 2`.
- **Persistence:** `billing.PaymentOrders` enforces key uniqueness directly in SQL Server via `UQ_PaymentOrders_IdempotencyKey`; booking and refund idempotency records use a 24-hour TTL store (Redis in multi-worker production, bounded thread-safe in-memory store in single-worker local dev) backed by SQL Server transaction uniqueness (`UQ_Bookings_BookingNumber`, `UQ_Refunds_RefundNumber`).

### 5.2 Optimistic Concurrency (`RowVersion`)

Twelve tables in `AgriRentDB` carry SQL Server `rowversion` (`timestamp`, 8 bytes):
`auth.Users`, `auth.Roles`, `auth.RefreshTokens`, `core.States`, `core.Districts`, `core.Addresses`, `market.EquipmentCategories`, `market.Equipment`, `market.OwnerDocuments`, `booking.Bookings`, `billing.PaymentOrders`, and `engagement.Disputes`.

- **Read DTOs:** Include `version: str` (base64-encoded 8-byte `RowVersion`, e.g., `"AAAAAAAAB9E="`).
- **Write Requests:** `PATCH` / `PUT` / booking transition endpoints accept `If-Match: "<base64>"` header or `version` field in the Pydantic body.
- **SQLAlchemy Enforcement:** `UPDATE ... WHERE <PkId> = :id AND RowVersion = :expected_row_version`. If `cursor.rowcount == 0` when the record exists, FastAPI returns **`409 Conflict`** (`CONCURRENCY_CONFLICT`), instructing the frontend to refetch and retry.

---

## 6. HTTP Status Codes

| Status | Meaning | Standard `error.code` Examples |
| :--- | :--- | :--- |
| `200 OK` | Read, update, or transition succeeded | — |
| `201 Created` | Resource created (`Location` header set) | — |
| `202 Accepted` | Async/enumeration-safe request accepted (e.g. `forgot-password`) | — |
| `204 No Content` | Successful delete or logout with empty body | — |
| `400 Bad Request` | Malformed JSON, missing `Idempotency-Key`, invalid webhook payload | `MALFORMED_JSON`, `IDEMPOTENCY_KEY_REQUIRED` |
| `401 Unauthorized` | Missing, expired, invalid, or revoked JWT / refresh cookie / credentials | `UNAUTHORIZED`, `TOKEN_EXPIRED`, `INVALID_CREDENTIALS` |
| `403 Forbidden` | Authenticated but lacks role, ownership, active flag, or verified email | `FORBIDDEN`, `ACCOUNT_LOCKED`, `EMAIL_NOT_VERIFIED` |
| `404 Not Found` | Resource ID/slug absent (or masked for cross-tenant protection) | `NOT_FOUND` |
| `409 Conflict` | Duplicate email/slug, booking overlap, `RowVersion` conflict, invalid state transition | `CONFLICT`, `BOOKING_OVERLAP`, `CONCURRENCY_CONFLICT`, `INVALID_STATE_TRANSITION` |
| `413 Content Too Large` | Request body or uploaded file exceeds size limit | `PAYLOAD_TOO_LARGE` |
| `415 Unsupported Media Type` | Disallowed `Content-Type`, MIME, or magic bytes | `UNSUPPORTED_MEDIA_TYPE` |
| `422 Unprocessable Entity` | Pydantic v2 schema or domain validation failure | `VALIDATION_ERROR` |
| `429 Too Many Requests` | Rate limit exceeded (`Retry-After` header included) | `RATE_LIMIT_EXCEEDED` |
| `500 Internal Server Error` | Unhandled server error (stack trace suppressed in prod) | `INTERNAL_ERROR` |
| `502 Bad Gateway` | Upstream dependency failure (`intelligence/` `:8001`, Razorpay, Gemini, OpenWeatherMap, S3) | `UPSTREAM_ERROR` |
| `503 Service Unavailable` | SQL Server unavailable, pending migration (`EmailVerificationTokens`), or required integration unconfigured | `SERVICE_UNAVAILABLE`, `FEATURE_PENDING_SCHEMA_MIGRATION`, `INTEGRATION_UNCONFIGURED` |

---

## 7. Complete `/api/v1` FastAPI Endpoint Catalog (15+ Modules)

Auth legend: **Public** (no JWT), **Auth** (any authenticated user), **Farmer**, **Owner** (`EquipmentOwner`), **Admin**, **Support**, **Webhook** (HMAC-verified).

> **Router Organization:** All 15 core modules (`auth`, `users`, `equipment`, `categories`, `availability`, `bookings`, `payments`, `refunds`, `messaging`, `notifications`, `reviews`, `disputes`, `agriculture`, `intelligence`, `admin`) plus the three specialized intelligence-domain routers (`weather`, `assistant`, `voice`) and health/WebSocket routers are mounted under `/api/v1` in `backend/app/api/v1/api.py`. Intelligence computation routes delegate internally via `httpx` to the standalone `intelligence/` FastAPI service (`:8001`).

### 7.1 `health` — `/api/v1/health`
| Method | Path | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/health` | Public | Process liveness probe (`{ status: "ok", version, timestamp }`) |
| `GET` | `/api/v1/health/db` | Public | SQL Server `AgriRentDB` readiness probe (`SELECT DB_NAME(), COUNT(*) FROM sys.tables`) |

### 7.2 `auth` — `/api/v1/auth`
| Method | Path | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/auth/register` | Public | Register `Farmer` or `EquipmentOwner` in `auth.Users` & `auth.UserRoles` |
| `POST` | `/api/v1/auth/login` | Public | Verify password (`pwdlib`), enforce lockout, issue access JWT + `httpOnly` refresh cookie |
| `POST` | `/api/v1/auth/refresh` | Public (Cookie) | Rotate refresh token (`auth.RefreshTokens.TokenFamilyId`) and issue new access JWT |
| `POST` | `/api/v1/auth/logout` | Auth / Cookie | Revoke current refresh token family (`USER_LOGOUT`) and clear cookie |
| `POST` | `/api/v1/auth/logout-all` | Auth | Revoke all active `auth.RefreshTokens` for current user (`LOGOUT_ALL`) |
| `GET` | `/api/v1/auth/me` | Auth | Current user profile, active roles, verification & lock flags |
| `POST` | `/api/v1/auth/verify-email` | Public | Verify email token (pending `auth.EmailVerificationTokens`; returns `503` if table absent) |
| `POST` | `/api/v1/auth/resend-verification` | Auth / Public | Resend verification token (rate-limited; returns `503` if table absent) |
| `POST` | `/api/v1/auth/forgot-password` | Public | Request password reset email (`202 Accepted` enumeration-safe; `503` if table absent) |
| `POST` | `/api/v1/auth/reset-password` | Public | Reset password with token, update `PasswordChangedAt`, revoke all refresh tokens |
| `POST` | `/api/v1/auth/change-password` | Auth | Verify current password, hash new password, revoke other sessions |

### 7.3 `users` — `/api/v1/users`
| Method | Path | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/users/me` | Auth | Full user profile (`auth.Users` + assigned `auth.Roles`) |
| `PATCH` | `/api/v1/users/me` | Auth | Update `FirstName`, `LastName`, `PhoneNumber` (`RowVersion` checked) |
| `GET` | `/api/v1/users/me/addresses` | Auth | List user's `core.Addresses` |
| `POST` | `/api/v1/users/me/addresses` | Auth | Create address (`HOME`, `BUSINESS`, `PICKUP`, `DELIVERY`, `BILLING`, `OTHER`) |
| `PATCH` | `/api/v1/users/me/addresses/{address_id}` | Auth (Owner) | Update own address (`RowVersion` checked) |
| `DELETE` | `/api/v1/users/me/addresses/{address_id}` | Auth (Owner) | Soft-deactivate own address (`IsActive = 0`) |
| `GET` | `/api/v1/users/me/saved-equipment` | Auth | List `engagement.SavedEquipment` |
| `POST` | `/api/v1/users/me/saved-equipment/{equipment_id}` | Auth | Bookmark equipment |
| `DELETE` | `/api/v1/users/me/saved-equipment/{equipment_id}` | Auth | Remove bookmark |
| `GET` | `/api/v1/users/me/documents` | Owner | List own KYC documents (`market.OwnerDocuments`) |
| `POST` | `/api/v1/users/me/documents/upload-url` | Owner | Generate presigned upload URL (`AADHAAR`, `PAN`, `DRIVING_LICENSE`, `BUSINESS_LICENSE`, `OWNERSHIP_PROOF`, `OTHER`) |
| `POST` | `/api/v1/users/me/documents` | Owner | Confirm uploaded KYC document (`VerificationStatus = PENDING`) |
| `GET` | `/api/v1/users/{user_id}/public` | Public | Public owner/farmer summary (name, verification badge, rating aggregate; no PII) |

### 7.4 `equipment` — `/api/v1/equipment`
| Method | Path | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/equipment` | Public | Paginated, filtered catalog (`Status = 'PUBLISHED'` only for public) |
| `GET` | `/api/v1/equipment/mine` | Owner | List equipment owned by authenticated `EquipmentOwner` (all statuses) |
| `GET` | `/api/v1/equipment/{equipment_id_or_slug}` | Public | Detailed listing (specs, images, owner summary, category, district/state) |
| `POST` | `/api/v1/equipment` | Owner | Create `DRAFT` or `PENDING_APPROVAL` listing (`market.Equipment`) |
| `PATCH` | `/api/v1/equipment/{equipment_id}` | Owner (Resource) | Update own equipment (`RowVersion` checked) |
| `POST` | `/api/v1/equipment/{equipment_id}/submit` | Owner (Resource) | Transition `DRAFT`/`REJECTED` -> `PENDING_APPROVAL` |
| `PATCH` | `/api/v1/equipment/{equipment_id}/status` | Owner (Resource) | Toggle `PUBLISHED` <-> `UNAVAILABLE` or `ARCHIVED` |
| `DELETE` | `/api/v1/equipment/{equipment_id}` | Owner (Resource) | Archive equipment (`Status = 'ARCHIVED'`) |
| `POST` | `/api/v1/equipment/{equipment_id}/images/upload-url` | Owner (Resource) | Request presigned upload URL (`market.EquipmentImages`) |
| `POST` | `/api/v1/equipment/{equipment_id}/images` | Owner (Resource) | Confirm upload, validate magic bytes, set `DisplayOrder`/`IsPrimary` |
| `PATCH` | `/api/v1/equipment/{equipment_id}/images/{image_id}` | Owner (Resource) | Update `AltText`, `DisplayOrder`, or promote `IsPrimary` |
| `DELETE` | `/api/v1/equipment/{equipment_id}/images/{image_id}` | Owner (Resource) | Delete image record and object storage file |

### 7.5 `categories` — `/api/v1/categories`
| Method | Path | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/categories` | Public | List active `market.EquipmentCategories` (flat or nested `ParentCategoryId` tree) |
| `GET` | `/api/v1/categories/{category_id_or_slug}` | Public | Category details + published equipment count |
| `POST` | `/api/v1/categories` | Admin | Create category |
| `PATCH` | `/api/v1/categories/{category_id}` | Admin | Update category (`RowVersion` checked) |

### 7.6 `availability` — `/api/v1/equipment/{equipment_id}/availability`
| Method | Path | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/equipment/{equipment_id}/availability` | Public | Query `market.EquipmentAvailabilityBlocks` and open slots for `startAt`..`endAt` |
| `POST` | `/api/v1/equipment/{equipment_id}/availability/blocks` | Owner (Resource) | Create `OWNER_BLOCK` or `MAINTENANCE` block (`EndAt > StartAt`) |
| `DELETE` | `/api/v1/availability-blocks/{block_id}` | Owner (Resource) | Remove owner-created block (`BOOKING` blocks cannot be deleted directly) |

### 7.7 `bookings` — `/api/v1/bookings`
| Method | Path | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/bookings/quote` | Auth | Deterministic price & charge breakdown preview (`booking.BookingCharges` shape) |
| `POST` | `/api/v1/bookings` | Farmer / Auth | Create `PENDING` booking (`Idempotency-Key` required; `UPDLOCK, HOLDLOCK` conflict lock) |
| `GET` | `/api/v1/bookings` | Auth | List bookings where caller is `RenterId` or owning `Equipment.OwnerId` |
| `GET` | `/api/v1/bookings/{booking_id}` | Participant / Admin / Support | Booking detail + `BookingCharges` + `BookingStatusHistory` |
| `POST` | `/api/v1/bookings/{booking_id}/confirm` | Owner (Resource) | Owner transitions `PENDING` -> `CONFIRMED` |
| `POST` | `/api/v1/bookings/{booking_id}/reject` | Owner (Resource) | Owner transitions `PENDING` -> `REJECTED` and releases `BOOKING` block |
| `POST` | `/api/v1/bookings/{booking_id}/start` | Owner (Resource) | Handover confirmed: `CONFIRMED` -> `ONGOING` |
| `POST` | `/api/v1/bookings/{booking_id}/complete` | Owner (Resource) | Return inspected: `ONGOING` -> `COMPLETED` (`ActualReturnAt` set) |
| `POST` | `/api/v1/bookings/{booking_id}/cancel` | Renter / Owner / Admin | Cancel `PENDING`/`CONFIRMED` -> `CANCELLED` and release `BOOKING` block |

### 7.8 `payments` — `/api/v1/payments`
| Method | Path | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/payments/orders` | Renter (Booking) | Create Razorpay order + `billing.PaymentOrders` (`Idempotency-Key` required) |
| `POST` | `/api/v1/payments/verify` | Renter (Booking) | Verify Razorpay checkout `orderId`, `paymentId`, `signature` HMAC-SHA256 |
| `GET` | `/api/v1/payments/bookings/{booking_id}` | Participant / Admin | List `billing.PaymentOrders` & `billing.PaymentTransactions` for booking |
| `POST` | `/api/v1/payments/webhooks/razorpay` | Webhook (HMAC) | Verify `X-Razorpay-Signature`, record idempotently in `billing.PaymentWebhookEvents` |

### 7.9 `refunds` — `/api/v1/refunds`
| Method | Path | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/refunds` | Renter / Owner / Admin | Request refund (`billing.Refunds`, `Idempotency-Key` required) |
| `GET` | `/api/v1/refunds` | Auth | List user's refunds (or all for `Admin`/`Support`) |
| `GET` | `/api/v1/refunds/{refund_id}` | Participant / Admin / Support | Get refund status & provider reference |
| `POST` | `/api/v1/refunds/{refund_id}/process` | Admin | Trigger/retry Razorpay refund execution |

### 7.10 `messaging` — `/api/v1/conversations`
| Method | Path | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/conversations` | Auth | List conversations where user is active in `communication.ConversationParticipants` |
| `POST` | `/api/v1/conversations` | Auth | Create or retrieve `DIRECT`, `BOOKING`, or `SUPPORT` conversation |
| `GET` | `/api/v1/conversations/{conversation_id}/messages` | Participant | Cursor-paginated `communication.Messages` |
| `POST` | `/api/v1/conversations/{conversation_id}/messages` | Participant | Persist `TEXT`/`IMAGE`/`DOCUMENT` message and broadcast over `/api/v1/ws` |
| `POST` | `/api/v1/conversations/{conversation_id}/read` | Participant | Update `LastReadAt` for caller |
| `PATCH` | `/api/v1/messages/{message_id}` | Sender | Edit own text message (`EditedAt` set) |
| `DELETE` | `/api/v1/messages/{message_id}` | Sender / Admin | Soft-delete message (`DeletedAt` set) |

### 7.11 `notifications` — `/api/v1/notifications`
| Method | Path | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/notifications` | Auth | Cursor-paginated `communication.Notifications` for caller |
| `GET` | `/api/v1/notifications/unread-count` | Auth | Unread notification count |
| `PATCH` | `/api/v1/notifications/{notification_id}/read` | Owner | Mark notification `IsRead = 1`, `ReadAt = SYSUTCDATETIME()` |
| `POST` | `/api/v1/notifications/read-all` | Auth | Mark all unread notifications for caller as read |

### 7.12 `reviews` — `/api/v1/reviews`
| Method | Path | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/reviews` | Public | List visible reviews (`IsVisible = 1`) filtered by `equipmentId` or `revieweeId` |
| `POST` | `/api/v1/reviews` | Renter (`COMPLETED` Booking) | Create `engagement.Reviews` (`Rating` `1..5`, `ReviewerId <> RevieweeId`) |
| `PATCH` | `/api/v1/reviews/{review_id}/visibility` | Admin | Moderate review visibility (`IsVisible`) |

### 7.13 `disputes` — `/api/v1/disputes`
| Method | Path | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/disputes` | Booking Participant | Open dispute (`engagement.Disputes`, `OPEN`, `DisputeType`) |
| `GET` | `/api/v1/disputes` | Auth | List user's disputes (or all for `Admin`/`Support`) |
| `GET` | `/api/v1/disputes/{dispute_id}` | Participant / Admin / Support | Dispute details & evidence |
| `PATCH` | `/api/v1/disputes/{dispute_id}` | Participant / Admin / Support | Submit `EvidenceUrl` (participant) or assign/transition/resolve (`Admin`/`Support`) |

### 7.14 `agriculture` — `/api/v1/agriculture`
| Method | Path | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/agriculture/crops` | Public | List active `agri.Crops` (`CropType` filterable) |
| `GET` | `/api/v1/agriculture/crops/{crop_id}/operations` | Public | Ordered `agri.CropOperations` + `agri.OperationEquipmentCategories` |
| `GET` | `/api/v1/agriculture/regions/{state_code}/context` | Public | Regional KA/TN/KL seasonal & crop-operation context with coverage/uncertainty disclosure |
| `GET` | `/api/v1/agriculture/states` | Public | List active `core.States` |
| `GET` | `/api/v1/agriculture/states/{state_id}/districts` | Public | List active `core.Districts` for a state |

### 7.15 `intelligence` (plus `weather`, `assistant`, `voice`)
| Method | Path | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/intelligence/search` | Public / Auth | Frontend intelligent search endpoint; `backend/` delegates via `httpx` to `intelligence/` (`:8001` `POST /api/v1/search`) returning `interpretedQuery` + `recommendations` |
| `POST` | `/api/v1/intelligence/recommendations` | Public / Auth | Explainable 10-step equipment recommendation pipeline (delegated to `intelligence/` `:8001` `POST /api/v1/recommend`) |
| `POST` | `/api/v1/intelligence/price-breakdown` | Public / Auth | Deterministic rental cost calculation from owner rate + duration + charges + tax (`intelligence/` `POST /api/v1/pricing/estimate`) |
| `POST` | `/api/v1/intelligence/nl-search` | Public / Auth | Structured/LLM-assisted query -> Pydantic filter validation (`intelligence/` `POST /api/v1/search/parse`) -> parameterized SQLAlchemy search |
| `GET` | `/api/v1/intelligence/market-benchmark` | Public / Auth | Descriptive SQL-aggregated pricing stats by category/district (no ML prediction) |
| `GET` | `/api/v1/weather/current` | Public / Auth | Server-side current weather (`lat`/`lon` or `districtId`) with `source` & `fetchedAt` |
| `GET` | `/api/v1/weather/forecast` | Public / Auth | Short-term forecast with source attribution and timestamp |
| `GET` | `/api/v1/weather/advisory` | Public / Auth | Field-operation scheduling advisory derived from verified weather data |
| `POST` | `/api/v1/assistant/chat` | Auth | Server-side Gemini tool-calling assistant with Pydantic tool validation |
| `GET` | `/api/v1/assistant/sessions/{session_id}` | Auth | Retrieve assistant session history and tool-grounded metadata |
| `DELETE` | `/api/v1/assistant/sessions/{session_id}` | Auth | Clear/reset assistant session context |
| `GET` | `/api/v1/voice/languages` | Public | Supported languages (`kn`, `ta`, `ml`, `en`) & active STT/TTS adapter status |
| `POST` | `/api/v1/voice/stt` | Auth | Speech-to-text transcription for supported Indic/English audio |
| `POST` | `/api/v1/voice/tts` | Auth | Text-to-speech synthesis returning audio stream/URL |
| `POST` | `/api/v1/voice/turn` | Auth | End-to-end voice query -> intent/assistant -> localized speech response |

> **Internal `intelligence/` Microservice Routes (`http://127.0.0.1:8001/api/v1`):** `GET /health`, `GET /health/db`, `POST /recommend`, `POST /search/parse`, `POST /search`, `POST /pricing/estimate`, and `GET /agriculture/context`. Not exposed directly to browsers; consumed internally by `backend/` via `httpx`.

### 7.16 `admin` — `/api/v1/admin`
| Method | Path | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/admin/overview` | Admin / Support | Platform KPIs (users, pending KYC, pending equipment, open disputes, bookings) |
| `GET` | `/api/v1/admin/users` | Admin / Support | Search/filter `auth.Users` + roles |
| `PATCH` | `/api/v1/admin/users/{user_id}/status` | Admin | Activate/deactivate (`IsActive`), lock/unlock (`IsLocked`, `LockoutEnd`) |
| `PUT` | `/api/v1/admin/users/{user_id}/roles` | Admin | Assign/remove roles (`auth.UserRoles`) with `core.AuditLogs` entry |
| `GET` | `/api/v1/admin/owner-documents` | Admin / Support | Pending KYC verification queue (`market.OwnerDocuments`) |
| `PATCH` | `/api/v1/admin/owner-documents/{document_id}/verify` | Admin / Support | Set `VERIFIED` (`VerifiedBy`, `VerifiedAt`) or `REJECTED` (`RejectionReason`) |
| `GET` | `/api/v1/admin/equipment/pending` | Admin / Support | Equipment moderation queue (`PENDING_APPROVAL`) |
| `PATCH` | `/api/v1/admin/equipment/{equipment_id}/review` | Admin / Support | Approve (`PUBLISHED`, `IsVerified = 1`, `PublishedAt`), `REJECTED`, or `SUSPENDED` |
| `GET` | `/api/v1/admin/audit-logs` | Admin | Query `core.AuditLogs` by `userId`, `tableName`, `actionType`, `correlationId`, date range |
| `GET` | `/api/v1/admin/webhook-events` | Admin | Inspect `billing.PaymentWebhookEvents` (`FAILED`, `SignatureVerified`) |

---

## 8. Native FastAPI WebSocket Contract (`/api/v1/ws`)

The legacy Socket.IO server in `backend/server.js` is replaced by a native Starlette/FastAPI WebSocket endpoint at `/api/v1/ws` using JSON frames validated by Pydantic v2 discriminated unions.

### 8.1 Connection & Authentication Handshake

Because browser `WebSocket` constructors cannot attach arbitrary `Authorization` headers and passing JWTs in URL query strings risks leaking tokens into proxy/access logs:

1. Client connects to `wss://<host>/api/v1/ws` (server first validates the `Origin` header against `CORS_ALLOWED_ORIGINS` before calling `await websocket.accept()`).
2. Immediately after connection, the client must send an `auth` frame within **5 seconds** (or the server closes with WebSocket code `4401`):
   ```json
   { "type": "auth", "token": "<jwt_access_token>" }
   ```
3. Server verifies the JWT via `python-jose` and checks `auth.Users` (`IsActive = 1`, `IsLocked = 0`, `PasswordChangedAt`). On success, it registers the socket under `user:{userId}` and replies:
   ```json
   { "type": "auth:ok", "userId": "10024" }
   ```

### 8.2 Client -> Server & Server -> Client Event Frames

| Direction | `type` | Payload Fields | Authorization & Persistence Rules |
| :--- | :--- | :--- | :--- |
| Client -> Server | `conversation:join` | `{ "conversationId": "42" }` | Server queries `communication.ConversationParticipants` (`IsActive = 1 AND LeftAt IS NULL`); rejects non-participants with `error` (`FORBIDDEN`). |
| Client -> Server | `conversation:leave` | `{ "conversationId": "42" }` | Unsubscribes socket from `conversation:42`. |
| Client -> Server | `message:send` | `{ "conversationId": "42", "messageType": "TEXT", "messageContent": "...", "attachmentUrl": null }` | Validated with Pydantic v2, persisted to `communication.Messages` first, then fanned out to `conversation:42`. |
| Client -> Server | `typing:start` / `typing:stop` | `{ "conversationId": "42" }` | Requires active room membership; ephemeral broadcast only. |
| Client -> Server | `ping` | `{}` | Application-level heartbeat; server responds `pong`. |
| Server -> Client | `message:new` / `message:updated` / `message:deleted` | `{ "conversationId": "42", "message": { ... } }` | Delivered only to authenticated participants joined to `conversation:42`. |
| Server -> Client | `conversation:read` | `{ "conversationId": "42", "userId": "10024", "lastReadAt": "..." }` | Broadcast to conversation participants. |
| Server -> Client | `notification:new` | `{ "notification": { ... } }` | Delivered strictly to sockets registered under `user:{targetUserId}`. |
| Server -> Client | `error` | `{ "code": "FORBIDDEN", "message": "..." }` | Sent on invalid frame, rate-limit hit, or unauthorized room join. |

---

## 9. OpenAPI -> TypeScript Contract Workflow

FastAPI derives OpenAPI 3.1.0 directly from router signatures, `response_model` declarations, `responses={...}` metadata, and Pydantic v2 schemas—eliminating separate manual Swagger specs:

1. **Python Export Command (No Live DB Required):**
   - `backend/app/scripts/export_openapi.py` imports the FastAPI `app` object (skipping lifespan DB warmup) and writes deterministic OpenAPI JSON to `backend/openapi.json` (or stdout).
2. **TypeScript Generation (`frontend/`):**
   - Run `npx openapi-typescript ../backend/openapi.json -o src/types/api.generated.ts` via an npm script (`npm run api:types`).
   - Frontend `services/` hooks (`@tanstack/react-query` + typed `fetch` wrapper) import `paths` and `components["schemas"]` directly from `src/types/api.generated.ts`.
3. **CI Drift Gate:**
   - CI regenerates `openapi.json` from `backend/app` and runs `openapi-typescript`, failing the build if `src/types/api.generated.ts` is out of sync with FastAPI Pydantic v2 models.
4. **Production Exposure:**
   - `openapi_url`, `docs_url`, and `redoc_url` are set to `None` when `APP_ENV == "production"` unless explicitly enabled behind `Admin` auth.

---

## 10. Express-to-FastAPI Compatibility Notes

During progressive migration, the legacy Express server (`backend/server.js`, port `5000`) continues serving `/api/*` while FastAPI (`backend/app/main.py`, port `8000`) serves `/api/v1/*` behind the Vite dev proxy (`/api/v1` -> `:8000`, `/api` -> `:5000`). Once all modules reach parity, `/api/*` and Express are retired.

### 10.1 Endpoint Mapping Table

| Legacy Express Route (`backend/routes/*.js`) | Target FastAPI `/api/v1` Route | Key Behavioral & Contract Changes |
| :--- | :--- | :--- |
| `POST /api/auth/register` (`authRoutes.js`) | `POST /api/v1/auth/register` | Splits `name` into `firstName` + `lastName`; restricts self-signup to `Farmer`/`EquipmentOwner`; uses Argon2id (`pwdlib`); returns `201`. |
| `POST /api/auth/login` (`authRoutes.js`) | `POST /api/v1/auth/login` | Returns 15-min JWT + `httpOnly` `agrirent_rt` cookie (replaces 7-day static JWT); enforces DB lockout (`IsLocked`/`LockoutEnd`). |
| `GET/PUT /api/auth/profile/:userId` (`authRoutes.js`) | `GET/PATCH /api/v1/users/me` | Caller identity taken from verified JWT (`get_current_user`) instead of untrusted `:userId` param; `PATCH` checks `RowVersion`. |
| `GET /api/machines`, `GET /api/machines/:id` (`machineRoutes.js`) | `GET /api/v1/equipment`, `GET /api/v1/equipment/{id_or_slug}` | Returns `PaginatedResponse`, SQL Server `EquipmentId` instead of Mongo `_id`, filters public reads to `Status = 'PUBLISHED'`. |
| `GET /api/machines/owner/:ownerId` (`machineRoutes.js`) | `GET /api/v1/equipment/mine` | Derives `OwnerId` from JWT (`EquipmentOwner` role) instead of URL param. |
| `POST/PUT/DELETE /api/machines` (`machineRoutes.js`) | `POST/PATCH/DELETE /api/v1/equipment` + `.../images/*` | Separates JSON metadata from presigned image uploads; enforces `Equipment.OwnerId == current_user.user_id`. |
| `POST /api/machines/rate-machine/:machineId` (`machineRoutes.js`) | `POST /api/v1/reviews` | Requires `COMPLETED` booking (`booking.Bookings`) rather than arbitrary unverified rating posts. |
| `POST /api/rentals`, `GET /api/rentals/booked/:machineId` (`rentalRoutes.js`) | `POST /api/v1/bookings`, `GET /api/v1/equipment/{id}/availability` | Adds `Idempotency-Key` and `WITH (UPDLOCK, HOLDLOCK)` overlap prevention; replaces `my/:renterId` and `owner/:ownerId/*` with JWT-scoped `GET /api/v1/bookings`. |
| `PATCH /api/rentals/complete\|cancel\|extend\|status` (`rentalRoutes.js`) | `POST /api/v1/bookings/{id}/confirm\|reject\|start\|complete\|cancel` | Explicit action endpoints with role/state-machine checks and immutable `booking.BookingStatusHistory` rows. |
| `GET/POST /api/rentals/owner\|renter/:id/analytics` (`rentalRoutes.js`) | `GET /api/v1/bookings` + `GET /api/v1/admin/overview` | Role-scoped summary projections from SQL Server `booking.Bookings` and `billing.*`. |
| `POST /api/price/predict` (`priceRoutes.js`) | `POST /api/v1/intelligence/price-breakdown` & `POST /api/v1/bookings/quote` | Retires legacy ML heuristic (`priceController.js`); computes deterministic breakdown from owner `RentalPricePerDay`, duration, `BookingCharges`, and tax config. |
| `GET /api/chat/:rentalId`, `POST /api/chat/send`, `/:rentalId/seen` (`chatRoutes.js`) | `/api/v1/conversations/*` + `WS /api/v1/ws` | Replaces unauthenticated Socket.IO rooms (`join-room`, `chat:message`) with `communication.ConversationParticipants`-authorized REST + native WebSockets. |
| `POST /api/upload/profile` & `/uploads` (`uploadRoutes.js`) | `POST /api/v1/users/me/documents/upload-url` & `.../images/upload-url` | Replaces public local `multer` disk uploads with presigned S3 / validated local-adapter uploads + magic-byte checks. |

### 10.2 Breaking Differences Frontend Clients Must Adopt

1. **No Untrusted IDs in URLs:** Legacy Express endpoints accepted `:userId`, `:ownerId`, or `:renterId` without verifying caller identity. FastAPI derives caller identity solely from the verified `Authorization: Bearer <token>` JWT.
2. **Envelope & ID Format:** Legacy Express returned `{ success, user }` or raw arrays with MongoDB `_id`. FastAPI returns `{ success, data, pagination?, meta }` with string-serialized SQL Server `bigint` IDs and `version` (`RowVersion`) tokens.
3. **Strict Validation (`422`):** Unknown body keys are rejected (`extra="forbid"`), dates must be ISO-8601 UTC, and phone numbers must follow E.164 (`+[1-9][0-9]{7,15}`).
4. **Native WebSocket Frames:** Frontend replaces `socket.io-client` calls (`join-room`, `chat:message`) with standard `WebSocket` JSON frames on `/api/v1/ws` including the post-connect `auth` frame.
