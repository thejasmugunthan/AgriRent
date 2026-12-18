# AgriRent Security Architecture & Controls

This document defines the application, data, transport, integration, and operational security controls for the AgriRent **Python FastAPI** backend (`Backend/app/`), native WebSockets (`/api/v1/ws`), and **SQL Server `AgriRentDB`** (`THEJAS\SQLEXPRESS`) accessed via **SQLAlchemy 2.x + pyodbc**.

---

## 1. Legacy Risk Remediation Baseline

The legacy prototype (`Backend/server.js`, `Backend/middleware/authMiddleware.js`, `Backend/routes/*`, `frontend/src/api/weatherApi.js`) contained critical security gaps eliminated by this architecture:

| Legacy Component | Identified Vulnerability | FastAPI Security Control |
| :--- | :--- | :--- |
| `Backend/middleware/authMiddleware.js` | Checked header presence only; never verified JWT signatures or account state | `python-jose` JWT verification + `auth.Users` (`IsActive`, `IsLocked`, `PasswordChangedAt`) + `require_roles(...)` |
| `Backend/server.js` | Open `cors()` (`*`) on Express & Socket.IO; unauthenticated `io.on("connection")` & arbitrary `join-room` | Strict `CORS_ALLOWED_ORIGINS` allowlist, WebSocket `Origin` + JWT handshake, `communication.ConversationParticipants` checks |
| `Backend/server.js` (`/uploads`) & `uploadRoutes.js` | Unvalidated `multer` disk uploads + public `express.static("uploads")` | S3 presigned URLs (or private local-dev adapter), magic-byte/MIME validation, UUID `StorageKey`, private KYC/chat access |
| `frontend/src/api/weatherApi.js` | Client-side OpenWeatherMap key (`REACT_APP_OPENWEATHER_KEY`) | Server-side weather adapter behind `/api/v1/weather/*` |
| `Backend/routes/authRoutes.js`, `machineRoutes.js`, `rentalRoutes.js` | Trusted `:userId`, `:ownerId`, `:renterId` URL params without ownership checks | Server-side IDOR enforcement deriving actor exclusively from `current_user.user_id` |

---

## 2. CORS & WebSocket Origin Security

### 2.1 FastAPI `CORSMiddleware`

Configured in `Backend/app/main.py` from `settings.CORS_ALLOWED_ORIGINS` (`list[AnyHttpUrl]` in `pydantic-settings`, e.g., `["http://localhost:5173"]` in local dev and exact HTTPS origins in production):

- `allow_origins=settings.cors_allowed_origins_str` — **never** `"*"` when `allow_credentials=True`.
- `allow_credentials=True` — required so the `httpOnly` refresh cookie (`agrirent_rt`) travels strictly to allowlisted origins.
- `allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"]`
- `allow_headers=["Authorization", "Content-Type", "Idempotency-Key", "If-Match", "X-Request-Id"]`
- `expose_headers=["X-Request-Id", "Idempotency-Replayed", "Retry-After"]`

### 2.2 WebSocket Origin Enforcement (`/api/v1/ws`)

Starlette's `CORSMiddleware` does not automatically block cross-site WebSocket upgrades. Therefore, the `/api/v1/ws` handler explicitly checks `websocket.headers.get("origin")` against `settings.cors_allowed_origins_str` **before** calling `await websocket.accept()`, closing unauthorized cross-origin upgrades immediately (`status.WS_1008_POLICY_VIOLATION`).

### 2.3 Cookie Security Settings (`agrirent_rt`)

- `httponly=True`
- `secure=settings.is_production` (`True` in staging/production HTTPS; `False` only on local `http://localhost`)
- `samesite="lax"` (or `"strict"` when web and API share the same site)
- `path="/api/v1/auth"`

---

## 3. Rate Limiting & Abuse Prevention

Implemented as FastAPI/ASGI rate-limiting middleware and route dependencies (`slowapi` or a custom sliding-window ASGI limiter backed by Redis in multi-worker production and an in-memory store for single-process local dev), keyed by trusted client IP (behind calibrated `ProxyHeadersMiddleware` trusted proxies) and/or `current_user.user_id`:

| Endpoint Group | Window | Max Requests | Key Strategy | Notes |
| :--- | :--- | :--- | :--- | :--- |
| Global API (`/api/v1/*`) | 15 min | 300 | Client IP | Baseline scraping / DoS protection |
| `POST /api/v1/auth/login` | 15 min | 10 | IP + `NormalizedEmail` | Pairs with DB lockout (`FailedLoginAttempts >= 5`) |
| `POST /api/v1/auth/register` | 1 hr | 5 | Client IP | Prevents automated account farming |
| `POST /api/v1/auth/forgot-password` & `resend-verification` | 15 min | 5 | IP + Email | Prevents email flooding & enumeration |
| `POST /api/v1/auth/refresh` | 15 min | 30 | Client IP | Supports multi-tab refreshes while throttling abuse |
| Intelligence / Assistant / Voice / Weather (`/intelligence/*`, `/assistant/*`, `/voice/*`, `/weather/*`) | 1 min | 20 | `UserId` (or IP) | Protects Gemini & OpenWeatherMap quotas and cost |
| Upload URL Requests (`.../upload-url`) | 15 min | 30 | `UserId` | Prevents presigned URL exhaustion |
| `POST /api/v1/payments/webhooks/razorpay` | 1 min | 600 | Client IP | High burst ceiling; protected by HMAC-SHA256 |

- **WebSocket Frame Throttling:** Each authenticated connection on `/api/v1/ws` enforces a sliding window (e.g., max `20` `message:send` frames per `10` seconds) and a `64 KiB` maximum frame size. Abusive sockets receive `{ "type": "error", "code": "RATE_LIMIT_EXCEEDED" }` and are disconnected on repeated violations.
- **HTTP Behavior:** Exceeded HTTP limits return `429 Too Many Requests` with `Retry-After` and the standard `ErrorResponse` envelope (`code = "RATE_LIMIT_EXCEEDED"`).

---

## 4. Security Headers Middleware & Body Bounds

A dedicated ASGI security-headers middleware (`Backend/app/middleware/security_headers.py`) wraps all responses:

- `X-Content-Type-Options: nosniff` (prevents MIME-type sniffing).
- `X-Frame-Options: DENY` (blocks clickjacking).
- `Referrer-Policy: strict-origin-when-cross-origin`.
- `Permissions-Policy: camera=(), microphone=(self), geolocation=(self)`.
- `Content-Security-Policy: default-src 'none'; frame-ancestors 'none'` for JSON API responses (relaxed only on `/api/v1/docs` and `/api/v1/redoc` in non-production environments for Swagger/ReDoc assets).
- `Strict-Transport-Security: max-age=31536000; includeSubDomains` emitted when `APP_ENV == "production"` over HTTPS.
- Server header minimization (run Uvicorn with `--no-server-header` in production to prevent version fingerprinting).
- **Payload Size Caps:** Global JSON body cap (`100 KiB`) enforced before JSON parsing (`413 Content Too Large`), with explicit bounded limits for Razorpay webhooks (`256 KiB`) and voice audio uploads (`5 MiB`).

---

## 5. SQLAlchemy Parameterized SQL Injection Protection & Output Safety

### 5.1 SQLAlchemy 2.x Parameterization Rules

1. **ORM & Core Query Binding:** All standard reads and writes use SQLAlchemy 2.x `select()`, `insert()`, `update()`, and ORM models over `pyodbc`, which bind every literal as an ODBC parameter (`?`).
2. **Controlled Raw SQL (`sqlalchemy.text()`):**
   - Raw SQL is used **only** where SQLAlchemy lacks native SQL Server table hints (e.g., `WITH (UPDLOCK, HOLDLOCK)` for booking overlap locking in `booking.Bookings` / `market.EquipmentAvailabilityBlocks` and `auth.RefreshTokens` rotation).
   - Every variable **must** use named bound parameters (`session.execute(text("... WHERE EquipmentId = :equipment_id"), {"equipment_id": equipment_id})`).
   - String interpolation (`f"..."`, `+`, `%`, `.format()`) in `text()` or `exec_driver_sql()` is strictly prohibited (enforced by Ruff/Semgrep/CI checks).
3. **Allowlisted Sorting & Filtering:** Dynamic `ORDER BY` clauses resolve Pydantic `Literal[...]` / `StrEnum` keys through an explicit `dict[str, ColumnElement]` mapping—client strings are never interpolated into column identifiers.
4. **No LLM-Generated SQL:** Natural Language Search (`/api/v1/intelligence/nl-search`) and the Assistant (`/api/v1/assistant/chat`) **never** generate SQL. LLM output is parsed into strict Pydantic v2 filter/tool schemas (`extra="forbid"`) and executed via parameterized SQLAlchemy queries.

### 5.2 XSS & Input Neutralization

- Pydantic v2 validators trim strings, enforce `AgriRentDB` column lengths (`FirstName <= 100`, `Description <= 4000`, `MessageContent <= 4000`), and reject control characters (other than `\n`, `\t`) and HTML/script markup in plain-text fields (`Equipment.Description`, `Reviews.ReviewComment`, `Messages.MessageContent`, `Disputes.Description`).
- URL fields (`ImageUrl`, `DocumentUrl`, `AttachmentUrl`, `EvidenceUrl`) are restricted to `https://` (or configured S3 / dev-storage origins)—`javascript:` and `data:` URIs are rejected with `422`.
- React JSX auto-escapes rendered output; `dangerouslySetInnerHTML` is prohibited in `frontend/`.

---

## 6. File Upload Validation (MIME, Magic Bytes, Size & S3)

Applies to `market.EquipmentImages`, `market.OwnerDocuments`, `communication.Messages` (`IMAGE` / `DOCUMENT`), and `engagement.Disputes` evidence.

### 6.1 Upload Flow & Storage Adapters

- **AWS S3 Mode (Production):**
  1. Client calls `POST .../upload-url` with `{ fileName, mimeType, sizeBytes }`.
  2. FastAPI validates metadata against the allowlist below, generates an opaque UUID `StorageKey` (e.g., `equipment/{equipment_id}/{uuid}.webp` or `kyc/{owner_id}/{uuid}.pdf`), and returns a 5-minute `boto3` presigned `PUT` URL bound to exact `ContentType` and `ContentLength`.
  3. Client uploads directly to S3, then calls `POST .../images` or `POST .../documents`. FastAPI executes S3 `head_object` + bounded byte-range `get_object(Range="bytes=0-32")` to verify actual magic bytes and size before inserting the DB record (deleting rejected objects immediately).
- **Local-Dev Mode:** When AWS S3 credentials are unset locally, `LocalStorageAdapter` stores files outside the source tree (`Backend/storage/local/`) using UUID filenames, inspects magic bytes on receipt, and serves private files (`OwnerDocuments`, `Messages` attachments) only after RBAC/ownership checks with `Content-Disposition: attachment` for documents.

### 6.2 Strict Allowlists & Magic-Byte Signatures

| Target Table | Allowed MIME Types | Magic-Byte Check (`python-magic` / header bytes) | Max Size | Visibility |
| :--- | :--- | :--- | :--- | :--- |
| `market.EquipmentImages` | `image/jpeg`, `image/png`, `image/webp` | `FF D8 FF`, `89 50 4E 47 0D 0A 1A 0A`, `RIFF....WEBP` | `5 MB` | Public CDN / Presigned Read |
| `market.OwnerDocuments` | `application/pdf`, `image/jpeg`, `image/png` | `%PDF-`, JPEG, PNG headers | `10 MB` | **Private** (short-lived signed GET for owner & `Admin`/`Support` only) |
| `communication.Messages` (`IMAGE`/`DOCUMENT`) | `image/jpeg`, `image/png`, `image/webp`, `application/pdf` | Inspected via magic bytes | `5 MB` | **Private** (short-lived signed GET for active conversation participants only) |

**Prohibited:** `image/svg+xml` (stored XSS vector), HTML, scripts, executables, archive files (`.zip`/`.rar`), and client-supplied path segments (`../`).

---

## 7. Razorpay HMAC-SHA256 Webhook Verification & Payment Integrity

1. **Raw Body Capture:** `POST /api/v1/payments/webhooks/razorpay` reads the exact raw request bytes (`raw_body = await request.body()`) prior to any JSON deserialization so whitespace/key order cannot alter the HMAC digest.
2. **Constant-Time HMAC-SHA256 Verification:**
   ```python
   expected_sig = hmac.new(
       settings.RAZORPAY_WEBHOOK_SECRET.get_secret_value().encode("utf-8"),
       raw_body,
       hashlib.sha256,
   ).hexdigest()
   is_valid = bool(signature_header) and hmac.compare_digest(expected_sig, signature_header)
   ```
   - Missing or invalid `X-Razorpay-Signature` writes a `SECURITY` audit record to `core.AuditLogs` and returns `401 Unauthorized` (never marks `SignatureVerified = 1`).
3. **Webhook Idempotency (`billing.PaymentWebhookEvents`):**
   - Extract `ProviderEventId` (`X-Razorpay-Event-Id` header or payload event ID) and validate JSON (`CK_Webhook_Payload` requires `ISJSON(Payload) = 1`).
   - Insert or lookup by `(Provider='RAZORPAY', ProviderEventId)` (`UQ_PaymentWebhookEvents_ProviderEvent`) with `SignatureVerified = True` and `ProcessingStatus = 'RECEIVED'`.
   - If already `ProcessingStatus == 'PROCESSED'`, return `200 OK` immediately without re-running payment or booking state transitions.
   - On processing exception, increment `ProcessingAttempts`, set `ProcessingStatus = 'FAILED'`, and record truncated `ErrorMessage` (`<= 1000` chars).
4. **Checkout Signature Verification (`POST /api/v1/payments/verify`):**
   - Verifies `HMAC-SHA256(f"{razorpay_order_id}|{razorpay_payment_id}", RAZORPAY_KEY_SECRET)` using `hmac.compare_digest()`.
   - Ensures `billing.PaymentTransactions.ProviderTransactionId` uniqueness (`UX_PaymentTransactions_ProviderTransaction`).
5. **Server-Side Amount Integrity:**
   - `booking.Bookings` totals (`RentalPricePerDay`, `SecurityDeposit`, `SubTotal`, `TotalAmount`), `booking.BookingCharges`, and `billing.PaymentOrders.Amount` are calculated **strictly server-side** from `AgriRentDB`.
   - Captured Razorpay payment amounts (paise -> INR `Decimal`) must equal `PaymentOrders.Amount` before marking `PaymentOrders.Status = 'PAID'` and transitioning the booking.

---

## 8. Ownership & IDOR Enforcement (HTTP + WebSocket)

Every state-reading or state-mutating endpoint verifies ownership or participant membership server-side using `current_user.user_id` from the verified JWT—never trusting `ownerId`, `userId`, or `renterId` supplied by clients:

| Resource / Table | Ownership & Access Rule |
| :--- | :--- |
| `market.Equipment`, `EquipmentImages`, `EquipmentAvailabilityBlocks` | Only `Equipment.OwnerId == current_user.user_id` may edit, upload/reorder images, create/delete owner blocks, or archive (plus `Admin` for moderation). Public `GET` returns `Status = 'PUBLISHED'` only. |
| `market.OwnerDocuments` | Only `OwnerDocuments.OwnerId == current_user.user_id` may upload/list; only owning user or `Admin`/`Support` may obtain signed download URLs or verify KYC status. |
| `core.Addresses` | Only `Addresses.UserId == current_user.user_id` may list, update, or deactivate. |
| `booking.Bookings` & `BookingCharges` | Only `Bookings.RenterId == current_user.user_id`, owning `Equipment.OwnerId == current_user.user_id`, or `Admin`/`Support` may view. `confirm`/`reject`/`start`/`complete` are restricted to the owning `EquipmentOwner`; `cancel` allows Renter, Owner, or `Admin` per state-machine rules. |
| `communication.Conversations` & `Messages` (HTTP + `/api/v1/ws`) | Before fetching messages, posting messages, or joining WebSocket room `conversation:{id}`, FastAPI queries `communication.ConversationParticipants` requiring `ConversationId == id AND UserId == current_user.user_id AND IsActive == 1 AND LeftAt IS NULL`. Non-participants receive `403` / WebSocket `FORBIDDEN` error. Only `Messages.SenderId == current_user.user_id` may edit (`EditedAt`) or soft-delete (`DeletedAt`). |
| `communication.Notifications` | Queries always filter `WHERE UserId = current_user.user_id`; WebSocket pushes `notification:new` strictly to `user:{targetUserId}` connections. |
| `engagement.Reviews` | Only `Bookings.RenterId == current_user.user_id` for a `COMPLETED` booking; enforces `ReviewerId != RevieweeId` (`CK_Reviews_Users`). |
| `engagement.Disputes` | Only booking renter, equipment owner, or `Admin`/`Support` may view or submit `EvidenceUrl`; only `Admin`/`Support` may assign or resolve (`Status`, `Resolution`). |
| `engagement.SavedEquipment` | Strictly scoped to `UserId == current_user.user_id`. |

---

## 9. Secrets Management (`pydantic-settings`)

All configuration and secrets are loaded in `Backend/app/core/config.py` using `pydantic_settings.BaseSettings` with `pydantic.SecretStr`:

1. **Server-Side Only Secrets:**
   - `JWT_ACCESS_SECRET` (`SecretStr`, `>= 32` bytes random)
   - `DB_DRIVER`, `DB_SERVER` (`THEJAS\SQLEXPRESS`), `DB_NAME` (`AgriRentDB`), `DB_AUTH_MODE` (`windows` locally, `sql` / managed identity via secret store in production—never hardcoded credentials in source)
   - `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, `RAZORPAY_WEBHOOK_SECRET`
   - `GEMINI_API_KEY`
   - `OPENWEATHER_API_KEY`
   - `AWS_REGION`, `AWS_S3_BUCKET`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` (prefer IAM Task/Instance Roles in AWS ECS/EC2)
   - `SMTP_*` / SES credentials
   - **Frontend Boundary:** None of these keys may ever carry a `VITE_` prefix or enter `frontend/` bundles.
2. **Environment Validation & Unconfigured Local-Dev Mode:**
   - Core database and `JWT_ACCESS_SECRET` config are validated at startup in all environments.
   - External service keys (`RAZORPAY_*`, `GEMINI_API_KEY`, `OPENWEATHER_API_KEY`, `AWS_*`, `SMTP_*`) are optional when `APP_ENV == "development"`, activating clean fallback adapters (`LocalStorageAdapter`, `MockRazorpayAdapter`, `DevFallbackWeatherAdapter`, `DevConsoleMailerAdapter`) without crashing. In `APP_ENV == "production"`, missing required secrets fail startup immediately.
3. **Repository & Logging Hygiene:**
   - `.env` is gitignored; `.env.example` holds placeholder names only.
   - Structured Python logging (`structlog` / `logging` filter) redacts `Authorization`, `Cookie`, `Set-Cookie`, `password`, `token`, `secret`, `apiKey`, and `Signature` fields before writing logs.

---

## 10. `core.AuditLogs` Instrumentation

All security events and critical mutations append an immutable record to `core.AuditLogs` (`AuditService.record(...)`) matching the verified schema:

| Column | SQL Type | Populated Value |
| :--- | :--- | :--- |
| `UserId` | `bigint` (nullable) | `current_user.user_id` if authenticated; `None` for anonymous / unknown-email failed login / webhook |
| `SchemaName` | `varchar(50)` | Target schema (`auth`, `market`, `booking`, `billing`, `engagement`, `core`) |
| `TableName` | `varchar(100)` | Target table (`Users`, `UserRoles`, `RefreshTokens`, `Equipment`, `OwnerDocuments`, `Bookings`, `PaymentOrders`, `Refunds`, `Disputes`) |
| `RecordId` | `nvarchar(100)` | Primary key string of affected row (or `"0"` for unassociated system/auth events) |
| `ActionType` | `varchar(20)` | Strictly one of `CK_AuditLogs_ActionType`: `INSERT`, `UPDATE`, `DELETE`, `LOGIN`, `LOGOUT`, `SECURITY`, `OTHER` |
| `OldValues` | `nvarchar(max)` | Valid JSON string (`ISJSON = 1`, `CK_AuditLogs_OldValues_JSON`), or `None` |
| `NewValues` | `nvarchar(max)` | Valid JSON string (`ISJSON = 1`, `CK_AuditLogs_NewValues_JSON`), or `None` |
| `IpAddress` | `varchar(45)` | Client IP (`request.client.host` / trusted proxy header, truncated to 45 chars) |
| `UserAgent` | `nvarchar(500)` | Sanitized `User-Agent` header truncated to 500 chars |
| `CorrelationId` | `uniqueidentifier` | Request `X-Request-Id` UUID |
| `CreatedAt` | `datetime2(3)` | `SYSUTCDATETIME()` |

### Mandatory Audit Event Matrix

| Event | `ActionType` | `SchemaName.TableName` | Required Notes / Redaction |
| :--- | :--- | :--- | :--- |
| Successful login | `LOGIN` | `auth.Users` | Record `UserId`, IP, UA, `CorrelationId`; never log password |
| Failed login / Account lockout | `SECURITY` | `auth.Users` | Record attempt count, lockout state, normalized email (if user exists) |
| Refresh token replay detected | `SECURITY` | `auth.RefreshTokens` | Record `TokenFamilyId` and `TOKEN_REUSE_DETECTED`; never log raw token or `TokenHash` |
| Logout / Logout-all | `LOGOUT` | `auth.RefreshTokens` | Record `TokenFamilyId` / revocation scope |
| Password change / Reset / Email verified | `SECURITY` | `auth.Users` | Never log old/new password or `PasswordHash` |
| Role assignment / User lock or unlock | `UPDATE` / `SECURITY` | `auth.UserRoles` / `auth.Users` | Capture `OldValues` / `NewValues` + `Admin` actor `UserId` |
| KYC document verified / rejected | `UPDATE` | `market.OwnerDocuments` | Capture previous/new `VerificationStatus` and `RejectionReason` |
| Equipment approved / rejected / suspended | `UPDATE` | `market.Equipment` | Capture `Status` and `IsVerified` diff |
| Booking status transition | `UPDATE` | `booking.Bookings` | Complements `booking.BookingStatusHistory` with IP, UA, and `CorrelationId` |
| Payment order / Refund / Invalid webhook HMAC | `INSERT` / `UPDATE` / `SECURITY` | `billing.PaymentOrders` / `Refunds` / `PaymentWebhookEvents` | Mask payment PII; log `OrderNumber`, `Amount`, `Status` |
| Dispute assignment & resolution | `UPDATE` | `engagement.Disputes` | Capture `Status`, `AssignedTo`, and `Resolution` |

**Immutability:** Application SQL Server roles grant `INSERT` and `SELECT` (for `Admin` audit queries) on `core.AuditLogs`, never `UPDATE` or `DELETE`.
