# AgriRentDB Database Integration Guide (Python SQLAlchemy 2.x + pyodbc)

> **Scope:** Authoritative database connectivity, `pydantic-settings` configuration, strict schema immutability rules, connection pooling, FastAPI session lifecycle, `rowversion` optimistic concurrency, filtered-index handling, and `UPDLOCK, HOLDLOCK` double-booking prevention for `AgriRentDB` on `THEJAS\SQLEXPRESS`.
>
> **Companion Docs:** [database-schema-reference.md](./database-schema-reference.md) | [add-auth-token-tables.sql](./sql/add-auth-token-tables.sql)

---

## 1. Verified Driver Stack & SQL Server Environment

### Live Connectivity Verification

Direct verification against the live local SQL Server instance succeeded with Windows Authentication:

| Component | Verified Value / Requirement | Notes |
|---|---|---|
| **SQL Server Instance** | `THEJAS\SQLEXPRESS` | Microsoft SQL Server 2025 (RTM) `17.0.1000.7`, Express Edition |
| **Target Database** | `AgriRentDB` | `30` tables across `8` schemas, `317` columns, `49` FKs, `77` CHECKs |
| **Isolation Settings** | `RCSI = OFF`, `Snapshot = OFF` | Default `READ COMMITTED` locking; requires `UPDLOCK, HOLDLOCK` for booking ranges |
| **ODBC Driver** | `ODBC Driver 18 for SQL Server` | Installed and verified via `pyodbc.drivers()` |
| **DBAPI Driver** | `pyodbc >= 5.3.0` | Verified locally with `pyodbc 5.3.0` |
| **ORM / Core** | **Target `sqlalchemy >= 2.0.36` in `backend/.venv` & `intelligence/.venv`** | Verified locally on `2.0.29` returning `('AgriRentDB', 30)`, which emits `SAWarning: Unrecognized server version info '17.0.1000.7'` on SQL Server 2025; upgrade to `>=2.0.36` inside both `backend/.venv` and `intelligence/.venv` (`intelligence/` connects read-only). |

> [!NOTE]
> Unlike Node/Prisma's Rust `tiberius` driver (which requires TCP/IP port `1433` or `SQLBrowser`), Windows `pyodbc` + `ODBC Driver 18 for SQL Server` connects directly to `THEJAS\SQLEXPRESS` over local Windows Shared Memory / named-instance resolution using Windows Authentication (`Trusted_Connection=yes;TrustServerCertificate=yes;`). For remote hosts or Dockerized Linux services, enable TCP/IP on SQL Server (`1433`) and configure SQL/service-identity auth.

---

## 2. Connection Strings & `pydantic-settings` Configuration

**Never hardcode credentials, passwords, or secrets in source code.** All database parameters must be injected via environment variables (or a secrets manager in production) and validated through `pydantic-settings` in `backend/app/core/config.py` (read-write API service) and `intelligence/app/core/config.py` (read-only intelligence service).

### Local Development (Windows Authentication)

Exact verified ODBC connection string for local `THEJAS\SQLEXPRESS`:

```text
DRIVER={ODBC Driver 18 for SQL Server};SERVER=THEJAS\SQLEXPRESS;DATABASE=AgriRentDB;Trusted_Connection=yes;TrustServerCertificate=yes;
```

Example local `.env` (gitignored, never committed):

```env
APP_ENV=development
DB_AUTH_MODE=windows
DB_DRIVER=ODBC Driver 18 for SQL Server
DB_SERVER=THEJAS\SQLEXPRESS
DB_NAME=AgriRentDB
DB_TRUST_SERVER_CERTIFICATE=yes
DB_POOL_SIZE=10
DB_MAX_OVERFLOW=20
DB_POOL_TIMEOUT=30
DB_POOL_RECYCLE=1800
```

### Production / Linux Containers / Cloud SQL Server (Service Identity or SQL Auth)

In Linux containers, ECS tasks, or cloud environments (e.g., AWS RDS for SQL Server) where Windows SSPI (`Trusted_Connection=yes`) is unavailable, authenticate using a dedicated least-privilege SQL service identity injected at runtime via environment variables / AWS Secrets Manager:

```env
APP_ENV=production
DB_AUTH_MODE=sql
DB_DRIVER=ODBC Driver 18 for SQL Server
DB_SERVER=agrirent-prod.xxxx.ap-south-1.rds.amazonaws.com,1433
DB_NAME=AgriRentDB
DB_USER=agrirent_app_svc
DB_PASSWORD=<injected-from-secrets-manager>
DB_ENCRYPT=yes
DB_TRUST_SERVER_CERTIFICATE=no
```

> [!IMPORTANT]
> - `TrustServerCertificate=yes` is permitted **only** for local development against `THEJAS\SQLEXPRESS`'s self-signed certificate. Production deployments **must** enforce `Encrypt=yes;TrustServerCertificate=no;` with a trusted CA certificate.
> - Always URL-encode the full ODBC string with `urllib.parse.quote_plus(...)` when constructing `mssql+pyodbc:///?odbc_connect=...` so special characters (`\`, `;`, spaces, password symbols) never break URL parsing.

### `pydantic-settings` Configuration Pattern (`backend/app/core/config.py`)

```python
from functools import lru_cache
from typing import Literal
from urllib.parse import quote_plus

from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class DatabaseSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: Literal["development", "staging", "production", "test"] = "development"
    db_auth_mode: Literal["windows", "sql"] = "windows"
    db_driver: str = "ODBC Driver 18 for SQL Server"
    db_server: str = r"THEJAS\SQLEXPRESS"
    db_name: str = "AgriRentDB"
    db_user: str | None = None
    db_password: SecretStr | None = None
    db_encrypt: Literal["yes", "no"] = "yes"
    db_trust_server_certificate: Literal["yes", "no"] = "yes"

    # SQLAlchemy QueuePool settings
    db_pool_size: int = 10
    db_max_overflow: int = 20
    db_pool_timeout: int = 30
    db_pool_recycle: int = 1800
    db_echo_sql: bool = False

    @model_validator(mode="after")
    def validate_auth_and_tls(self) -> "DatabaseSettings":
        if self.db_auth_mode == "sql" and (not self.db_user or not self.db_password):
            raise ValueError("DB_USER and DB_PASSWORD are required when DB_AUTH_MODE=sql")
        if self.app_env == "production" and self.db_trust_server_certificate == "yes":
            raise ValueError("DB_TRUST_SERVER_CERTIFICATE must be 'no' in production")
        return self

    @property
    def odbc_connection_string(self) -> str:
        parts = [
            f"DRIVER={{{self.db_driver}}}",
            f"SERVER={self.db_server}",
            f"DATABASE={self.db_name}",
        ]
        if self.db_auth_mode == "windows":
            parts.append("Trusted_Connection=yes")
        else:
            assert self.db_user is not None and self.db_password is not None
            parts.append(f"UID={self.db_user}")
            parts.append(f"PWD={self.db_password.get_secret_value()}")
            parts.append(f"Encrypt={self.db_encrypt}")
        parts.append(f"TrustServerCertificate={self.db_trust_server_certificate}")
        return ";".join(parts) + ";"

    @property
    def sqlalchemy_database_url(self) -> str:
        return f"mssql+pyodbc:///?odbc_connect={quote_plus(self.odbc_connection_string)}"


@lru_cache
def get_db_settings() -> DatabaseSettings:
    return DatabaseSettings()
```

---

## 3. Strict Schema Immutability Rules

`AgriRentDB` is the **authoritative, pre-existing database** (30 tables across 8 schemas, 317 columns, 49 `NO_ACTION` foreign keys, 77 `CHECK` constraints, 71 named `DEFAULT` constraints, 4 filtered indexes, 12 `rowversion` columns, and 7 pre-seeded reference tables).

### Non-Negotiable Rules

1. **NEVER call `Base.metadata.create_all(bind=engine)` or `Base.metadata.drop_all()`.** Application startup, tests, and CLI scripts must never create, drop, or alter tables via SQLAlchemy metadata.
2. **NEVER rename columns, change column types, or strip constraints.** Python ORM attributes map onto exact existing column names (e.g., `mapped_column("UserId", ...)`).
3. **NEVER run destructive migrations** (including auto-generated Alembic DDL diffs or `DROP`/`ALTER` statements against existing tables).
4. **Pending Auth Token Tables (`EmailVerificationTokens`, `PasswordResetTokens`):** These two tables **do not exist** in the 30 live tables of `AgriRentDB`. They remain documented in [`docs/sql/add-auth-token-tables.sql`](./sql/add-auth-token-tables.sql) **pending explicit user approval and manual execution**. Do not execute that DDL automatically from application code, and do not assume those tables exist at runtime until executed.

### Approved Additive Evolution Workflow

When a schema change is explicitly approved by the user:
1. Author an additive, non-destructive T-SQL script under `docs/sql/` guarded by `OBJECT_ID` checks.
2. Validate syntax with `SET PARSEONLY ON` using `sqlcmd` (never modifying live objects during validation).
3. Have the user/DBA execute the script manually against `AgriRentDB`.
4. Add or update the corresponding declarative model in `backend/app/models/*.py` and update [`docs/database-schema-reference.md`](./database-schema-reference.md).

---

## 4. Connection Pooling, `SessionLocal`, FastAPI `get_db()`, and Health Checks

### Engine, `QueuePool`, and `SessionLocal` (`backend/app/core/database.py` & `intelligence/app/core/database.py`)

```python
from collections.abc import Generator

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import QueuePool

from app.core.config import get_db_settings

settings = get_db_settings()

engine = create_engine(
    settings.sqlalchemy_database_url,
    poolclass=QueuePool,
    pool_size=settings.db_pool_size,
    max_overflow=settings.db_max_overflow,
    pool_timeout=settings.db_pool_timeout,
    pool_recycle=settings.db_pool_recycle,
    pool_pre_ping=True,
    fast_executemany=True,
    echo=settings.db_echo_sql,
)

SessionLocal = sessionmaker(
    bind=engine,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,
)


def get_db() -> Generator[Session, None, None]:
    """FastAPI request-scoped SQLAlchemy session dependency with safe rollback."""
    db = SessionLocal()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
```

### Pooling & Transaction Lifecycle Guidelines

- **`pool_pre_ping=True` + `pool_recycle=1800`:** Protects `QueuePool` against stale TCP/ODBC connections closed by SQL Server or network idle timeouts.
- **Explicit Transaction Boundaries:** Services/repositories own `db.commit()` (or `with db.begin():` for atomic multi-step mutations). `get_db()` guarantees `db.rollback()` on any unhandled exception and `db.close()` in `finally:` so checked-out connections always return cleanly to `QueuePool`.
- **`fast_executemany=True`:** Enables `pyodbc` bulk parameter binding optimization when inserting batch records.
- **App Shutdown Cleanup:** Call `engine.dispose()` in FastAPI's `lifespan` shutdown hook to close pooled ODBC handles cleanly.

### Database Health Check (`/api/v1/health/db`)

Use a lightweight, read-only query against `sys.tables` to verify both database connectivity and expected schema presence:

```python
def check_database_health(db: Session) -> dict[str, str | int]:
    row = db.execute(
        text("SELECT DB_NAME() AS db_name, COUNT(*) AS table_count FROM sys.tables;")
    ).one()
    return {
        "database": str(row.db_name),
        "table_count": int(row.table_count),
    }
```

On the verified local `AgriRentDB` instance, this query returns `('AgriRentDB', 30)`. Never include raw connection strings, driver details, or ODBC error stack traces in public `/api/v1/health/db` error payloads—log full diagnostics server-side and return a sanitized `503 Service Unavailable` response.

---

## 5. Optimistic Concurrency with `rowversion` (`TIMESTAMP`)

### Tables Protected by `RowVersion` (12 Tables)

| Schema | Tables with `RowVersion rowversion NOT NULL` |
|---|---|
| `auth` | `auth.Users`, `auth.Roles`, `auth.RefreshTokens` |
| `core` | `core.States`, `core.Districts`, `core.Addresses` |
| `market` | `market.EquipmentCategories`, `market.Equipment`, `market.OwnerDocuments` |
| `booking` | `booking.Bookings` |
| `billing` | `billing.PaymentOrders` |
| `engagement` | `engagement.Disputes` |

### SQLAlchemy 2.x + pyodbc `TIMESTAMP` Rules

- SQL Server `rowversion` (`timestamp`) is an auto-incrementing 8-byte binary token returned by `pyodbc` as `bytes`.
- Map it on the ORM model as:
  ```python
  from sqlalchemy import FetchedValue
  from sqlalchemy.dialects.mssql import TIMESTAMP
  from sqlalchemy.orm import Mapped, mapped_column

  row_version: Mapped[bytes] = mapped_column(
      "RowVersion", TIMESTAMP, server_default=FetchedValue(), nullable=False
  )
  ```
- **Never** assign or mutate `row_version` in `INSERT` or `UPDATE` values—SQL Server generates it automatically.
- Expose `RowVersion` to API clients as a base64 (or hex) concurrency token / `ETag`, decode back to `bytes` on write requests, and enforce it explicitly in the `UPDATE ... WHERE` clause:

```python
from datetime import datetime, timezone
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models.booking import Booking, BookingStatusHistory


class OptimisticConcurrencyError(Exception):
    """Raised when RowVersion no longer matches the persisted row."""


def update_booking_status_with_version(
    db: Session,
    *,
    booking_id: int,
    expected_row_version: bytes,
    new_status: str,
    changed_by: int,
    reason: str | None = None,
) -> Booking:
    current = db.execute(
        select(Booking.booking_id, Booking.status).where(Booking.booking_id == booking_id)
    ).one_or_none()
    if current is None:
        raise LookupError(f"Booking {booking_id} not found")

    stmt = (
        update(Booking)
        .where(
            Booking.booking_id == booking_id,
            Booking.row_version == expected_row_version,
        )
        .values(
            status=new_status,
            updated_at=datetime.now(timezone.utc).replace(tzinfo=None),
        )
    )
    result = db.execute(stmt)
    if result.rowcount == 0:
        raise OptimisticConcurrencyError(
            f"Concurrent modification detected for booking {booking_id}"
        )  # Map to HTTP 409 Conflict

    db.add(
        BookingStatusHistory(
            booking_id=booking_id,
            previous_status=current.status,
            new_status=new_status,
            changed_by=changed_by,
            change_reason=reason,
        )
    )
    db.commit()
    return db.get(Booking, booking_id)
```

---

## 6. Double-Booking Prevention (`UPDLOCK, HOLDLOCK` Transaction Locking)

### Why Plain `SELECT` + `INSERT` Fails

`AgriRentDB` runs with `READ_COMMITTED_SNAPSHOT = OFF` and has no SQL Server range-exclusion constraints on `[StartAt, EndAt)`. Under default `READ COMMITTED`, two concurrent booking requests for overlapping dates on the same machine can both read zero conflicts and both insert overlapping bookings.

### Authoritative SQLAlchemy 2.x Locking Pattern

Serialize booking creation and owner availability-block mutations **per `EquipmentId`** by locking the parent `market.Equipment` row first with `WITH (UPDLOCK, HOLDLOCK)`, then checking `booking.Bookings` and `market.EquipmentAvailabilityBlocks` under `WITH (UPDLOCK, HOLDLOCK)` inside the same transaction:

```python
from datetime import datetime
from decimal import Decimal

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.models.booking import Booking, BookingStatusHistory
from app.models.market import EquipmentAvailabilityBlock


def create_booking_safely(
    db: Session,
    *,
    equipment_id: int,
    renter_id: int,
    pickup_address_id: int | None,
    delivery_address_id: int | None,
    start_at: datetime,
    end_at: datetime,
    rental_days: int,
    booking_number: str,
    renter_notes: str | None = None,
) -> Booking:
    with db.begin():
        # 1. Serialize concurrent bookings/blocks for this EquipmentId
        equipment = db.execute(
            text(
                """
                SELECT
                    EquipmentId,
                    OwnerId,
                    Status,
                    IsVerified,
                    RentalPricePerDay,
                    SecurityDeposit,
                    MinimumRentalDays,
                    MaximumRentalDays
                FROM market.Equipment WITH (UPDLOCK, HOLDLOCK)
                WHERE EquipmentId = :equipment_id;
                """
            ),
            {"equipment_id": equipment_id},
        ).mappings().one_or_none()

        if equipment is None:
            raise LookupError("EQUIPMENT_NOT_FOUND")
        if equipment["Status"] != "PUBLISHED" or not equipment["IsVerified"]:
            raise ValueError("EQUIPMENT_NOT_BOOKABLE")
        if equipment["OwnerId"] == renter_id:
            raise ValueError("CANNOT_BOOK_OWN_EQUIPMENT")
        if rental_days < equipment["MinimumRentalDays"] or (
            equipment["MaximumRentalDays"] is not None
            and rental_days > equipment["MaximumRentalDays"]
        ):
            raise ValueError("INVALID_RENTAL_DURATION")

        # 2. Check overlapping active bookings under UPDLOCK, HOLDLOCK
        overlapping_booking = db.execute(
            text(
                """
                SELECT TOP (1) BookingId
                FROM booking.Bookings WITH (UPDLOCK, HOLDLOCK)
                WHERE EquipmentId = :equipment_id
                  AND Status IN ('PENDING', 'CONFIRMED', 'ONGOING', 'DISPUTED')
                  AND StartAt < :end_at
                  AND EndAt > :start_at;
                """
            ),
            {"equipment_id": equipment_id, "start_at": start_at, "end_at": end_at},
        ).scalar_one_or_none()
        if overlapping_booking is not None:
            raise RuntimeError("EQUIPMENT_ALREADY_BOOKED")  # Map to HTTP 409

        # 3. Check overlapping availability blocks under UPDLOCK, HOLDLOCK
        overlapping_block = db.execute(
            text(
                """
                SELECT TOP (1) AvailabilityBlockId
                FROM market.EquipmentAvailabilityBlocks WITH (UPDLOCK, HOLDLOCK)
                WHERE EquipmentId = :equipment_id
                  AND StartAt < :end_at
                  AND EndAt > :start_at;
                """
            ),
            {"equipment_id": equipment_id, "start_at": start_at, "end_at": end_at},
        ).scalar_one_or_none()
        if overlapping_block is not None:
            raise RuntimeError("EQUIPMENT_UNAVAILABLE_IN_RANGE")  # Map to HTTP 409

        # 4. Deterministic Decimal pricing from authoritative DB rates
        price_per_day = Decimal(equipment["RentalPricePerDay"])
        security_deposit = Decimal(equipment["SecurityDeposit"])
        sub_total = (price_per_day * Decimal(rental_days)).quantize(Decimal("0.01"))
        total_amount = (sub_total + security_deposit).quantize(Decimal("0.01"))

        # 5. Insert booking, availability block, and initial status history atomically
        booking = Booking(
            booking_number=booking_number,
            equipment_id=equipment_id,
            renter_id=renter_id,
            pickup_address_id=pickup_address_id,
            delivery_address_id=delivery_address_id,
            start_at=start_at,
            end_at=end_at,
            rental_days=rental_days,
            rental_price_per_day=price_per_day,
            security_deposit=security_deposit,
            sub_total=sub_total,
            total_amount=total_amount,
            currency_code="INR",
            status="PENDING",
            renter_notes=renter_notes,
        )
        db.add(booking)
        db.flush()  # Populate booking.booking_id from IDENTITY(1,1)

        db.add(
            EquipmentAvailabilityBlock(
                equipment_id=equipment_id,
                start_at=start_at,
                end_at=end_at,
                block_type="BOOKING",
                reason=f"Booking {booking_number}",
                created_by=renter_id,
            )
        )
        db.add(
            BookingStatusHistory(
                booking_id=booking.booking_id,
                previous_status=None,
                new_status="PENDING",
                changed_by=renter_id,
                change_reason="Booking created",
            )
        )

    return booking
```

### Locking Rules & Deadlock Avoidance

- **Canonical Lock Order:** Always lock `market.Equipment` **first** before reading or writing `booking.Bookings` or `market.EquipmentAvailabilityBlocks`—including when owners add `OWNER_BLOCK` / `MAINTENANCE` blocks or when cancellations remove `BOOKING` blocks.
- **Parameterized Queries Only:** Always use SQLAlchemy `text(...)` with `:named` bind parameters (or Core/ORM expressions). Never interpolate user input into raw SQL strings.
- **Transient Deadlock & Lock-Timeout Handling:** Catch `sqlalchemy.exc.DBAPIError` / `OperationalError` carrying SQL Server error `1205` (deadlock victim) or `1222` (lock request timeout) and apply a short bounded retry or map to `409 Conflict`.

---

## 7. Filtered Indexes & SQL Server / pyodbc Operational Caveats

### Filtered Indexes in `AgriRentDB` (4 Total)

| Schema.Table | Index Name | Unique? | Key Columns | Filter Predicate |
|---|---|---:|---|---|
| `market.EquipmentImages` | `UX_EquipmentImages_Primary` | **Yes** | `EquipmentId` | `WHERE ([IsPrimary]=(1))` |
| `billing.PaymentTransactions` | `UX_PaymentTransactions_ProviderTransaction` | **Yes** | `ProviderTransactionId` | `WHERE ([ProviderTransactionId] IS NOT NULL)` |
| `billing.Refunds` | `UX_Refunds_ProviderRefundId` | **Yes** | `ProviderRefundId` | `WHERE ([ProviderRefundId] IS NOT NULL)` |
| `communication.Notifications` | `IX_Notifications_User_Unread` | No | `UserId, CreatedAt DESC` | `WHERE ([IsRead]=(0))` |

Required application handling:
1. **Primary Image Switching (`UX_EquipmentImages_Primary`):** Always unset the existing `IsPrimary = True` row for `EquipmentId` and call `db.flush()` **before** setting `IsPrimary = True` on the new image inside the same transaction.
2. **Payment & Refund Idempotency (`UX_PaymentTransactions_ProviderTransaction`, `UX_Refunds_ProviderRefundId`):** Multiple `INITIATED` rows may have `NULL` provider IDs, while non-null provider IDs are globally unique. Pre-check by `ProviderTransactionId` / `ProviderRefundId` and handle `sqlalchemy.exc.IntegrityError` (SQL Server `2601` / `2627`) idempotently.
3. **Unread Notification Index (`IX_Notifications_User_Unread`):** Always include `Notification.is_read.is_(False)` and `.order_by(Notification.created_at.desc())` so SQL Server uses the filtered covering index.

### Additional Operational Caveats

| Area | `AgriRentDB` Behavior | SQLAlchemy 2.x + pyodbc Handling |
|---|---|---|
| **`bigint` Keys** | All 30 PKs and 49 FKs are `bigint` | Python `int` handles 64-bit integers natively; validate positive bounds in Pydantic schemas and serialize carefully if large IDs ever reach JS clients beyond `2^53 - 1`. |
| **`decimal` Columns** | Money uses `decimal(18,2)`; coordinates use `decimal(9,6)`; quantity uses `decimal(10,2)` | Map with `Numeric(..., asdecimal=True)` and perform all math with `decimal.Decimal`—never Python `float`. |
| **JSON `CHECK` Constraints** | `core.AuditLogs.OldValues`, `core.AuditLogs.NewValues`, and `billing.PaymentWebhookEvents.Payload` enforce `isjson(...) = 1` | Serialize dicts with `json.dumps(payload, ensure_ascii=False)` (never pass `""`; use `None` for nullable JSON columns). |
| **UTC Timestamps** | 29 tables use `datetime2(0)`; `core.AuditLogs.CreatedAt` uses `datetime2(3)` | Store naive UTC `datetime` values (`datetime.now(timezone.utc).replace(tzinfo=None)`) matching SQL Server `sysutcdatetime()` defaults, and serialize responses with explicit `Z` UTC offset. |
| **`NO_ACTION` Foreign Keys** | All 49 FKs use `ON DELETE NO_ACTION` / `ON UPDATE NO_ACTION` | Never hard-delete referenced parent rows (`Users`, `Equipment`, `Bookings`); use soft status/flag transitions (`IsActive = False`, `DeletedAt`, `CancelledAt`). |
| **Normalized Columns** | `auth.Users.NormalizedEmail` and `auth.Roles.NormalizedRoleName` are regular columns guarded by `CHECK` constraints, **not** computed columns | Always write `.strip().upper()` explicitly into `NormalizedEmail` and `NormalizedRoleName` on insert and update. |
