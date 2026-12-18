# AgriRent API Conventions (`/api/v1`)

This document defines the REST API design, route catalog across all 18 backend modules, request/response envelopes, validation contracts, idempotency, concurrency control, and OpenAPI/Swagger plan for the AgriRent Node.js + Express + TypeScript backend backed by `AgriRentDB` (SQL Server via Prisma ORM) and Socket.IO.

---

## 1. Base URL, Versioning & Transport

- **REST Base Path:** `/api/v1`
- **Health & Readiness Probes (unversioned):**
  - `GET /health` — Lightweight process liveness check (`200 OK`).
  - `GET /ready` — Database (`AgriRentDB`) connectivity check (`200 OK` / `503 Service Unavailable`).
- **Interactive API Docs:** `GET /api/v1/docs` (Swagger UI) and `GET /api/v1/openapi.json` (disabled or admin-gated in production unless explicitly enabled).
- **Content Types:**
  - Standard requests & responses: `application/json; charset=utf-8`.
  - Webhook receiver (`/api/v1/payments/webhooks/razorpay`): raw request body (`express.raw`) required for HMAC verification before JSON parsing.
  - Voice audio upload (`/api/v1/voice/stt`, `/api/v1/voice/turn`): `multipart/form-data` (bounded audio file) or JSON metadata, depending on client capture mode.
  - Equipment images & owner documents: **Presigned S3 upload flow** (`POST .../upload-url` -> direct PUT to S3 or local-dev adapter -> `POST .../confirm`), avoiding large binary payloads through API workers.
- **Correlation & Tracing Headers:**
  - Request header: `X-Request-Id` (or `X-Correlation-Id`). If absent or not a valid UUID v4, the server generates a `crypto.randomUUID()`.
  - Response header: `X-Request-Id` echoed on every response and recorded in `core.AuditLogs.CorrelationId` (`uniqueidentifier`) and structured logs.

---

## 2. Standard Response Envelopes

Every REST endpoint returns one of three consistent JSON envelopes.

### 2.1 Single Resource / Action Success

```json
{
  "success": true,
  "data": {
    "equipmentId": "1042",
    "equipmentName": "Mahindra 575 DI Tractor"
  },
  "meta": {
    "requestId": "9f8b2d3a-4c12-4e7a-9b1f-1a2b3c4d5e6f",
    "timestamp": "2026-12-18T10:15:30.000Z"
  }
}
```

> **Note on `bigint` IDs:** SQL Server `AgriRentDB` primary keys are `bigint` (`UserId`, `EquipmentId`, `BookingId`, etc.). To prevent IEEE-754 precision loss in JavaScript/JSON clients, serialized IDs may be returned as JSON strings (or numeric strings validated by Zod) consistently across all endpoints.

### 2.2 Paginated Collection Success

```json
{
  "success": true,
  "data": [
    { "equipmentId": "1042", "equipmentName": "Mahindra 575 DI Tractor" }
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
    "timestamp": "2026-12-18T10:15:30.000Z"
  }
}
```

For real-time feeds (`messaging` messages, `notifications`), cursor-based pagination is supported via `pagination.nextCursor` and `pagination.hasMore`:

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
    "timestamp": "2026-12-18T10:15:30.000Z"
  }
}
```

### 2.3 Error Envelope

```json
{
  "success": false,
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Request validation failed",
    "details": [
      {
        "field": "body.startAt",
        "code": "invalid_date",
        "message": "startAt must be a valid ISO-8601 UTC timestamp in the future"
      }
    ],
    "requestId": "9f8b2d3a-4c12-4e7a-9b1f-1a2b3c4d5e6f",
    "timestamp": "2026-12-18T10:15:30.000Z"
  }
}
```

---

## 3. Pagination, Sorting & Filtering Conventions

| Query Parameter | Default | Bounds / Rules | Description |
| :--- | :--- | :--- | :--- |
| `page` | `1` | Integer `>= 1` | 1-indexed page number (offset pagination) |
| `limit` | `20` | Integer `1..100` | Items per page |
| `cursor` | — | Opaque ID/timestamp | Cursor for `messages` & `notifications` feeds |
| `sortBy` | Endpoint default | Strict Zod `z.enum([...])` | Whitelisted sortable column per resource |
| `sortOrder` | `desc` | `asc` \| `desc` | Sort direction |
| `q` | — | Trimmed string `<= 120` chars | Keyword search |

**Rules:**
- Every `sortBy` parameter **must** map through an explicit endpoint allowlist (e.g., `createdAt`, `rentalPricePerDay`, `equipmentName`) to a Prisma `orderBy` object. Arbitrary client field names are rejected with `422`.
- Date/time filters (`startAt`, `endAt`, `from`, `to`) use ISO-8601 UTC strings (`YYYY-MM-DDTHH:mm:ssZ`) mapped to SQL Server `datetime2(6)`.
- Common marketplace filters on `/api/v1/equipment`: `categoryId`, `stateId`, `districtId`, `condition`, `minPrice`, `maxPrice`, `startAt`, `endAt`, `isVerified`, `q`.

---

## 4. Zod Validation Error Format

All incoming `params`, `query`, and `body` payloads are parsed via a centralized Express middleware `validateRequest({ params?, query?, body? })` using Zod `.strict()` (or explicit stripping) schemas before controllers execute.

1. On `ZodError`, each `ZodIssue` is normalized into:
   - `field`: dot-joined source + path (e.g., `"body.phoneNumber"`, `"query.limit"`, `"params.bookingId"`).
   - `code`: Zod issue code (`"invalid_type"`, `"too_small"`, `"invalid_string"`, `"custom"`, etc.).
   - `message`: safe, user-facing validation message.
2. Validation errors return **`422 Unprocessable Entity`** with `error.code = "VALIDATION_ERROR"`.
3. Malformed JSON syntax errors from `express.json()` return **`400 Bad Request`** with `error.code = "MALFORMED_JSON"`.
4. Outbound response schemas are defined in Zod alongside request schemas (validated in development/test environments to prevent accidental PII or `PasswordHash` leakage).

---

## 5. `Idempotency-Key` Header & Optimistic Concurrency

### 5.1 `Idempotency-Key` Header

Required on mutation endpoints that create financial or booking state:
- `POST /api/v1/bookings`
- `POST /api/v1/payments/orders`
- `POST /api/v1/refunds`

**Specification:**
- Header name: `Idempotency-Key`
- Format: `16..100` URL-safe ASCII characters (recommended: UUID v4), matching `billing.PaymentOrders.IdempotencyKey` (`varchar(100)`).
- **Missing header** on required endpoints -> `400 Bad Request` (`IDEMPOTENCY_KEY_REQUIRED`).
- **Same key + identical request payload SHA-256 hash** (scoped to `(userId, method, path, key)`): returns the previously stored status code and JSON body with header `Idempotency-Replayed: true` without re-executing side effects.
- **Same key + different request payload hash**: returns `409 Conflict` (`IDEMPOTENCY_KEY_REUSE_MISMATCH`).
- **Concurrent in-flight request with same key**: returns `409 Conflict` (`IDEMPOTENCY_REQUEST_IN_PROGRESS`) with `Retry-After: 2`.
- **Persistence:** `billing.PaymentOrders` enforces `IdempotencyKey` directly in SQL Server; booking and refund idempotency keys are stored with a 24-hour TTL (database table or Redis/memory adapter in local dev, backed by DB transaction uniqueness where applicable).

### 5.2 Optimistic Concurrency (`RowVersion`)

Tables `auth.Users`, `auth.Roles`, `auth.RefreshTokens`, `core.Addresses`, `core.States`, `core.Districts`, `market.EquipmentCategories`, `market.Equipment`, `market.OwnerDocuments`, `booking.Bookings`, `billing.PaymentOrders`, and `engagement.Disputes` carry SQL Server `timestamp`/`rowversion` (`RowVersion`).

- Read responses include `version` (base64-encoded 8-byte `RowVersion`).
- `PATCH` / `PUT` / state-transition endpoints accept `If-Match: "<base64>"` header or `version` field in body.
- Updates verify `RowVersion` matches; a mismatch returns **`409 Conflict`** (`CONCURRENCY_CONFLICT`), instructing the client to refetch the latest record.

---

## 6. HTTP Status Codes

| Status | Meaning | Standard `error.code` Examples |
| :--- | :--- | :--- |
| `200 OK` | Read, update, or action completed | — |
| `201 Created` | Resource created (`Location` header set) | — |
| `204 No Content` | Successful delete/logout with empty body | — |
| `400 Bad Request` | Malformed JSON, missing `Idempotency-Key`, invalid webhook payload | `MALFORMED_JSON`, `IDEMPOTENCY_KEY_REQUIRED` |
| `401 Unauthorized` | Missing, expired, invalid, or revoked JWT / refresh token / invalid login | `UNAUTHORIZED`, `TOKEN_EXPIRED`, `INVALID_CREDENTIALS` |
| `403 Forbidden` | Authenticated but lacks role, ownership, active status, or verified email | `FORBIDDEN`, `ACCOUNT_LOCKED`, `EMAIL_NOT_VERIFIED` |
| `404 Not Found` | Resource ID/slug does not exist (or hidden to avoid cross-tenant enumeration) | `NOT_FOUND` |
| `409 Conflict` | Duplicate email/slug, date overlap double-booking, `RowVersion` conflict, invalid state transition | `CONFLICT`, `BOOKING_OVERLAP`, `CONCURRENCY_CONFLICT`, `INVALID_STATE_TRANSITION` |
| `413 Payload Too Large` | Request body or uploaded file exceeds size limit | `PAYLOAD_TOO_LARGE` |
| `415 Unsupported Media Type` | Disallowed `Content-Type` or file MIME/magic-byte type | `UNSUPPORTED_MEDIA_TYPE` |
| `422 Unprocessable Entity` | Zod schema or domain rule validation failure | `VALIDATION_ERROR` |
| `429 Too Many Requests` | Rate limit exceeded (`Retry-After` header included) | `RATE_LIMIT_EXCEEDED` |
| `500 Internal Server Error` | Unhandled server error (stack traces suppressed in prod) | `INTERNAL_ERROR` |
| `502 Bad Gateway` | Upstream dependency error (Razorpay, Gemini, OpenWeatherMap, S3) | `UPSTREAM_ERROR` |
| `503 Service Unavailable` | Database unavailable or external integration unconfigured when required | `SERVICE_UNAVAILABLE`, `INTEGRATION_UNCONFIGURED` |

---

## 7. Complete `/api/v1` Route Catalog (18 Modules)

Auth legend: **Public** (no JWT), **Auth** (any authenticated user), **Farmer**, **Owner** (`EquipmentOwner`), **Admin**, **Support**, **Webhook** (HMAC-verified).

### 7.1 `auth` — `/api/v1/auth`
| Method | Path | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/auth/register` | Public | Register `Farmer` or `EquipmentOwner` account in `auth.Users` & `auth.UserRoles` |
| `POST` | `/api/v1/auth/login` | Public | Authenticate, enforce lockout, return access JWT + `httpOnly` refresh cookie |
| `POST` | `/api/v1/auth/refresh` | Public (Cookie) | Rotate refresh token (`TokenFamilyId`) and issue new access JWT |
| `POST` | `/api/v1/auth/logout` | Auth / Cookie | Revoke current refresh token family |
| `POST` | `/api/v1/auth/logout-all` | Auth | Revoke all active `auth.RefreshTokens` for current user |
| `GET` | `/api/v1/auth/me` | Auth | Return current user identity, roles, verification & account flags |
| `POST` | `/api/v1/auth/verify-email` | Public | Verify email using token (pending `auth.EmailVerificationTokens`) |
| `POST` | `/api/v1/auth/resend-verification` | Auth / Public | Resend email verification link (rate-limited) |
| `POST` | `/api/v1/auth/forgot-password` | Public | Request password reset email (pending `auth.PasswordResetTokens`) |
| `POST` | `/api/v1/auth/reset-password` | Public | Reset password with valid token; revokes all refresh tokens |
| `POST` | `/api/v1/auth/change-password` | Auth | Change password using current password; revokes other sessions |

### 7.2 `users` — `/api/v1/users`
| Method | Path | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/users/me` | Auth | Get full profile (`auth.Users` + roles) |
| `PATCH` | `/api/v1/users/me` | Auth | Update `FirstName`, `LastName`, `PhoneNumber` (`RowVersion` checked) |
| `GET` | `/api/v1/users/me/addresses` | Auth | List user's `core.Addresses` |
| `POST` | `/api/v1/users/me/addresses` | Auth | Create address (`HOME`, `BUSINESS`, `PICKUP`, `DELIVERY`, `BILLING`, `OTHER`) |
| `PATCH` | `/api/v1/users/me/addresses/:addressId` | Auth (Owner) | Update own address |
| `DELETE` | `/api/v1/users/me/addresses/:addressId` | Auth (Owner) | Soft-deactivate own address (`IsActive = 0`) |
| `GET` | `/api/v1/users/me/saved-equipment` | Auth | List `engagement.SavedEquipment` |
| `POST` | `/api/v1/users/me/saved-equipment/:equipmentId` | Auth | Save/bookmark equipment |
| `DELETE` | `/api/v1/users/me/saved-equipment/:equipmentId` | Auth | Remove saved equipment |
| `GET` | `/api/v1/users/me/documents` | Owner | List own KYC documents (`market.OwnerDocuments`) |
| `POST` | `/api/v1/users/me/documents/upload-url` | Owner | Get presigned upload URL for `AADHAAR`, `PAN`, `DRIVING_LICENSE`, `BUSINESS_LICENSE`, `OWNERSHIP_PROOF`, `OTHER` |
| `POST` | `/api/v1/users/me/documents` | Owner | Register uploaded document (`StorageKey`, `DocumentUrl`, `VerificationStatus = PENDING`) |
| `GET` | `/api/v1/users/:userId/public` | Public | Public owner/farmer summary (name, verified badge, rating summary; no PII) |

### 7.3 `equipment` — `/api/v1/equipment`
| Method | Path | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/equipment` | Public | Paginated, filtered catalog search (`PUBLISHED` only for public) |
| `GET` | `/api/v1/equipment/mine` | Owner | List equipment owned by authenticated `EquipmentOwner` (all statuses) |
| `GET` | `/api/v1/equipment/:equipmentIdOrSlug` | Public | Detailed equipment view (specs, images, owner summary, category, address district/state) |
| `POST` | `/api/v1/equipment` | Owner | Create draft/pending equipment (`market.Equipment`) |
| `PATCH` | `/api/v1/equipment/:equipmentId` | Owner (Resource) | Update own equipment (`RowVersion` checked) |
| `POST` | `/api/v1/equipment/:equipmentId/submit` | Owner (Resource) | Transition `DRAFT`/`REJECTED` -> `PENDING_APPROVAL` |
| `PATCH` | `/api/v1/equipment/:equipmentId/status` | Owner (Resource) | Owner toggle `PUBLISHED` <-> `UNAVAILABLE` or `ARCHIVED` |
| `DELETE` | `/api/v1/equipment/:equipmentId` | Owner (Resource) | Archive equipment (`Status = ARCHIVED`) |
| `POST` | `/api/v1/equipment/:equipmentId/images/upload-url` | Owner (Resource) | Generate presigned S3 upload URL (`market.EquipmentImages`) |
| `POST` | `/api/v1/equipment/:equipmentId/images` | Owner (Resource) | Confirm uploaded image, set `DisplayOrder` / `IsPrimary` |
| `PATCH` | `/api/v1/equipment/:equipmentId/images/:imageId` | Owner (Resource) | Update `AltText`, `DisplayOrder`, or promote `IsPrimary` |
| `DELETE` | `/api/v1/equipment/:equipmentId/images/:imageId` | Owner (Resource) | Remove image record and delete S3 object |

### 7.4 `categories` — `/api/v1/categories`
| Method | Path | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/categories` | Public | List active `market.EquipmentCategories` (flat or nested `ParentCategoryId` tree) |
| `GET` | `/api/v1/categories/:categoryIdOrSlug` | Public | Get category details & active equipment count |
| `POST` | `/api/v1/categories` | Admin | Create equipment category |
| `PATCH` | `/api/v1/categories/:categoryId` | Admin | Update equipment category (`RowVersion` checked) |

### 7.5 `availability` — `/api/v1/equipment/:equipmentId/availability`
| Method | Path | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/equipment/:equipmentId/availability` | Public | Query blocked windows (`market.EquipmentAvailabilityBlocks`) and availability for `startAt`..`endAt` |
| `POST` | `/api/v1/equipment/:equipmentId/availability/blocks` | Owner (Resource) | Create `OWNER_BLOCK` or `MAINTENANCE` block (`EndAt > StartAt`) |
| `DELETE` | `/api/v1/availability-blocks/:blockId` | Owner (Resource) | Remove `OWNER_BLOCK`/`MAINTENANCE` (never `BOOKING` blocks directly) |

### 7.6 `bookings` — `/api/v1/bookings`
| Method | Path | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/bookings/quote` | Auth | Deterministic price & charge breakdown preview (`booking.BookingCharges` shape) |
| `POST` | `/api/v1/bookings` | Farmer / Auth | Create `PENDING` booking (`Idempotency-Key` required; `UPDLOCK, HOLDLOCK` overlap check) |
| `GET` | `/api/v1/bookings` | Auth | List bookings where user is `RenterId` or owning `Equipment.OwnerId` (role/filter scoped) |
| `GET` | `/api/v1/bookings/:bookingId` | Participant / Admin / Support | Booking detail + `BookingCharges` + `BookingStatusHistory` |
| `POST` | `/api/v1/bookings/:bookingId/confirm` | Owner (Resource) | Owner confirms `PENDING` -> `CONFIRMED` |
| `POST` | `/api/v1/bookings/:bookingId/reject` | Owner (Resource) | Owner rejects `PENDING` -> `REJECTED` (releases availability block) |
| `POST` | `/api/v1/bookings/:bookingId/start` | Owner (Resource) | Handover confirmed: `CONFIRMED` -> `ONGOING` |
| `POST` | `/api/v1/bookings/:bookingId/complete` | Owner (Resource) | Return inspected: `ONGOING` -> `COMPLETED` (`ActualReturnAt` set) |
| `POST` | `/api/v1/bookings/:bookingId/cancel` | Renter / Owner / Admin | Cancel `PENDING`/`CONFIRMED` -> `CANCELLED` (releases availability block) |

### 7.7 `payments` — `/api/v1/payments`
| Method | Path | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/payments/orders` | Renter (Booking) | Create Razorpay order + `billing.PaymentOrders` (`Idempotency-Key` required) |
| `POST` | `/api/v1/payments/verify` | Renter (Booking) | Verify Razorpay checkout `order_id`, `payment_id`, `signature` HMAC |
| `GET` | `/api/v1/payments/bookings/:bookingId` | Booking Participant / Admin | List payment orders & transactions (`billing.PaymentTransactions`) for booking |
| `POST` | `/api/v1/payments/webhooks/razorpay` | Webhook (HMAC) | Receive Razorpay webhook, verify `X-Razorpay-Signature`, record idempotently in `billing.PaymentWebhookEvents` |

### 7.8 `refunds` — `/api/v1/refunds`
| Method | Path | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/refunds` | Renter / Owner / Admin | Request refund (`billing.Refunds`, `Idempotency-Key` required) |
| `GET` | `/api/v1/refunds` | Auth | List user's refunds (or all for `Admin`/`Support`) |
| `GET` | `/api/v1/refunds/:refundId` | Participant / Admin / Support | Get refund status & provider reference |
| `POST` | `/api/v1/refunds/:refundId/process` | Admin | Trigger/retry provider refund execution |

### 7.9 `intelligence` — `/api/v1/intelligence`
| Method | Path | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/intelligence/recommendations` | Public / Auth | Explainable 10-step equipment recommendation pipeline (uses `agri.*`, availability, location, budget) |
| `POST` | `/api/v1/intelligence/price-breakdown` | Public / Auth | Deterministic transparent rental pricing breakdown from owner rate + duration + charges + tax |
| `POST` | `/api/v1/intelligence/nl-search` | Public / Auth | Gemini structured filter extraction -> strict Zod schema -> parameterized Prisma query |
| `GET` | `/api/v1/intelligence/market-benchmark` | Public / Auth | Descriptive SQL-aggregated market pricing statistics by category/district (no ML prediction) |

### 7.10 `agriculture` — `/api/v1/agriculture`
| Method | Path | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/agriculture/crops` | Public | List active `agri.Crops` (`CropType` filterable) |
| `GET` | `/api/v1/agriculture/crops/:cropId/operations` | Public | Ordered `agri.CropOperations` + mapped `agri.OperationEquipmentCategories` |
| `GET` | `/api/v1/agriculture/regions/:stateCode/context` | Public | Regional KA/TN/KL seasonal & crop-operation context with explicit coverage/limitation metadata |
| `GET` | `/api/v1/agriculture/states` | Public | List active `core.States` |
| `GET` | `/api/v1/agriculture/states/:stateId/districts` | Public | List active `core.Districts` for a state |

### 7.11 `weather` — `/api/v1/weather`
| Method | Path | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/weather/current` | Public / Auth | Current conditions (`lat`/`lon` or `districtId`) via server-side OpenWeatherMap adapter |
| `GET` | `/api/v1/weather/forecast` | Public / Auth | Short-term forecast with source attribution, `fetchedAt`, and field-operation advisory |
| `GET` | `/api/v1/weather/advisory` | Public / Auth | Rule-based agricultural scheduling advisory derived from verified OpenWeatherMap weather data |

### 7.12 `assistant` — `/api/v1/assistant`
| Method | Path | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/assistant/chat` | Auth (or gated Public) | Server-side Gemini tool-calling assistant with Zod-validated tool arguments & factual attribution |
| `GET` | `/api/v1/assistant/sessions/:sessionId` | Auth | Retrieve assistant session history and tool-grounded context |
| `DELETE` | `/api/v1/assistant/sessions/:sessionId` | Auth | Clear/reset assistant conversation context |

### 7.13 `voice` — `/api/v1/voice`
| Method | Path | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/voice/languages` | Public | Supported languages (`kn`, `ta`, `ml`, `en`) & active adapter capabilities |
| `POST` | `/api/v1/voice/stt` | Auth | Speech-to-text transcription for supported Indic/English audio |
| `POST` | `/api/v1/voice/tts` | Auth | Text-to-speech synthesis returning audio stream/URL |
| `POST` | `/api/v1/voice/turn` | Auth | End-to-end voice query -> intent/assistant -> localized speech response |

### 7.14 `messaging` — `/api/v1/conversations` (+ Socket.IO)
| Method | Path | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/conversations` | Auth | List conversations where user is an active participant (`communication.ConversationParticipants`) |
| `POST` | `/api/v1/conversations` | Auth | Create or retrieve `DIRECT`, `BOOKING`, or `SUPPORT` conversation |
| `GET` | `/api/v1/conversations/:conversationId/messages` | Participant | Cursor-paginated `communication.Messages` |
| `POST` | `/api/v1/conversations/:conversationId/messages` | Participant | Send `TEXT`, `IMAGE`, or `DOCUMENT` message (also broadcast via Socket.IO) |
| `POST` | `/api/v1/conversations/:conversationId/read` | Participant | Update `LastReadAt` for current user |
| `PATCH` | `/api/v1/messages/:messageId` | Sender | Edit own text message (`EditedAt` set) |
| `DELETE` | `/api/v1/messages/:messageId` | Sender / Admin | Soft-delete message (`DeletedAt` set) |

**Socket.IO Events (authenticated handshake):**
- Client -> Server: `conversation:join`, `conversation:leave`, `message:send`, `typing:start`, `typing:stop`
- Server -> Client: `message:new`, `message:updated`, `message:deleted`, `conversation:read`

### 7.15 `notifications` — `/api/v1/notifications` (+ Socket.IO)
| Method | Path | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/notifications` | Auth | Cursor-paginated `communication.Notifications` for current user |
| `GET` | `/api/v1/notifications/unread-count` | Auth | Unread count badge |
| `PATCH` | `/api/v1/notifications/:notificationId/read` | Owner | Mark notification `IsRead = 1`, `ReadAt = SYSUTCDATETIME()` |
| `POST` | `/api/v1/notifications/read-all` | Auth | Mark all unread notifications for current user as read |

**Socket.IO Events:** Server -> Client `notification:new` emitted only to authenticated room `user:<UserId>`.

### 7.16 `reviews` — `/api/v1/reviews`
| Method | Path | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/reviews` | Public | List visible reviews (`IsVisible = 1`) filtered by `equipmentId` or `revieweeId` |
| `POST` | `/api/v1/reviews` | Renter (Completed Booking) | Create `engagement.Reviews` (`Rating` 1..5, `ReviewerId <> RevieweeId`) |
| `PATCH` | `/api/v1/reviews/:reviewId/visibility` | Admin | Moderate review visibility (`IsVisible`) |

### 7.17 `disputes` — `/api/v1/disputes`
| Method | Path | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/disputes` | Booking Participant | Open dispute (`engagement.Disputes`, `OPEN`, `DisputeType`) |
| `GET` | `/api/v1/disputes` | Auth | List user's disputes (or all for `Admin`/`Support`) |
| `GET` | `/api/v1/disputes/:disputeId` | Participant / Admin / Support | View dispute details & evidence |
| `PATCH` | `/api/v1/disputes/:disputeId` | Participant / Admin / Support | Submit `EvidenceUrl` (participant) or assign/transition/resolve (`Admin`/`Support`) |

### 7.18 `admin` — `/api/v1/admin`
| Method | Path | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/admin/overview` | Admin / Support | Platform KPIs (users, pending KYC, pending equipment, open disputes, booking totals) |
| `GET` | `/api/v1/admin/users` | Admin / Support | Search/filter users (`auth.Users` + roles) |
| `PATCH` | `/api/v1/admin/users/:userId/status` | Admin | Activate/deactivate (`IsActive`), lock/unlock (`IsLocked`, `LockoutEnd`, `FailedLoginAttempts`) |
| `PUT` | `/api/v1/admin/users/:userId/roles` | Admin | Assign/remove roles (`auth.UserRoles`) with audit trail |
| `GET` | `/api/v1/admin/owner-documents` | Admin / Support | Pending KYC verification queue (`market.OwnerDocuments`) |
| `PATCH` | `/api/v1/admin/owner-documents/:documentId/verify` | Admin / Support | Set `VERIFIED` (`VerifiedBy`, `VerifiedAt`) or `REJECTED` (`RejectionReason`) |
| `GET` | `/api/v1/admin/equipment/pending` | Admin / Support | Moderation queue (`PENDING_APPROVAL`) |
| `PATCH` | `/api/v1/admin/equipment/:equipmentId/review` | Admin / Support | Approve (`PUBLISHED`, `IsVerified = 1`, `PublishedAt`), `REJECTED`, or `SUSPENDED` |
| `GET` | `/api/v1/admin/audit-logs` | Admin | Query `core.AuditLogs` by `userId`, `tableName`, `actionType`, `correlationId`, date range |
| `GET` | `/api/v1/admin/webhook-events` | Admin | Inspect `billing.PaymentWebhookEvents` (`FAILED`, `SignatureVerified`) |

---

## 8. OpenAPI / Swagger Plan

To prevent API documentation drift between Express controllers, Zod validators, and the React/TypeScript frontend:

1. **Zod-First Registry (`@asteasolutions/zod-to-openapi`):**
   - Each module defines schemas in `src/modules/<module>/<module>.validator.ts` using `.openapi('<SchemaName>')` metadata.
   - Each module registers its endpoints with an `OpenAPIRegistry` instance, linking the exact request `params`/`query`/`body` schemas and standard success/error envelopes.
2. **Generated Spec (`OpenAPI 3.1.0`):**
   - A build script (`npm run openapi:generate`) outputs `docs/openapi.json` (or `Backend/openapi.json`) without requiring a live database connection.
   - CI checks that the generated OpenAPI spec is valid and up to date with module validators.
3. **Runtime Serving (`swagger-ui-express`):**
   - In `development` and `staging`, `GET /api/v1/docs` serves Swagger UI with Bearer JWT security scheme (`bearerAuth`) and cookie auth documentation.
   - In `production`, Swagger UI is disabled by default (`ENABLE_API_DOCS=false`) or restricted behind `Admin` authentication.
4. **Frontend Type Synchronization:**
   - Frontend TypeScript API clients can generate types directly from the OpenAPI spec (`openapi-typescript`), guaranteeing compile-time alignment across all 18 modules.
