# AgriRent Security Architecture & Controls

This document defines the application, data, integration, and operational security controls for the AgriRent Node.js + Express + TypeScript backend, Socket.IO real-time layer, and `AgriRentDB` SQL Server persistence.

---

## 1. Legacy Risk Remediation Baseline

The legacy prototype contained critical security gaps that this architecture eliminates:

| Legacy Component | Identified Vulnerability | New Control |
| :--- | :--- | :--- |
| `Backend/middleware/authMiddleware.js` | Checked only header presence; never called `jwt.verify()` or checked account status | Full JWT verification + DB `IsActive`/`IsLocked`/`PasswordChangedAt` + RBAC middleware |
| `Backend/server.js` | `cors()` open wildcard (`*`) on Express and Socket.IO; unauthenticated `io.on("connection")` & arbitrary `join-room` | Strict origin allowlist, authenticated Socket.IO handshake, DB participant verification |
| `Backend/server.js` (`/uploads`) | Static public serving of raw uploaded files from local disk | S3 presigned uploads, magic-byte/MIME validation, UUID keys, private KYC bucket |
| `frontend/src/api/weatherApi.js` | Client-side external API invocation risking API key exposure | Server-side OpenWeatherMap adapter behind `/api/v1/weather/*` |

---

## 2. Rate Limiting & Abuse Prevention

Implemented via `express-rate-limit` (using in-memory store for single-instance local dev and Redis store for multi-instance production deployments) keyed by client IP (`req.ip` with calibrated `trust proxy`) and/or `req.user.userId`:

| Endpoint Group | Window | Max Requests | Key Strategy | Notes |
| :--- | :--- | :--- | :--- | :--- |
| Global API (`/api/v1/*`) | 15 min | 300 | IP | Baseline DDoS / scraping protection |
| `POST /api/v1/auth/login` | 15 min | 10 | IP + NormalizedEmail | Works alongside DB account lockout (`FailedLoginAttempts`) |
| `POST /api/v1/auth/register` | 1 hr | 5 | IP | Prevents mass account creation |
| `POST /api/v1/auth/forgot-password` & `resend-verification` | 15 min | 5 | IP + Email | Prevents email-bombing & enumeration |
| `POST /api/v1/auth/refresh` | 15 min | 30 | IP | Allows multi-tab refreshes while blocking brute force |
| Intelligence / Assistant / Voice / Weather (`/intelligence/*`, `/assistant/*`, `/voice/*`, `/weather/*`) | 1 min | 20 | UserId (or IP) | Protects Gemini & OpenWeatherMap quotas and cost |
| File Upload URL Requests (`.../upload-url`) | 15 min | 30 | UserId | Prevents storage abuse |
| `POST /api/v1/payments/webhooks/razorpay` | 1 min | 600 | IP | High ceiling; protected by HMAC signature verification |

**Socket.IO Throttling:** Per-socket sliding-window rate limit (e.g., max 20 `message:send` events per 10 seconds) and payload size cap (`maxHttpBufferSize: 64 * 1024`). Violations emit an error event and disconnect abusive sockets.

**Response Behavior:** Exceeded limits return `429 Too Many Requests` with `Retry-After` and standard error envelope (`RATE_LIMIT_EXCEEDED`).

---

## 3. Helmet, CORS & Secure Cookie Settings

### 3.1 HTTP Security Headers (`helmet`)

Applied globally before route handlers:
- `Content-Security-Policy`: `default-src 'none'; frame-ancestors 'none'` for JSON API responses (relaxed only on `/api/v1/docs` in dev/staging for Swagger UI assets).
- `X-Content-Type-Options: nosniff` (prevents MIME-type sniffing).
- `X-Frame-Options: DENY`.
- `Referrer-Policy: strict-origin-when-cross-origin`.
- `Strict-Transport-Security`: `max-age=31536000; includeSubDomains` enabled when `NODE_ENV === 'production'`.
- `app.disable('x-powered-by')` to avoid framework fingerprinting.
- Request body limits: `express.json({ limit: '100kb' })` globally (except explicit bounded routes).

### 3.2 Strict CORS Allowlist

- Configured from `CORS_ALLOWED_ORIGINS` (comma-separated origin list, e.g. `http://localhost:5173` in local dev, exact HTTPS origins in production).
- Wildcard `*` with `credentials: true` is **strictly forbidden** on both Express `cors()` and Socket.IO `Server`.
- Allowed methods: `GET, POST, PUT, PATCH, DELETE, OPTIONS`.
- Allowed headers: `Authorization, Content-Type, Idempotency-Key, If-Match, X-Request-Id`.
- Exposed headers: `X-Request-Id, Idempotency-Replayed, Retry-After`.
- `credentials: true` enabled so the `httpOnly` refresh token cookie (`agrirent_rt`) travels exclusively to allowlisted origins.

### 3.3 Cookie Security Settings

For `agrirent_rt` refresh token cookie:
- `httpOnly: true`
- `secure: env.NODE_ENV === 'production'`
- `sameSite: 'lax'` (or `'strict'` when served under same site)
- `path: '/api/v1/auth'`

---

## 4. Parameterized SQL Injection Prevention

1. **Prisma ORM Parameterization:** All standard queries (`findMany`, `findUnique`, `create`, `update`) use Prisma's generated client, which binds parameters via the SQL Server `tiberius` driver.
2. **Raw SQL Rules (`$queryRaw`):**
   - Raw SQL is used **only** where Prisma lacks native SQL Server primitives (e.g., `WITH (UPDLOCK, HOLDLOCK)` for booking date-overlap locking and `RowVersion` binary checks).
   - **MUST** use tagged template literals (`prisma.$queryRaw\`... WHERE EquipmentId = ${equipmentId}\`` or `Prisma.sql`), which compile to parameterized `@P1, @P2` SQL statements.
   - **`prisma.$queryRawUnsafe` and `$executeRawUnsafe` are prohibited** across the codebase (enforced via ESLint rule / code review).
3. **Allowlisted Sorting & Filtering:** Dynamic `ORDER BY` or `WHERE` clauses map through strict Zod enums (`z.enum([...])`), never passing raw user strings to Prisma column names.
4. **No LLM-Generated SQL:** The Natural Language Search (`/api/v1/intelligence/nl-search`) and Assistant (`/api/v1/assistant/chat`) **never** generate SQL. Gemini extracts structured JSON filters validated by Zod and executed via parameterized Prisma queries.

---

## 5. XSS Sanitization & Output Encoding

- **Input Boundary (Zod):** All string inputs are trimmed, length-bounded to `AgriRentDB` column widths (e.g., `FirstName <= 100`, `Description <= 4000`, `MessageContent` bounded at `4000` chars), and validated for format (`Email`, E.164 `PhoneNumber`, `PostalCode` digits only, `Latitude`/`Longitude` ranges).
- **HTML/Script Neutralization:** Free-text fields (`Equipment.Description`, `Reviews.ReviewComment`, `Messages.MessageContent`, `Disputes.Description`) are treated as **plain text**, never rich HTML. Control characters (excluding `\n`, `\t`) and HTML tags/script payloads are stripped or rejected before storage.
- **Output Safety:**
  - All API responses return `application/json` with `X-Content-Type-Options: nosniff`.
  - React JSX auto-escapes rendered values; `dangerouslySetInnerHTML` is prohibited in the frontend.
  - External URLs (`EvidenceUrl`, `ImageUrl`, `DocumentUrl`) are validated against an `https://` (or approved S3 bucket host) allowlist—never `javascript:` or `data:` URIs.

---

## 6. File Upload MIME, Magic-Byte & Size Validation

Applies to `market.EquipmentImages`, `market.OwnerDocuments`, `communication.Messages` (`IMAGE` / `DOCUMENT`), and `engagement.Disputes` evidence.

### 6.1 Upload Architecture

- **Production / S3 Mode:** Client requests a presigned PUT URL (`POST .../upload-url`) specifying `fileName`, `mimeType`, `sizeBytes`. Server validates metadata, generates an opaque UUID-based `StorageKey` (e.g., `equipment/{equipmentId}/{uuid}.webp` or `kyc/{ownerId}/{uuid}.pdf`), and returns a short-lived (5 min) presigned URL enforcing `Content-Type` and `Content-Length-Range`.
- **Confirmation Step:** Client calls `POST .../images` or `POST .../documents`. Server performs a `HeadObject` + magic-byte range read on the uploaded object (quarantining/deleting if invalid) before writing to `market.EquipmentImages` or `market.OwnerDocuments`.
- **Local-Dev Adapter:** When AWS S3 is unconfigured locally, a `LocalStorageAdapter` saves validated uploads outside the source tree (`storage/local/`), never trusting raw filenames or executing files, and serves only authorized requests through a controlled controller with `Content-Disposition: attachment` for documents.

### 6.2 Strict Allowlists & Magic Bytes

| Target Table | Allowed MIME Types | Magic-Byte Verification | Max Size | Bucket Visibility |
| :--- | :--- | :--- | :--- | :--- |
| `market.EquipmentImages` | `image/jpeg`, `image/png`, `image/webp` | `FF D8 FF`, `89 50 4E 47`, `RIFF....WEBP` | `5 MB` | Public CDN / Presigned Read |
| `market.OwnerDocuments` | `application/pdf`, `image/jpeg`, `image/png` | `%PDF-`, JPEG/PNG headers | `10 MB` | **Private** (short-lived signed GET for owner & `Admin`/`Support` only) |
| `communication.Messages` (`IMAGE`/`DOCUMENT`) | `image/jpeg`, `image/png`, `image/webp`, `application/pdf` | Verified via `file-type` buffer inspection | `5 MB` | **Private** (signed GET for conversation participants only) |

**Prohibited:** SVG (`image/svg+xml` — XSS risk), HTML, executable binaries, ZIP archives, and client-supplied paths (`../`).

---

## 7. Razorpay Webhook HMAC Verification & Payment Integrity

1. **Raw Body Capture:** Mount `express.raw({ type: 'application/json', limit: '256kb' })` **exclusively** on `POST /api/v1/payments/webhooks/razorpay` *before* global `express.json()` so byte-exact HMAC verification is preserved.
2. **Webhook HMAC-SHA256 Check:**
   - Read `X-Razorpay-Signature` header.
   - Compute `expected = crypto.createHmac('sha256', env.RAZORPAY_WEBHOOK_SECRET).update(req.rawBody).digest('hex')`.
   - Compare buffers using **`crypto.timingSafeEqual`** (rejecting length mismatches safely).
   - If invalid: record/audit security anomaly (`SECURITY`), return `401 Unauthorized` (do **not** mark `SignatureVerified = 1`).
3. **Webhook Idempotency (`billing.PaymentWebhookEvents`):**
   - Extract provider event ID (`x-razorpay-event-id` / payload `id`).
   - Upsert/insert into `billing.PaymentWebhookEvents` (`Provider = 'RAZORPAY'`, `ProviderEventId`, `EventType`, `Payload`, `SignatureVerified = 1`, `ProcessingStatus = 'RECEIVED'`).
   - If `ProviderEventId` already exists with `ProcessingStatus = 'PROCESSED'`, return `200 OK` immediately without re-applying state transitions.
   - On failure, increment `ProcessingAttempts`, set `ProcessingStatus = 'FAILED'`, store sanitized `ErrorMessage`.
4. **Checkout Verification (`POST /api/v1/payments/verify`):**
   - Verify `HMAC-SHA256("${razorpay_order_id}|${razorpay_payment_id}", RAZORPAY_KEY_SECRET)` with `crypto.timingSafeEqual`.
5. **Server-Side Pricing & Amount Integrity:**
   - Booking totals (`RentalPricePerDay`, `SecurityDeposit`, `SubTotal`, `TotalAmount` in `booking.Bookings` and `booking.BookingCharges`) and `billing.PaymentOrders.Amount` are computed **exclusively server-side** from `AgriRentDB`.
   - Captured payment amount from Razorpay (paise -> INR conversion) **must** match `PaymentOrders.Amount` before transitioning booking/payment status to `PAID`/`CONFIRMED`.

---

## 8. Server-Side Ownership & Authorization Enforcement (IDOR Prevention)

Every resource endpoint executes an explicit server-side authorization check using `req.user.userId` from the verified JWT—never trusting `ownerId`, `userId`, or `renterId` from request bodies/params:

| Resource / Table | Ownership / Access Rule |
| :--- | :--- |
| `market.Equipment` & `EquipmentImages` & `EquipmentAvailabilityBlocks` | Only `Equipment.OwnerId === req.user.userId` may edit, upload images, manage blocks, or archive (or `Admin` for moderation). Public `GET` returns `Status = 'PUBLISHED'` only. |
| `market.OwnerDocuments` | Only `OwnerDocuments.OwnerId === req.user.userId` may upload/list; only the owning user or `Admin`/`Support` may obtain signed download URLs or review KYC status. |
| `core.Addresses` | Only `Addresses.UserId === req.user.userId` may read/edit/deactivate. |
| `booking.Bookings` & `BookingCharges` | Only `Bookings.RenterId === req.user.userId`, owning `Equipment.OwnerId === req.user.userId`, or `Admin`/`Support` may view. State transitions are role-restricted (`confirm`/`reject`/`start`/`complete` -> Equipment Owner only; `cancel` -> Renter/Owner/Admin per state rules). |
| `communication.Conversations` & `Messages` (HTTP + Socket.IO) | Before reading messages, sending messages, or joining Socket.IO room `conversation:<id>`, server queries `communication.ConversationParticipants` requiring `ConversationId = id AND UserId = req.user.userId AND IsActive = 1 AND LeftAt IS NULL`. Non-participants receive `403` / `404` (never join room). Only `Messages.SenderId === req.user.userId` may edit/delete their message. |
| `communication.Notifications` | Queries always filter `WHERE UserId = req.user.userId`; Socket.IO emits only to `user:<req.user.userId>`. |
| `engagement.Reviews` | Only `Bookings.RenterId === req.user.userId` for a `COMPLETED` booking; enforces `ReviewerId <> RevieweeId` (`CK_Reviews_Users`). |
| `engagement.Disputes` | Only booking renter, equipment owner, or `Admin`/`Support` may view/add evidence; only `Admin`/`Support` may assign or resolve. |
| `engagement.SavedEquipment` | Strictly scoped to `UserId = req.user.userId`. |

---

## 9. Secrets Management & Unconfigured Local-Dev Adapters

1. **Server-Side Only Secrets:**
   - `JWT_ACCESS_SECRET` (>= 32 bytes random)
   - `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, `RAZORPAY_WEBHOOK_SECRET`
   - `GEMINI_API_KEY`
   - `OPENWEATHER_API_KEY`
   - `AWS_REGION`, `AWS_S3_BUCKET`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` (use IAM Task/Instance Roles in AWS production; never static keys in repo)
   - `SMTP_*` / SES credentials
   - **Frontend rule:** None of these keys may ever use a `VITE_` environment prefix or be bundled into `frontend/`.
2. **Startup Validation (`src/config/env.ts`):**
   - Parsed via Zod on boot. Missing core DB/JWT config fails fast in all environments.
   - Integration keys (`RAZORPAY_*`, `GEMINI_API_KEY`, `OPENWEATHER_API_KEY`, `AWS_*`) are optional in `development` (activating clean `UnconfiguredAdapter` / `LocalDevAdapter` implementations that return explicit `INTEGRATION_UNCONFIGURED` metadata or safe dev mocks without crashing), and **strictly required** (or explicitly feature-flagged) in `production`.
3. **Repository & Log Hygiene:**
   - `.env` is gitignored; `.env.example` contains placeholder keys only.
   - Structured logger (`pino`) configures `redact: ['req.headers.authorization', 'req.headers.cookie', 'res.headers["set-cookie"]', '*.password', '*.token', '*.apiKey', '*.secret']`.

---

## 10. `core.AuditLogs` Coverage & Retention

All security-critical and state-mutating actions persist an immutable audit record in `core.AuditLogs`:

| Column | Type | Populated Value |
| :--- | :--- | :--- |
| `UserId` | `bigint` (nullable) | `req.user.userId` if authenticated; `NULL` for anonymous/failed-login-unknown-email/webhook |
| `SchemaName` | `varchar(50)` | Target schema (`auth`, `market`, `booking`, `billing`, `engagement`, `core`) |
| `TableName` | `varchar(100)` | Target table (`Users`, `UserRoles`, `RefreshTokens`, `Equipment`, `OwnerDocuments`, `Bookings`, `PaymentOrders`, `Refunds`, `Disputes`) |
| `RecordId` | `nvarchar(100)` | Primary key string of affected record (or `'0'` / target identifier for system/auth events) |
| `ActionType` | `varchar(20)` | Strictly one of: `INSERT`, `UPDATE`, `DELETE`, `LOGIN`, `LOGOUT`, `SECURITY`, `OTHER` |
| `OldValues` | `nvarchar(max)` | Valid JSON snapshot before change (`ISJSON = 1`), or `NULL` |
| `NewValues` | `nvarchar(max)` | Valid JSON snapshot/metadata after change (`ISJSON = 1`), or `NULL` |
| `IpAddress` | `varchar(45)` | Client IP (`req.ip`) |
| `UserAgent` | `nvarchar(500)` | Truncated `User-Agent` header |
| `CorrelationId` | `uniqueidentifier` | Request `X-Request-Id` UUID |
| `CreatedAt` | `datetime2(7)` | `SYSUTCDATETIME()` |

### Mandatory Audit Event Matrix

| Event | `ActionType` | `SchemaName.TableName` | Required Notes / Redaction |
| :--- | :--- | :--- | :--- |
| Successful login | `LOGIN` | `auth.Users` | Record `UserId`, IP, UA; never log password |
| Failed login / Account lockout | `SECURITY` | `auth.Users` | Record attempt count, lockout flag, normalized email (if known) |
| Refresh token reuse detected | `SECURITY` | `auth.RefreshTokens` | Record `TokenFamilyId` and family revocation reason; never log raw token or `TokenHash` |
| Logout / Logout-all | `LOGOUT` | `auth.RefreshTokens` | Record `TokenFamilyId` / scope |
| Password change / Reset / Email verified | `SECURITY` | `auth.Users` | Never log old/new password or hash |
| Role assignment / User lock/unlock | `UPDATE` / `SECURITY` | `auth.UserRoles` / `auth.Users` | Capture `OldValues` and `NewValues` roles/flags + `Admin` actor `UserId` |
| KYC document verified / rejected | `UPDATE` | `market.OwnerDocuments` | Capture previous/new `VerificationStatus`, `RejectionReason` |
| Equipment approved / rejected / suspended | `UPDATE` | `market.Equipment` | Capture status & `IsVerified` diff |
| Booking status transition | `UPDATE` | `booking.Bookings` | Complements `booking.BookingStatusHistory` with IP/UA/`CorrelationId` |
| Payment order / Refund / Invalid webhook HMAC | `INSERT` / `UPDATE` / `SECURITY` | `billing.PaymentOrders` / `Refunds` / `PaymentWebhookEvents` | Mask any card/UPI PII; log `OrderNumber`, `Amount`, `Status` |
| Dispute assignment & resolution | `UPDATE` | `engagement.Disputes` | Capture `Status`, `AssignedTo`, `Resolution` |

**Immutability:** Application DB user permissions on `core.AuditLogs` should allow `INSERT` and `SELECT` (for `Admin`), never `UPDATE` or `DELETE` from application services.
