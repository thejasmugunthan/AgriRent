# AgriRent Authentication & Authorization Design

This document specifies authentication, password hashing, JWT access tokens, `httpOnly` refresh token family rotation, account lockout, FastAPI RBAC dependencies, and pending email-verification/password-reset integration for the AgriRent **Python FastAPI** backend (`Backend/app/`) on SQL Server `AgriRentDB` (`THEJAS\SQLEXPRESS`) via **SQLAlchemy 2.x + pyodbc**.

> **Legacy Remediation Note:** The prototype `Backend/middleware/authMiddleware.js` only checked for the presence of a `Bearer` string without calling `jwt.verify()`, and `Backend/controllers/authController.js` signed 7-day tokens with `process.env.JWT_SECRET || "secret"`. Both are completely replaced by the FastAPI authentication pipeline below.

---

## 1. Database Backing (`auth.*` Schema)

| Table | Key Columns | Purpose |
| :--- | :--- | :--- |
| `auth.Users` | `UserId`, `FirstName`, `LastName`, `Email`, `NormalizedEmail`, `PhoneNumber`, `PasswordHash` (`nvarchar(512)`), `IsEmailVerified`, `IsActive`, `IsLocked`, `FailedLoginAttempts`, `LockoutEnd`, `PasswordChangedAt`, `LastLoginAt`, `EmailVerifiedAt`, `RowVersion` | Core identity, credentials, lockout & verification state |
| `auth.Roles` | `RoleId`, `RoleName`, `NormalizedRoleName`, `IsSystemRole`, `IsActive` | Pre-seeded roles: `Farmer` (`1`), `EquipmentOwner` (`2`), `Admin` (`3`), `Support` (`4`) |
| `auth.UserRoles` | `UserRoleId`, `UserId`, `RoleId`, `AssignedAt`, `AssignedBy` | Many-to-many user-to-role assignments |
| `auth.RefreshTokens` | `RefreshTokenId`, `UserId`, `TokenHash` (`binary(32)`), `TokenFamilyId` (`uniqueidentifier`), `CreatedAt`, `ExpiresAt`, `RevokedAt`, `ReplacedByTokenId`, `RevocationReason`, `CreatedByIp`, `UserAgent`, `RowVersion` | Opaque refresh token rotation & reuse detection |
| `auth.EmailVerificationTokens` *(pending)* | Defined in [`docs/sql/add-auth-token-tables.sql`](./sql/add-auth-token-tables.sql) (not yet in live `AgriRentDB`) | Single-use SHA-256 hashed email verification tokens |
| `auth.PasswordResetTokens` *(pending)* | Defined in [`docs/sql/add-auth-token-tables.sql`](./sql/add-auth-token-tables.sql) (not yet in live `AgriRentDB`) | Single-use SHA-256 hashed password reset tokens |

### Critical SQL Server `CHECK` Constraints to Satisfy

SQLAlchemy services and repositories **must** uphold these `AgriRentDB` constraints on every write:

1. **`CK_Users_NormalizedEmail` & `CK_Users_Email`**: Trim `Email` before persistence (`email.strip()`) and compute `NormalizedEmail = email.strip().upper()`.
2. **`CK_Users_PhoneNumber`**: `PhoneNumber` must be `None` or strict E.164 matching `^\+[1-9][0-9]{7,15}$` (`8..16` characters).
3. **`CK_Users_EmailVerification`**: Whenever `IsEmailVerified = True`, `EmailVerifiedAt` must be non-null; when `False`, `EmailVerifiedAt` must be `None`.
4. **`CK_Users_Lockout`**: `IsLocked = 1 OR LockoutEnd IS NULL`. Whenever setting `LockoutEnd`, `IsLocked` **must** be `True` (`1`). When unlocking, clear **both** `IsLocked = False` (`0`) and `LockoutEnd = None` in the same statement.
5. **`CK_Users_FailedLoginAttempts`**: `FailedLoginAttempts >= 0`.
6. **`CK_RefreshTokens_Revocation` & `CK_RefreshTokens_ReplacedBy`**: When rotating a refresh token, insert the replacement `auth.RefreshTokens` row first and call `session.flush()` to obtain `new_token.RefreshTokenId`, then update the old row setting **both** `RevokedAt = func.sysutcdatetime()` and `ReplacedByTokenId = new_token.RefreshTokenId` (`ReplacedByTokenId` can never be non-null while `RevokedAt IS NULL`, and cannot equal `RefreshTokenId`).

---

## 2. Password Hashing Policy (`pwdlib`)

- **Library:** `pwdlib` (`pwdlib[argon2]`, plus `bcrypt` support if verifying legacy hashes).
- **Primary Hasher (`Argon2Hasher`):**
  - Algorithm: **Argon2id** (PHC string stored in `auth.Users.PasswordHash` `nvarchar(512)`).
  - Recommended parameters: `memory_cost=65536` (64 MiB), `time_cost=3`, `parallelism=1`.
- **Legacy Bcrypt Compatibility & Transparent Upgrade:**
  - If existing/migrated accounts contain `$2a$` / `$2b$` bcrypt hashes (such as records migrated from legacy `bcrypt` hashing in `Backend/controllers/authController.js`), configure `pwdlib.PasswordHash((Argon2Hasher(), BcryptHasher()))`.
  - Use `valid, updated_hash = password_hash.verify_and_update(plain_password, user.PasswordHash)`:
    - Verifies either Argon2id or bcrypt in constant time.
    - When `updated_hash` is returned (i.e., a bcrypt hash verified successfully), immediately persist `user.PasswordHash = updated_hash` inside the login transaction so accounts transparently upgrade to Argon2id.
- **Pydantic v2 Password Input Policy:**
  - Minimum `10` characters, maximum `128` characters (avoids bcrypt 72-byte truncation issues and hashing DoS payloads).
  - Requires at least 1 uppercase letter, 1 lowercase letter, and 1 digit; rejects passwords containing the user's email local-part or known weak defaults.
- **Safety Rules:**
  - Never log plaintext passwords or `PasswordHash`.
  - Pydantic response schemas (`UserRead`, `AuthUserResponse`) **never** include `PasswordHash`; SQLAlchemy queries use explicit column projections or safe DTO serialization.

---

## 3. Registration Flow (`POST /api/v1/auth/register`)

1. **Validate Request (Pydantic v2, `extra="forbid"`):**
   - `firstName` (`1..100` trimmed), `lastName` (`1..100` trimmed), `email` (`<= 320` trimmed), `phoneNumber` (optional E.164), `password` (`10..128`), `role` (`Literal["Farmer", "EquipmentOwner"]`).
   - **Self-Registration Guard:** Only `Farmer` and `EquipmentOwner` are accepted on `/register`. Passing `Admin` or `Support` fails Pydantic validation with `422 Unprocessable Entity`. Elevated roles require an existing `Admin` via `PUT /api/v1/admin/users/{user_id}/roles`.
2. **Duplicate Check:**
   - Compute `normalized_email = payload.email.strip().upper()`.
   - Query `auth.Users` by `NormalizedEmail` (and `PhoneNumber` if provided). Return `409 Conflict` (`EMAIL_ALREADY_REGISTERED`) if found.
3. **Hash Password:**
   - `password_hash.hash(payload.password)` using `pwdlib` Argon2id.
4. **SQLAlchemy Transaction (`with session.begin():`):**
   - Insert `auth.Users` (`IsEmailVerified=False`, `EmailVerifiedAt=None`, `IsActive=True`, `IsLocked=False`, `FailedLoginAttempts=0`).
   - Query `auth.Roles` where `NormalizedRoleName == payload.role.upper()` and `IsActive == True`.
   - Insert `auth.UserRoles` (`UserId=user.UserId`, `RoleId=role.RoleId`, `AssignedBy=None`).
   - If `auth.EmailVerificationTokens` exists in `AgriRentDB`, generate a verification token, store its SHA-256 hash, and dispatch verification email via the mailer adapter.
   - Insert `core.AuditLogs` (`ActionType="INSERT"`, `SchemaName="auth"`, `TableName="Users"`, `RecordId=str(user.UserId)`, `NewValues` excluding `PasswordHash`, `IpAddress`, `UserAgent`, `CorrelationId`).
5. **Response:** `201 Created` returning sanitized `UserResponse` and `requiresEmailVerification: true`.

---

## 4. Login, Logout & Account Lockout

### 4.1 Account Lockout Policy (`IsLocked`, `FailedLoginAttempts`, `LockoutEnd`)

- **Threshold:** `MAX_FAILED_LOGIN_ATTEMPTS = 5` consecutive failed password checks.
- **Lockout Duration:** `LOCKOUT_DURATION_MINUTES = 15` minutes for automated brute-force protection, OR permanent administrative lock (`IsLocked = True, LockoutEnd = None`) which only an `Admin` can clear.
- **Lock Evaluation Rules on Login:**
  1. If `user.IsLocked` and `user.LockoutEnd is None`: administrative lock -> reject with `403 Forbidden` (`ACCOUNT_LOCKED`) and log `SECURITY` in `core.AuditLogs`.
  2. If `user.IsLocked` and `user.LockoutEnd > utcnow`: active temporary lockout -> reject with `403 Forbidden` (`ACCOUNT_LOCKED`) and log `SECURITY`.
  3. If `user.IsLocked` and `user.LockoutEnd <= utcnow`: temporary lockout window has elapsed -> proceed to password verification:
     - On valid password: reset `FailedLoginAttempts = 0`, `IsLocked = False`, `LockoutEnd = None` (satisfying `CK_Users_Lockout`).
     - On invalid password: set `FailedLoginAttempts = 1`, `IsLocked = False`, `LockoutEnd = None` (or re-lock according to policy) and return `401`.

### 4.2 Login Execution (`POST /api/v1/auth/login`)

1. **Validate Input:** Pydantic v2 `LoginRequest(email, password)`.
2. **User & Role Lookup:** Query `auth.Users` by `NormalizedEmail = email.strip().upper()`, joined with active `auth.UserRoles` -> `auth.Roles` (`IsActive = True`).
   - If user does not exist: execute `password_hash.verify(password, DUMMY_ARGON2_HASH)` to equalize timing and prevent user enumeration, then return `401 Unauthorized` (`INVALID_CREDENTIALS`).
3. **Account Status & Lockout Check:**
   - If `not user.IsActive`: write `SECURITY` audit entry and return `403 Forbidden` (`ACCOUNT_DEACTIVATED`).
   - Evaluate `IsLocked` / `LockoutEnd` per Section 4.1.
4. **Password Verification (`pwdlib`):**
   - Call `verified, updated_hash = password_hash.verify_and_update(password, user.PasswordHash)`.
   - **On Failure:**
     - Increment `FailedLoginAttempts` atomically in SQLAlchemy (`attempts = (0 if expired_lockout else user.FailedLoginAttempts) + 1`).
     - If `attempts >= 5`: set `IsLocked = True` and `LockoutEnd = utcnow + timedelta(minutes=15)`, and write `core.AuditLogs` (`ActionType="SECURITY"`, `NewValues={"reason": "ACCOUNT_LOCKED_MAX_ATTEMPTS", "failedAttempts": attempts}`).
     - Else: write `core.AuditLogs` (`ActionType="SECURITY"`, `NewValues={"reason": "LOGIN_FAILED", "failedAttempts": attempts}`).
     - Commit and return `401 Unauthorized` (`INVALID_CREDENTIALS`).
   - **On Success:**
     - Reset `FailedLoginAttempts = 0`, `IsLocked = False`, `LockoutEnd = None`, set `LastLoginAt = func.sysutcdatetime()`, and apply `updated_hash` if bcrypt->Argon2id upgrade triggered.
     - Generate Access JWT (`python-jose`) and opaque Refresh Token (`TokenFamilyId = uuid.uuid4()`, `TokenHash = hashlib.sha256(raw_token.encode()).digest()`).
     - Insert `auth.RefreshTokens` row (`CreatedByIp`, `UserAgent`, `ExpiresAt = utcnow + timedelta(days=7)`).
     - Write `core.AuditLogs` (`ActionType="LOGIN"`, `SchemaName="auth"`, `TableName="Users"`, `RecordId=str(user.UserId)`).
     - Set `httpOnly` cookie `agrirent_rt` on the FastAPI `Response` and return `{ accessToken, expiresIn, user }`.

### 4.3 Logout & Global Session Revocation

- **`POST /api/v1/auth/logout`:**
  - Reads `agrirent_rt` cookie (if present), computes `SHA-256` hash, looks up `TokenFamilyId`, and revokes all unrevoked tokens in that family (`RevokedAt = func.sysutcdatetime()`, `RevocationReason = "USER_LOGOUT"`).
  - Writes `core.AuditLogs` (`ActionType="LOGOUT"`, `TableName="RefreshTokens"`).
  - Deletes `agrirent_rt` cookie (`response.delete_cookie(key="agrirent_rt", path="/api/v1/auth")`) and returns `204 No Content`.
- **`POST /api/v1/auth/logout-all`:**
  - Requires valid Access JWT (`get_current_user`).
  - Revokes every row in `auth.RefreshTokens` where `UserId == current_user.user_id` and `RevokedAt IS NULL` (`RevocationReason = "LOGOUT_ALL"`).
  - Writes `core.AuditLogs` (`ActionType="LOGOUT"`), clears `agrirent_rt` cookie, and returns `204 No Content`.

---

## 5. JWT Access Tokens (`python-jose`) & Refresh Token Rotation

### 5.1 Short-Lived JWT Access Token (`python-jose`)

- **Library:** `python-jose` (`from jose import jwt, JWTError, ExpiredSignatureError`).
- **Algorithm & Key:** `HS256` signed with `settings.JWT_ACCESS_SECRET.get_secret_value()` (`>= 32` random bytes, managed via `pydantic-settings`).
- **Lifetime:** `15` minutes (`ACCESS_TOKEN_TTL_SECONDS = 900`).
- **Standard Claims:**
  ```json
  {
    "sub": "10024",
    "roles": ["Farmer"],
    "jti": "c7a8e1b2-9431-4f88-a2b1-71d2e83c1049",
    "iss": "agrirent-api",
    "aud": "agrirent-web",
    "iat": 1766052000,
    "exp": 1766052900
  }
  ```
- **Token Invalidation on Password Change:** `get_current_user` compares `token_payload["iat"]` against `auth.Users.PasswordChangedAt`; if `PasswordChangedAt` is newer than `iat`, the JWT is rejected with `401 Unauthorized` (`TOKEN_REVOKED`).
- **Frontend Storage Rule:** The React client keeps the Access JWT exclusively in **in-memory state** (never `localStorage` or `sessionStorage`). On full page reload, the client silently calls `POST /api/v1/auth/refresh` using the `httpOnly` cookie.
- **WebSocket Transport (`/api/v1/ws`):** Client sends `{ "type": "auth", "token": "<jwt>" }` as the initial JSON frame over WSS/WS so the JWT never appears in URL query strings or server access logs.

### 5.2 Refresh Token Cookie & Rotation (`auth.RefreshTokens`)

- **Generation:** `raw_token = secrets.token_urlsafe(48)` (64 URL-safe characters, 384 bits of entropy).
- **Database Storage:** `token_hash = hashlib.sha256(raw_token.encode("ascii")).digest()` stored in `auth.RefreshTokens.TokenHash` (`binary(32)`). Plaintext refresh tokens are **never** stored in `AgriRentDB`.
- **FastAPI Cookie Attributes:**
  - `key="agrirent_rt"`
  - `httponly=True` (inaccessible to `document.cookie`)
  - `secure=settings.is_production` (`True` over HTTPS in staging/prod; `False` only on local `http://localhost`)
  - `samesite="lax"` (`"strict"` if API & web share exact site)
  - `path="/api/v1/auth"` (cookie is never sent to non-auth routes)
  - `max_age=7 * 24 * 60 * 60` (7 days, matching `ExpiresAt = CreatedAt + 7 days`)

### 5.3 Rotation & Replay Detection (`POST /api/v1/auth/refresh`)

Executed inside a SQLAlchemy transaction locking the matching token row with SQL Server `WITH (UPDLOCK, HOLDLOCK)`:

1. Read `agrirent_rt` cookie; if missing -> return `401 Unauthorized` (`UNAUTHORIZED`).
2. Compute `token_hash = hashlib.sha256(raw_token.encode("ascii")).digest()` and query `auth.RefreshTokens` with `UPDLOCK, HOLDLOCK` (`text()` or `.with_hint(..., "WITH (UPDLOCK, HOLDLOCK)")`) plus parent `auth.Users` and active `auth.UserRoles`.
3. If no row matches -> clear `agrirent_rt` cookie and return `401 Unauthorized`.
4. **Replay / Reuse Detection (`row.RevokedAt is not None`):**
   - A previously rotated or revoked refresh token was replayed (indicating token theft or an unauthorized clone).
   - Immediately revoke **all** unrevoked tokens in the same `TokenFamilyId`:
     ```sql
     UPDATE auth.RefreshTokens
     SET RevokedAt = SYSUTCDATETIME(),
         RevocationReason = N'TOKEN_REUSE_DETECTED'
     WHERE TokenFamilyId = :token_family_id
       AND RevokedAt IS NULL;
     ```
   - Write `core.AuditLogs` (`ActionType="SECURITY"`, `SchemaName="auth"`, `TableName="RefreshTokens"`, `RecordId=str(row.RefreshTokenId)`, `UserId=row.UserId`, `NewValues={"tokenFamilyId": str(row.TokenFamilyId), "reason": "TOKEN_REUSE_DETECTED"}`).
   - Clear cookie and return `401 Unauthorized` (`TOKEN_REUSE_DETECTED`).
5. **Expiry & User Validity Checks:**
   - If `row.ExpiresAt <= utcnow` -> update `RevokedAt = utcnow`, `RevocationReason = "EXPIRED"`, clear cookie, return `401`.
   - If `not user.IsActive or user.IsLocked` -> revoke family (`"ACCOUNT_DISABLED_OR_LOCKED"`), clear cookie, return `403`.
6. **Atomic Rotation (Upholding `CK_RefreshTokens_Revocation` & `CK_RefreshTokens_ReplacedBy`):**
   - Generate `new_raw_token` and `new_token_hash`, preserving `TokenFamilyId = row.TokenFamilyId`.
   - Insert new `auth.RefreshTokens` row -> `session.flush()` to obtain `new_row.RefreshTokenId`.
   - Update old `row` setting `RevokedAt = utcnow`, `ReplacedByTokenId = new_row.RefreshTokenId`, and `RevocationReason = "ROTATED"`.
   - Issue new 15-minute Access JWT and set rotated `agrirent_rt` cookie.

---

## 6. FastAPI RBAC Dependencies (`require_roles(...)`)

Authorization is enforced declaratively via FastAPI `Depends(...)` dependency injection in `Backend/app/dependencies/auth.py`.

### 6.1 Dependency Chain

1. **`get_current_user`:**
   - Extracts `HTTPBearer` token from `Authorization: Bearer <jwt>`.
   - Calls `jwt.decode(token, secret, algorithms=["HS256"], audience="agrirent-web", issuer="agrirent-api")`.
   - Loads `auth.Users` (`UserId`, `IsActive`, `IsLocked`, `IsEmailVerified`, `PasswordChangedAt`) and active `auth.UserRoles` (`auth.Roles.RoleName` where `auth.Roles.IsActive = 1`).
   - Rejects with `401` if user not found or `PasswordChangedAt > token_iat`; rejects with `403` if `not IsActive` or `IsLocked`.
   - Returns an immutable `CurrentUser(user_id: int, roles: frozenset[RoleName], is_email_verified: bool)`.
2. **`require_roles(*allowed_roles: RoleName)`:**
   - Factory returning an async/sync FastAPI dependency that depends on `get_current_user`:
     ```python
     def require_roles(*allowed_roles: RoleName):
         allowed = frozenset(allowed_roles)
         def _role_guard(
             current_user: CurrentUser = Depends(get_current_user),
         ) -> CurrentUser:
             if not (current_user.roles & allowed):
                 raise ForbiddenError(
                     code="INSUFFICIENT_ROLE",
                     message="You do not have permission to perform this action.",
                 )
             return current_user
         return _role_guard
     ```
   - Logs a `SECURITY` entry in `core.AuditLogs` for sensitive/admin authorization failures.
3. **`require_verified_email`:**
   - Dependency chained after `get_current_user` on state-changing marketplace/payment endpoints (`POST /equipment`, `POST /bookings`, `POST /payments/orders`, `POST /reviews`, `POST /disputes`) once `auth.EmailVerificationTokens` is applied.
   - Raises `403 Forbidden` (`EMAIL_NOT_VERIFIED`) if `not current_user.is_email_verified`.
4. **Resource Ownership Dependencies:**
   - Dedicated FastAPI dependencies (`require_equipment_owner`, `require_booking_participant`, `require_conversation_participant`) enforce server-side IDOR protection by comparing database owner/participant columns against `current_user.user_id`.

### 6.2 Role Permission Matrix

| Capability / Module | `Farmer` | `EquipmentOwner` | `Support` | `Admin` |
| :--- | :---: | :---: | :---: | :---: |
| Browse equipment, agriculture, weather | Yes | Yes | Yes | Yes |
| Create/manage own bookings (as renter) | Yes | Yes *(if renting)* | Read (all) | Read / Cancel |
| Create/edit/block own equipment | No | Yes | No | Moderate / Suspend |
| Confirm/reject/start/complete booking | No | Yes *(own equipment)* | No | Override |
| Upload KYC documents (`market.OwnerDocuments`) | No | Yes | Verify / Reject | Verify / Reject |
| Initiate payments & view own transactions | Yes | Read *(own bookings)* | Read | Read |
| Request / process refunds | Request *(own)* | Request *(own)* | Read | Request & Process |
| Conversations & Notifications | Own only | Own only | Support threads | Own + Moderation |
| Reviews (create on `COMPLETED` booking) | Yes | No *(reviewee)* | Read | Moderate visibility |
| Disputes | Open / Evidence *(own)* | Open / Evidence *(own)* | Assign / Resolve | Assign / Resolve |
| Admin users, roles, audit logs, webhooks | No | No | Read users | Full (`Admin` only for roles & logs) |

---

## 7. Pending `EmailVerificationTokens` & `PasswordResetTokens` Integration

> **Database Status:** `auth.EmailVerificationTokens` and `auth.PasswordResetTokens` **do not exist yet** in the 30 live tables of `AgriRentDB`. Their non-destructive additive DDL is staged in [`docs/sql/add-auth-token-tables.sql`](./sql/add-auth-token-tables.sql) for manual review and execution by the database owner.

### 7.1 Startup Detection & Graceful Degradation

- During FastAPI lifespan startup, `Backend/app/core/db.py` inspects `INFORMATION_SCHEMA.TABLES` for `auth.EmailVerificationTokens` and `auth.PasswordResetTokens` and records feature flags `email_verification_table_ready` and `password_reset_table_ready`.
- **Before the SQL script is executed:**
  - Startup logs an explicit warning (`auth.EmailVerificationTokens / auth.PasswordResetTokens missing; apply docs/sql/add-auth-token-tables.sql`).
  - Calling `/verify-email`, `/resend-verification`, `/forgot-password`, or `/reset-password` fails cleanly with **`503 Service Unavailable`** (`FEATURE_PENDING_SCHEMA_MIGRATION`) without impacting registration, login, refresh rotation, or any other module.
  - `require_verified_email` enforces verification strictly only once `email_verification_table_ready` is enabled (or configured via `REQUIRE_EMAIL_VERIFICATION`).

### 7.2 Full Token Behavior (Once Tables Are Applied)

- **Token Format:** `raw_token = secrets.token_urlsafe(32)` delivered via one-time link; **only** `hashlib.sha256(raw_token.encode()).digest()` (`binary(32)`) is persisted in SQL Server.
- **Email Verification (`auth.EmailVerificationTokens`):**
  - TTL: **24 hours** (`ExpiresAt > CreatedAt`).
  - Resending revokes prior unverified tokens for that `UserId` (`RevokedAt = func.sysutcdatetime()`) subject to a 60-second cooldown and rate limit.
  - `POST /api/v1/auth/verify-email`: inside a SQLAlchemy transaction, locks token row (`UPDLOCK, HOLDLOCK`), confirms `VerifiedAt IS NULL`, `RevokedAt IS NULL`, and `ExpiresAt > utcnow`, sets `VerifiedAt = utcnow` (note: column is `VerifiedAt`, upholding `CK_EmailVerificationTokens_State`), updates `auth.Users` setting **both** `IsEmailVerified = True` and `EmailVerifiedAt = utcnow` (`CK_Users_EmailVerification`), and writes `core.AuditLogs` (`SECURITY`).
- **Password Reset (`auth.PasswordResetTokens`):**
  - TTL: **30 minutes**.
  - `POST /api/v1/auth/forgot-password`: **Always returns `202 Accepted`** with a generic message (`"If an account exists for that email, a reset link has been sent"`) regardless of whether the email exists, preventing account enumeration.
  - `POST /api/v1/auth/reset-password`: validates `TokenHash`, `UsedAt IS NULL`, `RevokedAt IS NULL`, `ExpiresAt > utcnow`; validates password policy; hashes new password with `pwdlib` Argon2id; sets `UsedAt = utcnow` and `UsedByIp`; updates `auth.Users` (`PasswordHash`, `PasswordChangedAt = utcnow`, `FailedLoginAttempts = 0`, `IsLocked = False`, `LockoutEnd = None`); revokes **all** active `auth.RefreshTokens` for that user (`RevocationReason = "PASSWORD_RESET"`); and writes `core.AuditLogs` (`SECURITY`).
- **Local-Dev Mailer Adapter:** When SMTP/SES settings are unconfigured in `development`, a `DevConsoleMailerAdapter` logs verification/reset links to the local server logger (never returned in HTTP JSON responses). In `production`, missing SMTP/SES configuration fails startup validation or disables outbound mail cleanly.
