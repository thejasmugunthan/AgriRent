# AgriRent Authentication & Authorization Design

This document specifies the authentication, session lifecycle, token rotation, account lockout, RBAC middleware, and email-verification/password-reset architecture for AgriRent's Node.js + Express + TypeScript backend on SQL Server `AgriRentDB`.

> **Legacy Remediation Note:** The prototype `Backend/middleware/authMiddleware.js` only checked for the presence of an `Authorization` header without verifying JWT signatures or checking database account state. That legacy file is completely replaced by the pipeline documented below.

---

## 1. Database Backing (`auth.*` Schema)

| Table | Key Columns | Purpose |
| :--- | :--- | :--- |
| `auth.Users` | `UserId`, `FirstName`, `LastName`, `Email`, `NormalizedEmail`, `PhoneNumber`, `PasswordHash` (`nvarchar(512)`), `IsEmailVerified`, `IsActive`, `IsLocked`, `FailedLoginAttempts`, `LockoutEnd`, `PasswordChangedAt`, `LastLoginAt`, `EmailVerifiedAt`, `RowVersion` | Core identity, credentials, lockout & verification state |
| `auth.Roles` | `RoleId`, `RoleName`, `NormalizedRoleName`, `IsSystemRole`, `IsActive` | Pre-seeded roles: `Farmer` (`1`), `EquipmentOwner` (`2`), `Admin` (`3`), `Support` (`4`) |
| `auth.UserRoles` | `UserRoleId`, `UserId`, `RoleId`, `AssignedAt`, `AssignedBy` | Many-to-many role assignments |
| `auth.RefreshTokens` | `RefreshTokenId`, `UserId`, `TokenHash` (`binary(32)`), `TokenFamilyId` (`uniqueidentifier`), `CreatedAt`, `ExpiresAt`, `RevokedAt`, `ReplacedByTokenId`, `RevocationReason`, `CreatedByIp`, `UserAgent`, `RowVersion` | Opaque refresh token rotation & reuse detection |
| `auth.EmailVerificationTokens` *(pending)* | Defined in `docs/sql/add-auth-token-tables.sql` (not yet in live `AgriRentDB`) | Single-use hashed email verification tokens |
| `auth.PasswordResetTokens` *(pending)* | Defined in `docs/sql/add-auth-token-tables.sql` (not yet in live `AgriRentDB`) | Single-use hashed password reset tokens |

### Critical SQL Server `CHECK` Constraints to Satisfy

Application services **must** uphold these `AgriRentDB` constraints in every write transaction:

1. **`CK_Users_NormalizedEmail` & `CK_Users_Email`**: Always `trim()` the email before persistence and compute `NormalizedEmail = email.trim().toUpperCase()`.
2. **`CK_Users_PhoneNumber`**: `PhoneNumber` must be `NULL` or strict E.164 matching `^\+[1-9][0-9]{7,15}$` (8–16 characters).
3. **`CK_Users_EmailVerification`**: Whenever `IsEmailVerified = 1`, `EmailVerifiedAt` must be non-null; when `0`, `EmailVerifiedAt` must be `NULL`.
4. **`CK_Users_Lockout`**: `IsLocked = 1 OR LockoutEnd IS NULL`. Whenever setting `LockoutEnd`, `IsLocked` **must** be `1`. When unlocking, clear **both** `IsLocked = 0` and `LockoutEnd = NULL` together.
5. **`CK_RefreshTokens_Revocation` & `CK_RefreshTokens_ReplacedBy`**: When rotating a refresh token, insert the replacement token first to obtain `newTokenId`, then update the old row setting `RevokedAt = SYSUTCDATETIME()` **and** `ReplacedByTokenId = newTokenId` in the same statement (`ReplacedByTokenId` can never be set while `RevokedAt IS NULL`).

---

## 2. Password Hashing Policy

- **Algorithm:** **Argon2id** (`argon2` npm package) as the primary standard:
  - `type: argon2.argon2id`
  - `memoryCost: 65536` (64 MiB)
  - `timeCost: 3` iterations
  - `parallelism: 1`
  - Output PHC string length (~97 chars) fits comfortably in `auth.Users.PasswordHash` (`nvarchar(512)`).
- **Acceptable Fallback (if native Argon2 build unavailable on target host):** `bcrypt` with cost factor `>= 12` (`$2b$12$...`), with transparent upgrade-to-Argon2id on successful login when Argon2id is active.
- **Password Input Policy (Zod):**
  - Minimum `10` characters, maximum `128` characters (to avoid bcrypt 72-byte truncation issues or DoS hashing payloads).
  - Require character diversity (at least 1 uppercase, 1 lowercase, 1 digit) and reject passwords matching the user's email or common breached passwords.
- **Safety Rules:**
  - Never log plaintext passwords or `PasswordHash`.
  - Never return `PasswordHash` in any Prisma `select` or DTO (explicit Prisma `select` allowlists on `auth.Users` queries).

---

## 3. Registration Flow (`POST /api/v1/auth/register`)

1. **Validate Request (Zod):** `firstName` (`1..100`), `lastName` (`1..100`), `email` (`<= 320`, trimmed, lowercased for display or preserved trimmed), `phoneNumber` (optional E.164), `password`, `role` (`z.enum(['Farmer', 'EquipmentOwner'])`).
   - **Self-Registration Restriction:** Clients can **only** register as `Farmer` or `EquipmentOwner`. Attempting to pass `Admin` or `Support` is rejected with `422`. Administrative/support role assignments require an existing `Admin` via `PUT /api/v1/admin/users/:userId/roles`.
2. **Duplicate Check:** Compute `normalizedEmail = email.trim().toUpperCase()`. Query `auth.Users` by `NormalizedEmail` (and `PhoneNumber` if provided). Return `409 Conflict` (`EMAIL_ALREADY_REGISTERED`) on conflict.
3. **Hash Password:** Hash with Argon2id.
4. **Database Transaction:**
   - Insert `auth.Users` (`IsEmailVerified = 0`, `EmailVerifiedAt = NULL`, `IsActive = 1`, `IsLocked = 0`, `FailedLoginAttempts = 0`).
   - Lookup `RoleId` in `auth.Roles` where `NormalizedRoleName = role.toUpperCase()` and `IsActive = 1`.
   - Insert `auth.UserRoles` (`UserId`, `RoleId`, `AssignedBy = NULL`).
   - If `auth.EmailVerificationTokens` table is present, generate a verification token and store its SHA-256 hash; dispatch verification email via mailer adapter.
   - Insert `core.AuditLogs` (`ActionType = 'INSERT'`, `SchemaName = 'auth'`, `TableName = 'Users'`, `RecordId = String(userId)`, `NewValues` excluding `PasswordHash`).
5. **Response:** `201 Created` returning sanitized user profile and `requiresEmailVerification: true` (or issuing initial tokens only if policy allows unverified login with restricted actions—see Section 6).

---

## 4. Login Flow & Account Lockout (`POST /api/v1/auth/login`)

### 4.1 Lockout Policy

- **Threshold:** `MAX_FAILED_LOGIN_ATTEMPTS = 5` consecutive failed attempts.
- **Duration:** `LOCKOUT_DURATION_MINUTES = 15` minutes (automatic time-based unlock) OR permanent administrative lock (`IsLocked = 1, LockoutEnd = NULL`) which requires an `Admin` to unlock.
- **Auto-Expiry Handling:** On login, if `user.IsLocked === true`:
  - If `user.LockoutEnd === null` -> administrative lock -> reject `403 Forbidden` (`ACCOUNT_LOCKED`) and log `SECURITY`.
  - If `user.LockoutEnd > now` -> active temporary lockout -> reject `403 Forbidden` (`ACCOUNT_LOCKED`, include `retryAfterSeconds` or generic retry guidance) and log `SECURITY`.
  - If `user.LockoutEnd <= now` -> temporary lockout expired -> proceed to password verification; if password succeeds, clear lock; if password fails, re-lock or increment counter cleanly.

### 4.2 Step-by-Step Login Execution

1. **Validate Input:** `email` and `password` via Zod.
2. **Lookup User & Roles:** Query `auth.Users` by `NormalizedEmail = email.trim().toUpperCase()` joined with active `auth.UserRoles` -> `auth.Roles`.
   - If user does not exist: perform a dummy Argon2id verification against a static dummy hash so response timing matches existing accounts, then return `401 Unauthorized` (`INVALID_CREDENTIALS`).
3. **Account Status Checks:**
   - If `!user.IsActive`: return `403 Forbidden` (`ACCOUNT_DEACTIVATED`) and audit `SECURITY`.
   - Evaluate `IsLocked` / `LockoutEnd` per Section 4.1.
4. **Verify Password:** Constant-time `argon2.verify(user.PasswordHash, password)`.
   - **On Failure:**
     - Increment `FailedLoginAttempts` atomically in DB.
     - If `newAttempts >= 5`: set `IsLocked = 1`, `LockoutEnd = now + 15m` (satisfying `CK_Users_Lockout`), and write `core.AuditLogs` (`ActionType = 'SECURITY'`, `NewValues = { reason: 'ACCOUNT_LOCKED_MAX_ATTEMPTS', failedAttempts }`).
     - Otherwise write `core.AuditLogs` (`ActionType = 'SECURITY'`, `NewValues = { reason: 'LOGIN_FAILED', failedAttempts }`).
     - Return `401 Unauthorized` (`INVALID_CREDENTIALS`).
   - **On Success:**
     - Reset `FailedLoginAttempts = 0`, `IsLocked = 0`, `LockoutEnd = NULL`, set `LastLoginAt = SYSUTCDATETIME()`.
     - Generate short-lived **Access JWT** + opaque **Refresh Token** (`TokenFamilyId = crypto.randomUUID()`, `TokenHash = SHA-256(rawToken)`).
     - Insert row into `auth.RefreshTokens` with `CreatedByIp`, `UserAgent`, `ExpiresAt`.
     - Write `core.AuditLogs` (`ActionType = 'LOGIN'`, `UserId`, `IpAddress`, `UserAgent`, `CorrelationId`).
     - Set `httpOnly` refresh cookie (`agrirent_rt`) and return `{ accessToken, expiresIn, user }`.

---

## 5. JWT Access Tokens & Refresh Token Rotation

### 5.1 Short-Lived JWT Access Token

- **Lifetime:** `15m` (`ACCESS_TOKEN_TTL_SECONDS = 900`).
- **Signing:** `HS256` with `>= 256-bit` secret (`JWT_ACCESS_SECRET`) or asymmetric `EdDSA`/`RS256` if keys are rotated across services.
- **Claims:**
  ```json
  {
    "sub": "10024",
    "roles": ["Farmer"],
    "jti": "c7a8e1b2-...",
    "iss": "agrirent-api",
    "aud": "agrirent-web",
    "iat": 1766052000,
    "exp": 1766052900
  }
  ```
- **Transport:** Sent in `Authorization: Bearer <token>` HTTP header and `socket.handshake.auth.token` for Socket.IO.
- **Frontend Storage:** Stored in React memory (auth context state), **never** in `localStorage` or `sessionStorage`, preventing XSS token exfiltration. On page reload, the client silently calls `POST /api/v1/auth/refresh` using the `httpOnly` cookie.

### 5.2 Refresh Token Cookie & Rotation (`auth.RefreshTokens`)

- **Token Generation:** `const rawToken = crypto.randomBytes(48).toString('base64url')`.
- **Database Storage:** `TokenHash = crypto.createHash('sha256').update(rawToken).digest()` (`binary(32)`). Plaintext refresh tokens are **never** stored in SQL Server.
- **Cookie Attributes:**
  - Name: `agrirent_rt`
  - `httpOnly: true` (inaccessible to `document.cookie`)
  - `secure: env.NODE_ENV === 'production'` (HTTPS-only in prod; `false` only on `http://localhost` dev)
  - `sameSite: 'lax'` (or `'strict'` when frontend & API share origin)
  - `path: '/api/v1/auth'` (limits cookie transmission strictly to auth endpoints)
  - `maxAge: 7 * 24 * 60 * 60 * 1000` (7 days; `ExpiresAt` matches `CreatedAt + 7 days`)

### 5.3 Rotation & Token Reuse Detection (`POST /api/v1/auth/refresh`)

Executed inside a SQL Server transaction with row locking (`UPDLOCK, HOLDLOCK` on the matching `auth.RefreshTokens` row):

1. Read `agrirent_rt` cookie; if missing -> `401 Unauthorized`.
2. Compute `tokenHash = SHA-256(rawToken)` and query `auth.RefreshTokens` + parent `auth.Users` + active `auth.UserRoles`.
3. If no row matches -> clear cookie, return `401 Unauthorized`.
4. **Reuse Detection (`row.RevokedAt !== null`):**
   - A previously rotated/revoked token was replayed (indicating theft or race outside normal rotation).
   - Immediately revoke **all** unrevoked tokens sharing `row.TokenFamilyId`:
     ```sql
     UPDATE auth.RefreshTokens
     SET RevokedAt = SYSUTCDATETIME(),
         RevocationReason = N'TOKEN_REUSE_DETECTED'
     WHERE TokenFamilyId = @TokenFamilyId
       AND RevokedAt IS NULL;
     ```
   - Write `core.AuditLogs` (`ActionType = 'SECURITY'`, `UserId = row.UserId`, `RecordId = String(row.RefreshTokenId)`, `NewValues = { tokenFamilyId, reason: 'TOKEN_REUSE_DETECTED' }`).
   - Clear cookie and return `401 Unauthorized` (`TOKEN_REUSE_DETECTED`).
5. **Expiry & User Validity Checks:**
   - If `row.ExpiresAt <= now` -> mark `RevokedAt = now, RevocationReason = 'EXPIRED'`, clear cookie, return `401`.
   - If `!user.IsActive || user.IsLocked` -> revoke family, clear cookie, return `403`.
6. **Rotate Token:**
   - Generate new `newRawToken` + `newTokenHash`, keeping the **same** `TokenFamilyId`.
   - Insert new `auth.RefreshTokens` row -> get `newRefreshTokenId`.
   - Update current row: `RevokedAt = SYSUTCDATETIME()`, `ReplacedByTokenId = newRefreshTokenId`, `RevocationReason = 'ROTATED'`.
   - Issue new short-lived Access JWT + set rotated `agrirent_rt` cookie.

### 5.4 Logout & Session Revocation

- `POST /api/v1/auth/logout`: hashes cookie token, revokes all active tokens in that `TokenFamilyId` (`RevocationReason = 'USER_LOGOUT'`), clears cookie, writes `core.AuditLogs` (`ActionType = 'LOGOUT'`), returns `204 No Content`.
- `POST /api/v1/auth/logout-all`: requires valid Access JWT, revokes every row in `auth.RefreshTokens` for `req.user.userId` where `RevokedAt IS NULL` (`RevocationReason = 'LOGOUT_ALL'`), clears cookie, writes `core.AuditLogs` (`ActionType = 'LOGOUT'`).

---

## 6. Server-Side RBAC Middleware

### 6.1 Middleware Chain

1. **`requireAuth`**:
   - Extracts `Authorization: Bearer <jwt>`.
   - Verifies signature (`jwt.verify`), `iss`, `aud`, and `exp`.
   - Queries `auth.Users` (minimal select: `UserId`, `IsActive`, `IsLocked`, `IsEmailVerified`, `PasswordChangedAt`) + active `auth.UserRoles` (`RoleName`), or validates against a short-TTL cache invalidated on role/password/lock changes.
   - Rejects if `PasswordChangedAt` is newer than token `iat` (forces re-auth after password reset/change).
   - Attaches immutable `req.user = { userId, roles, isEmailVerified }` to `Express.Request`.
2. **`requireRole(...allowedRoles: RoleName[])`**:
   - Checks `req.user.roles.some(r => allowedRoles.includes(r))`.
   - Returns `403 Forbidden` (`INSUFFICIENT_ROLE`) if unauthorized; logs `SECURITY` audit entry for repeated/admin-route violations.
3. **`requireVerifiedEmail`**:
   - Applied to state-changing marketplace/financial endpoints (`POST /equipment`, `POST /bookings`, `POST /payments/orders`, `POST /reviews`, `POST /disputes`) once email verification tables are enabled.
   - Returns `403 Forbidden` (`EMAIL_NOT_VERIFIED`) if `!req.user.isEmailVerified`.
4. **`requireOwnershipOrRole(resourceLoader, ...overrideRoles)`**:
   - Enforces IDOR protection at the resource level (e.g., `equipment.OwnerId === req.user.userId`, `conversationParticipants` membership).

### 6.2 Role Permission Matrix

| Capability / Module | `Farmer` | `EquipmentOwner` | `Support` | `Admin` |
| :--- | :---: | :---: | :---: | :---: |
| Browse catalog, agriculture, weather | Yes | Yes | Yes | Yes |
| Create/manage own bookings (as renter) | Yes | Yes *(if renting)* | Read (all) | Read/Cancel |
| Create/edit/block own equipment | No | Yes | No | Moderate/Suspend |
| Confirm/reject/start/complete booking | No | Yes *(own equipment)* | No | Override |
| Upload KYC documents (`OwnerDocuments`) | No | Yes | Verify/Reject | Verify/Reject |
| Initiate payments & view own transactions | Yes | Read *(own bookings)* | Read | Read |
| Request/process refunds | Request *(own)* | Request *(own)* | Read | Request & Process |
| Conversations & Notifications | Own only | Own only | Support threads | Own + Moderation |
| Reviews (create on completed booking) | Yes | No *(reviewee)* | Read | Moderate visibility |
| Disputes | Open/Evidence *(own)* | Open/Evidence *(own)* | Assign/Review/Resolve | Assign/Review/Resolve |
| Admin users, roles, audit logs, webhooks | No | No | Read users | Full (`Admin` only for roles/logs) |

---

## 7. Email Verification & Password Reset (Pending Additive SQL)

> **Database Prerequisite:** `auth.EmailVerificationTokens` and `auth.PasswordResetTokens` **do not exist yet** in live `AgriRentDB`. Their additive DDL is provided in `docs/sql/add-auth-token-tables.sql` for manual review and execution by the database owner.

### 7.1 Design Specification (Once Tables Are Applied)

- **Token Format:** 32-byte CSPRNG token (`crypto.randomBytes(32).toString('base64url')`) delivered via one-time link; **only** `SHA-256(rawToken)` (`binary(32)`) is persisted.
- **Email Verification (`auth.EmailVerificationTokens`):**
  - TTL: **24 hours**.
  - Requesting a resend revokes/invalidates any prior unused verification tokens for that `UserId` and enforces a cooldown (e.g., 60 seconds, rate-limited).
  - `POST /api/v1/auth/verify-email`: inside a transaction, locks token row, verifies `VerifiedAt IS NULL`, `RevokedAt IS NULL`, and `ExpiresAt > SYSUTCDATETIME()`, marks `VerifiedAt = SYSUTCDATETIME()`, and updates `auth.Users` setting **both** `IsEmailVerified = 1` and `EmailVerifiedAt = SYSUTCDATETIME()` (satisfying `CK_Users_EmailVerification`). Writes `SECURITY` audit log.
- **Password Reset (`auth.PasswordResetTokens`):**
  - TTL: **30 minutes**.
  - `POST /api/v1/auth/forgot-password`: **Always returns `202 Accepted` / `200 OK`** with a generic message (`"If an account exists for that email, a reset link has been sent"`) regardless of whether the email exists, preventing account enumeration.
  - `POST /api/v1/auth/reset-password`: validates token hash, enforces password policy, updates `PasswordHash` and `PasswordChangedAt = SYSUTCDATETIME()`, marks reset token `UsedAt = SYSUTCDATETIME()`, revokes **all** active `auth.RefreshTokens` for that user (`RevocationReason = 'PASSWORD_RESET'`), clears lockout (`FailedLoginAttempts = 0, IsLocked = 0, LockoutEnd = NULL`), and writes `SECURITY` audit log.

### 7.2 Local-Dev Unconfigured Mailer & Pending-Schema Behavior

- **Before `docs/sql/add-auth-token-tables.sql` is applied:** Backend startup checks `INFORMATION_SCHEMA.TABLES` for `auth.EmailVerificationTokens` and `auth.PasswordResetTokens`. If absent, email verification/reset endpoints fail gracefully with `503 Service Unavailable` (`FEATURE_PENDING_SCHEMA_MIGRATION`) and log a clear startup warning without crashing other modules.
- **Local Dev Mailer Adapter:** When SMTP/SES credentials are unconfigured in local development (`NODE_ENV !== 'production'`), the email service uses a `DevConsoleMailerAdapter` that writes verification/reset links to the local dev server log (never returned in HTTP responses!). In `production`, missing SMTP/SES configuration fails fast on startup or disables mail-dependent flows explicitly.
