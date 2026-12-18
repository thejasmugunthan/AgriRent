# AgriRentDB Database Integration Guide (SQL Server + Prisma ORM)

> **Scope:** Authoritative database connectivity, Prisma ORM introspection workflow, concurrency control, filtered-index handling, and double-booking prevention for `AgriRentDB` on `THEJAS\SQLEXPRESS`.
>
> **Companion Docs:** [database-schema-reference.md](./database-schema-reference.md) | [add-auth-token-tables.sql](./sql/add-auth-token-tables.sql)

---

## 1. Current SQL Server State & Enabling TCP/IP for Prisma

### Observed State on `THEJAS\SQLEXPRESS`

Live inspection of the local SQL Server instance confirmed the following configuration:

| Check | Observed Value | Impact |
|---|---|---|
| **Instance Name** | `THEJAS\SQLEXPRESS` (`MSSQL17.SQLEXPRESS`, SQL Server 2025 Express `17.0.1000.7`) | Active and hosting `AgriRentDB` |
| **Database Engine Service (`MSSQL$SQLEXPRESS`)** | `Running` | Accepts local Shared Memory connections |
| **SQL Server Browser (`SQLBrowser`)** | `Stopped` | Named-instance UDP 1434 discovery is inactive |
| **TCP/IP Protocol (`SuperSocketNetLib\Tcp\Enabled`)** | `0` (Disabled) | No TCP port listening on `1433` or dynamic ports |
| **IPAll Port Settings** | `TcpPort = ""`, `TcpDynamicPorts = "0"` | TCP endpoints are unconfigured |

`sqlcmd -S "THEJAS\SQLEXPRESS" -d AgriRentDB -E` currently succeeds over **Shared Memory / NTLM**, whereas Prisma's SQL Server connector (the Rust `tiberius` TDS driver) communicates **exclusively over TCP/IP**. Until TCP/IP is enabled, Prisma (`db pull` and runtime queries) cannot connect to `AgriRentDB`.

---

### Option A (Recommended): Enable TCP/IP on Static Port `1433`

Using a fixed TCP port (`1433`) avoids depending on `SQLBrowser` (UDP `1434`) and provides deterministic connection strings across local Node.js/Express and Prisma CLI commands.

#### Via SQL Server Configuration Manager (GUI)

1. Open **SQL Server Configuration Manager** (`SQLServerManager17.msc` or via Start Menu).
2. Expand **SQL Server Network Configuration** → **Protocols for SQLEXPRESS**.
3. Right-click **TCP/IP** → **Enable** (sets `Enabled = Yes`).
4. Right-click **TCP/IP** → **Properties** → **IP Addresses** tab.
5. Scroll to the bottom **IPAll** section:
   - Clear **TCP Dynamic Ports** (leave it completely blank, not `0`).
   - Set **TCP Port** to `1433`.
6. Click **OK**.
7. Go to **SQL Server Services**, right-click **SQL Server (SQLEXPRESS)** (`MSSQL$SQLEXPRESS`), and click **Restart**.

#### Via Elevated PowerShell (Administrator)

```powershell
# Run in an Administrator PowerShell terminal
$tcpBase = "HKLM:\SOFTWARE\Microsoft\Microsoft SQL Server\MSSQL17.SQLEXPRESS\MSSQLServer\SuperSocketNetLib\Tcp"
Set-ItemProperty -Path $tcpBase -Name "Enabled" -Value 1
Set-ItemProperty -Path "$tcpBase\IPAll" -Name "TcpDynamicPorts" -Value ""
Set-ItemProperty -Path "$tcpBase\IPAll" -Name "TcpPort" -Value "1433"

Restart-Service -Name "MSSQL`$SQLEXPRESS" -Force
```

#### Verification Commands

```powershell
# 1. Confirm port 1433 is listening
Get-NetTCPConnection -LocalPort 1433 -State Listen

# 2. Confirm sqlcmd connects explicitly over TCP (not Shared Memory)
sqlcmd -S "tcp:127.0.0.1,1433" -d AgriRentDB -E -Q "SELECT @@SERVERNAME AS ServerName, DB_NAME() AS DatabaseName;"
```

> [!NOTE]
> Localhost connections (`127.0.0.1` / `localhost:1433`) work without modifying Windows Defender Firewall. Only add an inbound TCP `1433` firewall rule if another machine on the LAN needs to connect.

---

### Option B (Alternative): Dynamic Port with `SQLBrowser`

If port `1433` is occupied by another SQL Server instance:

1. Enable **TCP/IP** (`Enabled = 1`) and keep `IPAll\TcpDynamicPorts = 0`, `IPAll\TcpPort = ""`.
2. Restart `MSSQL$SQLEXPRESS`.
3. Set **SQL Server Browser** (`SQLBrowser`) startup type to `Automatic` and start it so UDP `1434` resolves the dynamic port for `SQLEXPRESS`:
   ```powershell
   Set-Service -Name "SQLBrowser" -StartupType Automatic
   Start-Service -Name "SQLBrowser"
   ```
4. Use `;instanceName=SQLEXPRESS` in the Prisma connection string instead of `:1433`.

---

### Prisma `DATABASE_URL` Connection Strings

#### Local Windows Development (Windows Authentication / SSPI)

```env
# Static port 1433 (Option A - Recommended)
DATABASE_URL="sqlserver://localhost:1433;database=AgriRentDB;integratedSecurity=true;trustServerCertificate=true"

# Dynamic port via SQLBrowser (Option B)
# DATABASE_URL="sqlserver://localhost;instanceName=SQLEXPRESS;database=AgriRentDB;integratedSecurity=true;trustServerCertificate=true"
```

#### Container / Linux / Cloud SQL Server (SQL Authentication)

When deploying to Linux containers or managed SQL Server (e.g., AWS RDS for SQL Server) where Windows SSPI is unavailable:

```env
DATABASE_URL="sqlserver://<db-host>:1433;database=AgriRentDB;user=<db-user>;password=<url-encoded-password>;encrypt=true;trustServerCertificate=false"
```

> [!IMPORTANT]
> - `trustServerCertificate=true` is acceptable **only** for local development with SQL Server Express's self-signed certificate. Set `trustServerCertificate=false` and `encrypt=true` with a trusted CA certificate in staging/production.
> - Optional Prisma pool parameters can be appended if needed under load (e.g., `;connection_limit=20;pool_timeout=15`).

---

## 2. Prisma ORM Configuration & Read-Only `db pull` Workflow

### Approved Rules

1. **Database-First / Introspection-Only:** `AgriRentDB` is the source of truth.
2. **ONLY use `npx prisma db pull`** to synchronize `prisma/schema.prisma` with `AgriRentDB`, followed by `npx prisma generate`.
3. **NEVER run `prisma db push`, `prisma migrate dev`, `prisma migrate deploy`, or `prisma migrate reset`** against `AgriRentDB`.

### Why `db push` and `prisma migrate` Are Prohibited

Live `AgriRentDB` contains database features that Prisma's schema DSL does not fully model:
- **77 `CHECK` constraints** (`CK_*`) validating enums, JSON payloads (`isjson()`), phone/email/PIN patterns, and date ordering.
- **4 filtered indexes**, including 3 filtered unique indexes (`UX_EquipmentImages_Primary`, `UX_PaymentTransactions_ProviderTransaction`, `UX_Refunds_ProviderRefundId`) and 1 filtered non-unique index (`IX_Notifications_User_Unread`).
- **71 explicitly named `DEFAULT` constraints** (`DF_*`) and **12 `rowversion` columns**.
- **8 SQL Server schemas** with `NO_ACTION` on all 49 foreign keys.

Running `prisma db push` or `prisma migrate` would detect schema drift and attempt to drop filtered indexes, strip `CHECK` constraints, or recreate defaults/FKs.

### Recommended `prisma/schema.prisma` Header

```prisma
generator client {
  provider        = "prisma-client-js"
  previewFeatures = ["multiSchema"]
}

datasource db {
  provider = "sqlserver"
  url      = env("DATABASE_URL")
  schemas  = ["agri", "auth", "billing", "booking", "communication", "core", "engagement", "market"]
}
```

### Safe Schema Evolution Workflow

Whenever an approved schema change is needed (such as adding `auth.EmailVerificationTokens` and `auth.PasswordResetTokens`):

1. Author a reviewed, non-destructive T-SQL script in `docs/sql/` (e.g., [`docs/sql/add-auth-token-tables.sql`](./sql/add-auth-token-tables.sql)).
2. Syntax-check with `SET PARSEONLY ON` via `sqlcmd`.
3. Have an operator/DB owner execute the script manually against `AgriRentDB` using `sqlcmd` or SSMS.
4. Pull the updated schema into Prisma:
   ```bash
   npx prisma db pull
   git diff prisma/schema.prisma
   npx prisma generate
   ```
5. Verify TypeScript compilation (`npx tsc --noEmit`).

---

## 3. Optimistic Concurrency with `rowversion` (`timestamp`)

### Tables Protected by `RowVersion` (12 Tables)

| Schema | Tables with `RowVersion rowversion NOT NULL` |
|---|---|
| `auth` | `auth.Users`, `auth.Roles`, `auth.RefreshTokens` |
| `core` | `core.States`, `core.Districts`, `core.Addresses` |
| `market` | `market.EquipmentCategories`, `market.Equipment`, `market.OwnerDocuments` |
| `booking` | `booking.Bookings` |
| `billing` | `billing.PaymentOrders` |
| `engagement` | `engagement.Disputes` |

### How SQL Server `rowversion` Works with Prisma

- SQL Server's `timestamp` (synonym `rowversion`) is an auto-incrementing 8-byte binary value (`Bytes` / `Uint8Array` / `Buffer` in Prisma).
- SQL Server automatically assigns a new value on every `INSERT` and `UPDATE`. **Never** pass `RowVersion` in a Prisma `create` or `update` `data` payload.
- Prisma does not automatically enforce `rowversion` equality in `prisma.<model>.update({ where: { id } })`. Concurrency checks must explicitly include `RowVersion` in the `WHERE` predicate.

### Recommended Repository Pattern (Atomic `updateMany` Check)

Encode `RowVersion` as a base64 or hex string when exposing an ETag/concurrency token in API responses, then decode back to `Buffer` for the conditional update inside a transaction:

```ts
import { PrismaClient } from '@prisma/client';

export class OptimisticConcurrencyError extends Error {
  constructor(entity: string, id: bigint) {
    super(`Concurrent modification detected for ${entity} (${id.toString()})`);
    this.name = 'OptimisticConcurrencyError';
  }
}

export async function updateBookingWithVersion(
  prisma: PrismaClient,
  bookingId: bigint,
  expectedRowVersion: Buffer,
  newStatus: string,
  changedBy: bigint,
  reason?: string
) {
  return prisma.$transaction(async (tx) => {
    const result = await tx.bookings.updateMany({
      where: {
        BookingId: bookingId,
        RowVersion: expectedRowVersion,
      },
      data: {
        Status: newStatus,
        UpdatedAt: new Date(),
      },
    });

    if (result.count === 0) {
      const exists = await tx.bookings.findUnique({
        where: { BookingId: bookingId },
        select: { BookingId: true },
      });
      if (!exists) {
        throw new Error(`Booking ${bookingId.toString()} not found`);
      }
      throw new OptimisticConcurrencyError('Bookings', bookingId); // Map to HTTP 409 Conflict
    }

    const updated = await tx.bookings.findUniqueOrThrow({
      where: { BookingId: bookingId },
    });

    await tx.bookingStatusHistory.create({
      data: {
        BookingId: bookingId,
        PreviousStatus: null, // Populate from pre-read state in service layer
        NewStatus: newStatus,
        ChangedBy: changedBy,
        ChangeReason: reason ?? null,
      },
    });

    return updated;
  });
}
```

---

## 4. Filtered Index Caveats & Handling

`AgriRentDB` defines **4 filtered indexes** that require explicit application-layer awareness when using Prisma:

| Schema.Table | Index Name | Unique? | Key Columns | Filter Predicate |
|---|---|---:|---|---|
| `market.EquipmentImages` | `UX_EquipmentImages_Primary` | **Yes** | `EquipmentId` | `WHERE ([IsPrimary]=(1))` |
| `billing.PaymentTransactions` | `UX_PaymentTransactions_ProviderTransaction` | **Yes** | `ProviderTransactionId` | `WHERE ([ProviderTransactionId] IS NOT NULL)` |
| `billing.Refunds` | `UX_Refunds_ProviderRefundId` | **Yes** | `ProviderRefundId` | `WHERE ([ProviderRefundId] IS NOT NULL)` |
| `communication.Notifications` | `IX_Notifications_User_Unread` | No | `UserId, CreatedAt DESC` | `WHERE ([IsRead]=(0))` |

### Why Prisma Needs Special Care

1. **Omitted from `prisma/schema.prisma` Unique Selectors:** Prisma `db pull` ignores filtered unique indexes because Prisma `@@unique` cannot express a `WHERE` clause. Consequently:
   - You cannot use `findUnique({ where: { ProviderTransactionId } })` — use `findFirst({ where: { ProviderTransactionId } })` instead.
   - `prisma db push` would try to drop these indexes (another reason `db push` is forbidden).
2. **Enforced at Runtime by SQL Server:** Even though Prisma doesn't show `UX_*` in `.prisma`, SQL Server **still rejects** violating writes with error **2601** (Cannot insert duplicate key row in object with unique index) or **2627**.

### Required Patterns

#### A. Switching Primary Equipment Image (`UX_EquipmentImages_Primary`)

Only one row per `EquipmentId` may have `IsPrimary = 1`. Always unset the current primary image **before** setting the new primary image inside the same transaction:

```ts
await prisma.$transaction(async (tx) => {
  await tx.equipmentImages.updateMany({
    where: { EquipmentId: equipmentId, IsPrimary: true },
    data: { IsPrimary: false },
  });

  await tx.equipmentImages.update({
    where: { EquipmentImageId: targetImageId },
    data: { IsPrimary: true },
  });
});
```

> [!TIP]
> If setting a newly uploaded image as primary, insert it with `IsPrimary: false` or clear existing primary flags first in the transaction before inserting with `IsPrimary: true`.

#### B. Payment & Refund Idempotency (`UX_PaymentTransactions_ProviderTransaction` & `UX_Refunds_ProviderRefundId`)

Multiple `INITIATED` rows may have `ProviderTransactionId = NULL` / `ProviderRefundId = NULL`, while any non-null provider ID must be globally unique.
- Handle gateway callbacks/webhooks idempotently: query by `ProviderTransactionId` (`findFirst`) first, and catch unique-index violations (`P2002` or SQL error `2601`) to return the already-recorded transaction instead of failing the webhook.

#### C. Unread Notification Queries (`IX_Notifications_User_Unread`)

To take advantage of `IX_Notifications_User_Unread` (`WHERE IsRead = 0`), always include `IsRead: false` explicitly in unread notification queries and order by `CreatedAt: 'desc'`.

---

## 5. Double-Booking Prevention (`UPDLOCK, HOLDLOCK` via `$queryRaw`)

### Why Standard Prisma Queries Are Not Enough

`AgriRentDB` has `READ_COMMITTED_SNAPSHOT = OFF` and no SQL Server exclusion constraints on `[StartAt, EndAt)` in `booking.Bookings` or `market.EquipmentAvailabilityBlocks`. Under default `READ COMMITTED`, two concurrent requests checking availability for the same equipment and overlapping dates can both read zero conflicts and both insert overlapping bookings.

### Authoritative Locking Pattern

Serialize booking creation and owner availability-block creation **per equipment item** by acquiring an `UPDLOCK, HOLDLOCK` lock on the target `market.Equipment` row (and checking `booking.Bookings` + `market.EquipmentAvailabilityBlocks` with `UPDLOCK, HOLDLOCK`) inside `prisma.$transaction`:

```ts
import { Prisma, PrismaClient } from '@prisma/client';

interface LockedEquipmentRow {
  EquipmentId: bigint;
  OwnerId: bigint;
  Status: string;
  IsVerified: boolean;
  RentalPricePerDay: Prisma.Decimal;
  SecurityDeposit: Prisma.Decimal;
  MinimumRentalDays: number;
  MaximumRentalDays: number | null;
}

export async function createBookingSafely(
  prisma: PrismaClient,
  input: {
    equipmentId: bigint;
    renterId: bigint;
    pickupAddressId: bigint | null;
    deliveryAddressId: bigint | null;
    startAt: Date;
    endAt: Date;
    rentalDays: number;
    bookingNumber: string;
    renterNotes?: string;
  }
) {
  return prisma.$transaction(
    async (tx) => {
      // 1. Serialize all concurrent booking/block writes for this EquipmentId
      const [equipment] = await tx.$queryRaw<LockedEquipmentRow[]>`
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
        WHERE EquipmentId = ${input.equipmentId};
      `;

      if (!equipment) {
        throw new Error('EQUIPMENT_NOT_FOUND');
      }
      if (equipment.Status !== 'PUBLISHED' || !equipment.IsVerified) {
        throw new Error('EQUIPMENT_NOT_BOOKABLE');
      }
      if (equipment.OwnerId === input.renterId) {
        throw new Error('CANNOT_BOOK_OWN_EQUIPMENT');
      }
      if (
        input.rentalDays < equipment.MinimumRentalDays ||
        (equipment.MaximumRentalDays !== null && input.rentalDays > equipment.MaximumRentalDays)
      ) {
        throw new Error('INVALID_RENTAL_DURATION');
      }

      // 2. Check overlapping active bookings under UPDLOCK, HOLDLOCK
      const overlappingBookings = await tx.$queryRaw<{ BookingId: bigint }[]>`
        SELECT TOP (1) BookingId
        FROM booking.Bookings WITH (UPDLOCK, HOLDLOCK)
        WHERE EquipmentId = ${input.equipmentId}
          AND Status IN ('PENDING', 'CONFIRMED', 'ONGOING', 'DISPUTED')
          AND StartAt < ${input.endAt}
          AND EndAt > ${input.startAt};
      `;

      if (overlappingBookings.length > 0) {
        throw new Error('EQUIPMENT_ALREADY_BOOKED');
      }

      // 3. Check overlapping availability blocks (maintenance, owner blocks, or active booking blocks)
      const overlappingBlocks = await tx.$queryRaw<{ AvailabilityBlockId: bigint }[]>`
        SELECT TOP (1) AvailabilityBlockId
        FROM market.EquipmentAvailabilityBlocks WITH (UPDLOCK, HOLDLOCK)
        WHERE EquipmentId = ${input.equipmentId}
          AND StartAt < ${input.endAt}
          AND EndAt > ${input.startAt};
      `;

      if (overlappingBlocks.length > 0) {
        throw new Error('EQUIPMENT_UNAVAILABLE_IN_RANGE');
      }

      // 4. Deterministic price calculation from authoritative DB rates
      const subTotal = equipment.RentalPricePerDay.mul(input.rentalDays);
      const totalAmount = subTotal.add(equipment.SecurityDeposit);

      // 5. Insert booking, availability block, and initial status history atomically
      const booking = await tx.bookings.create({
        data: {
          BookingNumber: input.bookingNumber,
          EquipmentId: input.equipmentId,
          RenterId: input.renterId,
          PickupAddressId: input.pickupAddressId,
          DeliveryAddressId: input.deliveryAddressId,
          StartAt: input.startAt,
          EndAt: input.endAt,
          RentalDays: input.rentalDays,
          RentalPricePerDay: equipment.RentalPricePerDay,
          SecurityDeposit: equipment.SecurityDeposit,
          SubTotal: subTotal,
          TotalAmount: totalAmount,
          CurrencyCode: 'INR',
          Status: 'PENDING',
          RenterNotes: input.renterNotes ?? null,
        },
      });

      await tx.equipmentAvailabilityBlocks.create({
        data: {
          EquipmentId: input.equipmentId,
          StartAt: input.startAt,
          EndAt: input.endAt,
          BlockType: 'BOOKING',
          Reason: `Booking ${input.bookingNumber}`,
          CreatedBy: input.renterId,
        },
      });

      await tx.bookingStatusHistory.create({
        data: {
          BookingId: booking.BookingId,
          PreviousStatus: null,
          NewStatus: 'PENDING',
          ChangedBy: input.renterId,
          ChangeReason: 'Booking created',
        },
      });

      return booking;
    },
    {
      isolationLevel: Prisma.TransactionIsolationLevel.ReadCommitted,
      maxWait: 5000,
      timeout: 10000,
    }
  );
}
```

### Locking Rules & Deadlock Avoidance

- **Always lock `market.Equipment` first** before touching `booking.Bookings` or `market.EquipmentAvailabilityBlocks`, including when owners add `OWNER_BLOCK` / `MAINTENANCE` availability blocks or when a booking transitions to `CANCELLED` / `REJECTED` / `EXPIRED` (and removes/frees the corresponding `BOOKING` block).
- **Parameterized tagged templates only:** Never use `$queryRawUnsafe` or string interpolation. Prisma's tagged template ``tx.$queryRaw`...` `` binds parameters safely via TDS prepared statements.
- **Transient deadlock / lock timeout handling:** Catch SQL Server error `1205` (deadlock victim) and `1222` (lock request timeout) and map to bounded retry or `409 Conflict` so the user gets a clean message.

---

## 6. Additional SQL Server & Prisma Operational Caveats

| Area | `AgriRentDB` Behavior | Application Handling |
|---|---|---|
| **`bigint` Keys** | All 30 PKs and 49 FKs are `bigint` | Prisma returns JS `bigint`; serialize IDs as strings (or validated integers) in JSON API responses so `JSON.stringify` does not throw `TypeError`. |
| **`decimal` Columns** | Money uses `decimal(18,2)`; coordinates use `decimal(9,6)`; quantity uses `decimal(10,2)` | Prisma returns `Prisma.Decimal`; never use floating-point JS `number` math for currency totals. |
| **JSON `CHECK` Constraints** | `core.AuditLogs.OldValues`, `core.AuditLogs.NewValues`, and `billing.PaymentWebhookEvents.Payload` enforce `isjson(...) = 1` | Always serialize objects with `JSON.stringify(obj)` (never pass empty string `""`; use `null` for nullable JSON columns). |
| **UTC Timestamps** | 29 tables use `datetime2(0)` (`sysutcdatetime()`); `core.AuditLogs.CreatedAt` uses `datetime2(3)` | Pass JS `Date` objects (UTC) and expect 1-second resolution on `datetime2(0)` columns. |
| **`NO_ACTION` Foreign Keys** | All 49 FKs specify `ON DELETE NO_ACTION` / `ON UPDATE NO_ACTION` | Do not hard-delete referenced parent rows (`Users`, `Equipment`, `Bookings`); use status/flag transitions (`IsActive = 0`, `DeletedAt`, `CancelledAt`). |
| **Computed/Normalized Columns** | `auth.Users.NormalizedEmail` (`CK_Users_NormalizedEmail`) and `auth.Roles.NormalizedRoleName` (`CK_Roles_RoleName`) are regular columns enforced by `CHECK` constraints, **not** computed columns | Always write `email.trim().toUpperCase()` to `NormalizedEmail` and `roleName.trim().toUpperCase()` to `NormalizedRoleName` on insert/update. |
