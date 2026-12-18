# AgriRentDB Database Schema Reference

> **Verification Source:** Live introspection of `AgriRentDB` on `THEJAS\SQLEXPRESS` via `sqlcmd -S "THEJAS\SQLEXPRESS" -d AgriRentDB -E` against `INFORMATION_SCHEMA.COLUMNS`, `sys.tables`, `sys.columns`, `sys.types`, `sys.identity_columns`, `sys.default_constraints`, `sys.indexes`, `sys.index_columns`, `sys.foreign_keys`, `sys.foreign_key_columns`, `sys.check_constraints`, `sys.partitions`, and `sys.objects`.

---

## 1. Instance & Database Overview

| Property | Verified Value |
|---|---|
| **SQL Server Instance** | `THEJAS\SQLEXPRESS` |
| **Engine Version** | Microsoft SQL Server 2025 (RTM) - `17.0.1000.7` (X64), Express Edition |
| **Database Name** | `AgriRentDB` |
| **Collation** | `SQL_Latin1_General_CP1_CI_AS` |
| **Compatibility Level** | `170` |
| **Recovery Model** | `SIMPLE` |
| **Read Committed Snapshot (RCSI)** | `OFF` (`is_read_committed_snapshot_on = 0`) |
| **Snapshot Isolation** | `OFF` (`snapshot_isolation_state_desc = OFF`) |
| **Authentication (Current)** | Windows Authentication (`-E` via Shared Memory / NTLM; TCP/IP currently disabled — see [database-integration.md](./database-integration.md)) |

### Database Object Summary

| Object Category | Verified Count | Notes |
|---|---:|---|
| **Schemas** | 8 | `agri`, `auth`, `billing`, `booking`, `communication`, `core`, `engagement`, `market` |
| **Tables (`USER_TABLE`)** | 30 | All tables use `bigint IDENTITY(1,1)` surrogate PKs |
| **Columns** | 317 | `datetime2(0)` used across 29 tables; `core.AuditLogs.CreatedAt` uses `datetime2(3)` |
| **Primary Keys (`PK_*`)** | 30 | All clustered single-column surrogate keys |
| **Unique Constraints (`UQ_*`)** | 23 | Nonclustered unique constraints |
| **Filtered Indexes** | 4 | 3 filtered unique indexes (`UX_*`) + 1 filtered non-unique index (`IX_Notifications_User_Unread`) |
| **Standard Non-Unique Indexes** | 26 | Supporting FK lookups, date ranges, and status queries (83 total indexes across all tables) |
| **Foreign Keys (`FK_*`)** | 49 | All 49 FKs use `ON DELETE NO_ACTION` / `ON UPDATE NO_ACTION` |
| **Check Constraints (`CK_*`)** | 77 | Enumerated status/type guards, JSON checks, date ordering, and format validation |
| **Default Constraints (`DF_*`)** | 71 | Explicitly named defaults (`sysutcdatetime()`, flags, statuses, `'INR'`) |
| **`rowversion` (`timestamp`) Columns** | 12 | Optimistic concurrency tokens on key mutable/reference tables |
| **Views / Stored Procs / Functions / Triggers** | 0 | Zero programmable database objects |

### Confirmed Missing Tables (Pending Additive DDL)

The following two authentication tables **do not exist** in the live `AgriRentDB` instance and are planned via additive, non-destructive DDL in [`docs/sql/add-auth-token-tables.sql`](./sql/add-auth-token-tables.sql):

- `auth.EmailVerificationTokens`
- `auth.PasswordResetTokens`

---

## 2. Schema Inventory & Cross-Schema Relationships

| Schema | Tables | Columns | Purpose |
|---|---:|---:|---|
| `agri` | 3 | 22 | Crops, crop lifecycle operations, and operation-to-equipment-category recommendations |
| `auth` | 4 | 44 | Users, roles, user-role assignments, and refresh token rotation families |
| `billing` | 4 | 47 | Payment orders, provider transactions, gateway webhook inbox, and refunds |
| `booking` | 3 | 38 | Equipment bookings, itemized booking charges, and immutable status transition history |
| `communication` | 4 | 33 | Conversations, participants, chat messages, and user notifications |
| `core` | 4 | 44 | Indian states/UTs, districts, user/equipment addresses, and JSON audit logs |
| `engagement` | 3 | 31 | Post-booking disputes, verified ratings/reviews, and saved equipment bookmarks |
| `market` | 5 | 58 | Equipment listings, hierarchical categories, images, availability blocks, and owner KYC documents |
| **Total** | **30** | **317** | |

```mermaid
flowchart LR
    auth["auth (Users, Roles, UserRoles, RefreshTokens)"]
    core["core (States, Districts, Addresses, AuditLogs)"]
    market["market (EquipmentCategories, Equipment, Images, AvailabilityBlocks, OwnerDocuments)"]
    agri["agri (Crops, CropOperations, OperationEquipmentCategories)"]
    booking["booking (Bookings, BookingCharges, BookingStatusHistory)"]
    billing["billing (PaymentOrders, PaymentTransactions, PaymentWebhookEvents, Refunds)"]
    communication["communication (Conversations, Participants, Messages, Notifications)"]
    engagement["engagement (Disputes, Reviews, SavedEquipment)"]

    core --> auth
    market --> auth
    market --> core
    agri --> market
    booking --> auth
    booking --> core
    booking --> market
    billing --> auth
    billing --> booking
    communication --> auth
    communication --> booking
    engagement --> auth
    engagement --> booking
    engagement --> market
```

### Design Conventions Observed Across `AgriRentDB`

1. **Keys & Identities:** Every table has a single-column `bigint IDENTITY(1,1)` clustered primary key named `<SingularEntity>Id` (with `PK_<TableName>`).
2. **UTC Timestamps:** All timestamps use `datetime2(0)` with `sysutcdatetime()` defaults, except `core.AuditLogs.CreatedAt` which uses `datetime2(3)` for sub-second event ordering.
3. **Referential Actions:** Every one of the 49 foreign keys specifies `NO_ACTION` for both `ON DELETE` and `ON UPDATE`. Soft state transitions (`IsActive`, `Status`, `DeletedAt`, `LeftAt`, `RevokedAt`) are used instead of cascading deletes.
4. **Optimistic Concurrency (`rowversion`):** 12 tables include a non-nullable `RowVersion` (`timestamp`/`rowversion`, 8 bytes) column:
   - `auth.Users`, `auth.Roles`, `auth.RefreshTokens`
   - `core.States`, `core.Districts`, `core.Addresses`
   - `market.EquipmentCategories`, `market.Equipment`, `market.OwnerDocuments`
   - `booking.Bookings`
   - `billing.PaymentOrders`
   - `engagement.Disputes`
5. **String Enumerations via `CHECK` Constraints:** Rather than lookup tables for statuses/types, the schema enforces uppercase string constants via `CK_*` constraints (e.g., `Bookings.Status`, `Equipment.Status`, `PaymentOrders.Provider`).

---

## 3. Pre-Seeded Reference Data

Only 7 reference tables contain pre-seeded rows; all 23 transactional, user, and operational tables currently have `0` rows.

| Table | Row Count | Seed Summary |
|---|---:|---|
| `auth.Roles` | 4 | `Farmer`, `EquipmentOwner`, `Admin`, `Support` |
| `core.States` | 36 | 28 Indian States + 8 Union Territories |
| `core.Districts` | 233 | Districts mapped across all 36 States/UTs (e.g., `KA`: 13, `TN`: 10, `KL`: 9) |
| `market.EquipmentCategories` | 17 | 13 parent categories + 4 child subcategories |
| `agri.Crops` | 17 | 5 Cereals, 2 Pulses, 3 Oilseeds, 2 Cash Crops, 3 Vegetables, 2 Fruits |
| `agri.CropOperations` | 138 | 6 to 9 sequential field operations per crop |
| `agri.OperationEquipmentCategories` | 341 | Prioritized operation-to-equipment-category recommendations |
| *Remaining 23 tables* | 0 | Empty; awaiting application runtime data |

<details>
<summary><strong>Seeded auth.Roles (4 rows)</strong></summary>

| `RoleId` | `RoleName` | `NormalizedRoleName` | `IsSystemRole` | `IsActive` | `Description` |
|---:|---|---|---:|---:|---|
| 1 | `Farmer` | `FARMER` | 1 | 1 | Can browse, search, book, and rent agricultural equipment |
| 2 | `EquipmentOwner` | `EQUIPMENTOWNER` | 1 | 1 | Can list agricultural machinery, manage availability, and fulfill rentals |
| 3 | `Admin` | `ADMIN` | 1 | 1 | Platform administrator with verification, dispute, and governance access |
| 4 | `Support` | `SUPPORT` | 1 | 1 | Customer support representative for booking assistance and dispute triage |

</details>

<details>
<summary><strong>Seeded market.EquipmentCategories (17 rows)</strong></summary>

| `CategoryId` | `ParentCategoryId` | `CategoryName` | `CategorySlug` | `IsActive` |
|---:|---:|---|---|---:|
| 1 | `NULL` | Tractors | `tractors` | 1 |
| 2 | `NULL` | Harvesters | `harvesters` | 1 |
| 3 | `NULL` | Rotavators | `rotavators` | 1 |
| 4 | `NULL` | Cultivators | `cultivators` | 1 |
| 5 | `NULL` | Ploughs | `ploughs` | 1 |
| 6 | `NULL` | Seed Drills & Planters | `seed-drills-planters` | 1 |
| 7 | `NULL` | Sprayers | `sprayers` | 1 |
| 8 | `NULL` | Threshers | `threshers` | 1 |
| 9 | `NULL` | Paddy Transplanters | `paddy-transplanters` | 1 |
| 10 | `NULL` | Laser Land Levelers | `laser-land-levelers` | 1 |
| 11 | `NULL` | Balers & Residue Managers | `balers-residue-managers` | 1 |
| 12 | `NULL` | Irrigation Pumps | `irrigation-pumps` | 1 |
| 13 | `NULL` | Trailers & Loaders | `trailers-loaders` | 1 |
| 14 | 1 | Mini & Orchard Tractors | `mini-orchard-tractors` | 1 |
| 15 | 1 | Heavy Duty 4WD Tractors | `heavy-duty-4wd-tractors` | 1 |
| 16 | 2 | Combine Harvesters | `combine-harvesters` | 1 |
| 17 | 2 | Sugarcane Harvesters | `sugarcane-harvesters` | 1 |

</details>

<details>
<summary><strong>Seeded agri.Crops & agri.CropOperations Counts (17 crops, 138 operations)</strong></summary>

| `CropId` | `CropName` | `ScientificName` | `CropType` | `IsActive` | `CropOperations` Count |
|---:|---|---|---|---:|---:|
| 1 | Paddy (Rice) | *Oryza sativa* | `CEREAL` | 1 | 8 |
| 2 | Wheat | *Triticum aestivum* | `CEREAL` | 1 | 9 |
| 3 | Maize | *Zea mays* | `CEREAL` | 1 | 9 |
| 4 | Sorghum (Jowar) | *Sorghum bicolor* | `CEREAL` | 1 | 9 |
| 5 | Pearl Millet (Bajra) | *Pennisetum glaucum* | `CEREAL` | 1 | 9 |
| 6 | Chickpea (Chana) | *Cicer arietinum* | `PULSE` | 1 | 9 |
| 7 | Pigeon Pea (Tur) | *Cajanus cajan* | `PULSE` | 1 | 9 |
| 8 | Soybean | *Glycine max* | `OILSEED` | 1 | 9 |
| 9 | Groundnut | *Arachis hypogaea* | `OILSEED` | 1 | 9 |
| 10 | Mustard | *Brassica juncea* | `OILSEED` | 1 | 9 |
| 11 | Sugarcane | *Saccharum officinarum* | `CASH_CROP` | 1 | 8 |
| 12 | Cotton | *Gossypium hirsutum* | `CASH_CROP` | 1 | 8 |
| 13 | Potato | *Solanum tuberosum* | `VEGETABLE` | 1 | 7 |
| 14 | Onion | *Allium cepa* | `VEGETABLE` | 1 | 7 |
| 15 | Tomato | *Solanum lycopersicum* | `VEGETABLE` | 1 | 7 |
| 16 | Mango | *Mangifera indica* | `FRUIT` | 1 | 6 |
| 17 | Grapes | *Vitis vinifera* | `FRUIT` | 1 | 6 |

</details>

<details>
<summary><strong>Seeded core.States & core.Districts Counts (36 states/UTs, 233 districts)</strong></summary>

| `StateId` | `StateCode` | `StateName` | `StateType` | `IsActive` | `Districts` Count |
|---:|---|---|---|---:|---:|
| 1 | `KA` | Karnataka | `STATE` | 1 | 13 |
| 2 | `TN` | Tamil Nadu | `STATE` | 1 | 10 |
| 3 | `KL` | Kerala | `STATE` | 1 | 9 |
| 4 | `AP` | Andhra Pradesh | `STATE` | 1 | 11 |
| 5 | `AR` | Arunachal Pradesh | `STATE` | 1 | 4 |
| 6 | `AS` | Assam | `STATE` | 1 | 6 |
| 7 | `BR` | Bihar | `STATE` | 1 | 8 |
| 8 | `CG` | Chhattisgarh | `STATE` | 1 | 6 |
| 9 | `GA` | Goa | `STATE` | 1 | 2 |
| 10 | `GJ` | Gujarat | `STATE` | 1 | 10 |
| 11 | `HR` | Haryana | `STATE` | 1 | 10 |
| 12 | `HP` | Himachal Pradesh | `STATE` | 1 | 5 |
| 13 | `JH` | Jharkhand | `STATE` | 1 | 5 |
| 14 | `MP` | Madhya Pradesh | `STATE` | 1 | 12 |
| 15 | `MH` | Maharashtra | `STATE` | 1 | 12 |
| 16 | `MN` | Manipur | `STATE` | 1 | 4 |
| 17 | `ML` | Meghalaya | `STATE` | 1 | 3 |
| 18 | `MZ` | Mizoram | `STATE` | 1 | 4 |
| 19 | `NL` | Nagaland | `STATE` | 1 | 4 |
| 20 | `OD` | Odisha | `STATE` | 1 | 8 |
| 21 | `PB` | Punjab | `STATE` | 1 | 10 |
| 22 | `RJ` | Rajasthan | `STATE` | 1 | 11 |
| 23 | `SK` | Sikkim | `STATE` | 1 | 4 |
| 24 | `TS` | Telangana | `STATE` | 1 | 10 |
| 25 | `TR` | Tripura | `STATE` | 1 | 4 |
| 26 | `UP` | Uttar Pradesh | `STATE` | 1 | 12 |
| 27 | `UK` | Uttarakhand | `STATE` | 1 | 5 |
| 28 | `WB` | West Bengal | `STATE` | 1 | 8 |
| 29 | `AN` | Andaman and Nicobar Islands | `UNION_TERRITORY` | 1 | 3 |
| 30 | `CH` | Chandigarh | `UNION_TERRITORY` | 1 | 1 |
| 31 | `DN` | Dadra and Nagar Haveli and Daman and Diu | `UNION_TERRITORY` | 1 | 3 |
| 32 | `DL` | Delhi | `UNION_TERRITORY` | 1 | 4 |
| 33 | `JK` | Jammu and Kashmir | `UNION_TERRITORY` | 1 | 5 |
| 34 | `LA` | Ladakh | `UNION_TERRITORY` | 1 | 2 |
| 35 | `LD` | Lakshadweep | `UNION_TERRITORY` | 1 | 1 |
| 36 | `PY` | Puducherry | `UNION_TERRITORY` | 1 | 4 |

</details>

---

## 4. Complete Table-by-Table Schema Reference

### Schema: `agri`

#### `agri.CropOperations`

- **Live Row Count:** 138 | **Columns:** 8 | **Foreign Keys:** 1 | **Check Constraints:** 2

| # | Column | SQL Type | Nullability | Identity / Key | Default | Notes |
|---|--------|----------|-------------|----------------|---------|-------|
| 1 | `CropOperationId` | `bigint` | NOT NULL | PK, IDENTITY(1,1) | — | — |
| 2 | `CropId` | `bigint` | NOT NULL | FK -> `agri.Crops(CropId)` | — | — |
| 3 | `OperationName` | `nvarchar(120)` | NOT NULL | — | — | — |
| 4 | `OperationCode` | `varchar(50)` | NOT NULL | — | — | — |
| 5 | `Description` | `nvarchar(1000)` | NULL | — | — | — |
| 6 | `SequenceOrder` | `smallint` | NOT NULL | — | — | — |
| 7 | `IsActive` | `bit` | NOT NULL | — | `DF_CropOperations_IsActive`: `((1))` | — |
| 8 | `CreatedAt` | `datetime2(0)` | NOT NULL | — | `DF_CropOperations_CreatedAt`: `(sysutcdatetime())` | — |

**Indexes & Keys:**

| Name | Kind | Key Columns | Included Columns | Filter |
|------|------|-------------|------------------|--------|
| `PK_CropOperations` | PRIMARY KEY (CLUSTERED) | `CropOperationId` | — | — |
| `UQ_CropOperations_Code` | UNIQUE CONSTRAINT (NONCLUSTERED) | `CropId`, `OperationCode` | — | — |
| `IX_CropOperations_Crop` | INDEX (NONCLUSTERED) | `CropId` | — | — |

**Foreign Keys:**

| Constraint | Column | References | On Delete / On Update |
|------------|--------|------------|-----------------------|
| `FK_CropOperations_Crop` | `CropId` | `agri.Crops(CropId)` | `NO_ACTION` / `NO_ACTION` |

**Check Constraints:**

| Constraint | Column | Definition |
|------------|--------|------------|
| `CK_CropOperations_Name` | `OperationName` | `(len(Trim([OperationName]))>(0))` |
| `CK_CropOperations_Sequence` | `SequenceOrder` | `([SequenceOrder]>=(1))` |

#### `agri.Crops`

- **Live Row Count:** 17 | **Columns:** 8 | **Foreign Keys:** 0 | **Check Constraints:** 2

| # | Column | SQL Type | Nullability | Identity / Key | Default | Notes |
|---|--------|----------|-------------|----------------|---------|-------|
| 1 | `CropId` | `bigint` | NOT NULL | PK, IDENTITY(1,1) | — | — |
| 2 | `CropName` | `nvarchar(120)` | NOT NULL | — | — | — |
| 3 | `ScientificName` | `nvarchar(150)` | NULL | — | — | — |
| 4 | `CropType` | `varchar(40)` | NOT NULL | — | — | — |
| 5 | `Description` | `nvarchar(1000)` | NULL | — | — | — |
| 6 | `IsActive` | `bit` | NOT NULL | — | `DF_Crops_IsActive`: `((1))` | — |
| 7 | `CreatedAt` | `datetime2(0)` | NOT NULL | — | `DF_Crops_CreatedAt`: `(sysutcdatetime())` | — |
| 8 | `UpdatedAt` | `datetime2(0)` | NULL | — | — | — |

**Indexes & Keys:**

| Name | Kind | Key Columns | Included Columns | Filter |
|------|------|-------------|------------------|--------|
| `PK_Crops` | PRIMARY KEY (CLUSTERED) | `CropId` | — | — |
| `UQ_Crops_CropName` | UNIQUE CONSTRAINT (NONCLUSTERED) | `CropName` | — | — |

**Check Constraints:**

| Constraint | Column | Definition |
|------------|--------|------------|
| `CK_Crops_CropName` | `CropName` | `(len(Trim([CropName]))>(0))` |
| `CK_Crops_CropType` | `CropType` | `([CropType]='OTHER' OR [CropType]='CASH_CROP' OR [CropType]='FRUIT' OR [CropType]='VEGETABLE' OR [CropType]='OILSEED' OR [CropType]='PULSE' OR [CropType]='CEREAL')` |

#### `agri.OperationEquipmentCategories`

- **Live Row Count:** 341 | **Columns:** 6 | **Foreign Keys:** 2 | **Check Constraints:** 1

| # | Column | SQL Type | Nullability | Identity / Key | Default | Notes |
|---|--------|----------|-------------|----------------|---------|-------|
| 1 | `OperationEquipmentCategoryId` | `bigint` | NOT NULL | PK, IDENTITY(1,1) | — | — |
| 2 | `CropOperationId` | `bigint` | NOT NULL | FK -> `agri.CropOperations(CropOperationId)` | — | — |
| 3 | `CategoryId` | `bigint` | NOT NULL | FK -> `market.EquipmentCategories(CategoryId)` | — | — |
| 4 | `IsRecommended` | `bit` | NOT NULL | — | `DF_OperationEquipment_IsRecommended`: `((1))` | — |
| 5 | `Priority` | `smallint` | NOT NULL | — | `DF_OperationEquipment_Priority`: `((1))` | — |
| 6 | `CreatedAt` | `datetime2(0)` | NOT NULL | — | `DF_OperationEquipment_CreatedAt`: `(sysutcdatetime())` | — |

**Indexes & Keys:**

| Name | Kind | Key Columns | Included Columns | Filter |
|------|------|-------------|------------------|--------|
| `PK_OperationEquipmentCategories` | PRIMARY KEY (CLUSTERED) | `OperationEquipmentCategoryId` | — | — |
| `UQ_OperationEquipment` | UNIQUE CONSTRAINT (NONCLUSTERED) | `CropOperationId`, `CategoryId` | — | — |
| `IX_OperationEquipment_Category` | INDEX (NONCLUSTERED) | `CategoryId` | — | — |

**Foreign Keys:**

| Constraint | Column | References | On Delete / On Update |
|------------|--------|------------|-----------------------|
| `FK_OperationEquipment_Category` | `CategoryId` | `market.EquipmentCategories(CategoryId)` | `NO_ACTION` / `NO_ACTION` |
| `FK_OperationEquipment_Operation` | `CropOperationId` | `agri.CropOperations(CropOperationId)` | `NO_ACTION` / `NO_ACTION` |

**Check Constraints:**

| Constraint | Column | Definition |
|------------|--------|------------|
| `CK_OperationEquipment_Priority` | `Priority` | `([Priority]>=(1))` |

### Schema: `auth`

#### `auth.RefreshTokens`

- **Live Row Count:** 0 | **Columns:** 12 | **Foreign Keys:** 2 | **Check Constraints:** 3

| # | Column | SQL Type | Nullability | Identity / Key | Default | Notes |
|---|--------|----------|-------------|----------------|---------|-------|
| 1 | `RefreshTokenId` | `bigint` | NOT NULL | PK, IDENTITY(1,1) | — | — |
| 2 | `UserId` | `bigint` | NOT NULL | FK -> `auth.Users(UserId)` | — | — |
| 3 | `TokenHash` | `binary(32)` | NOT NULL | — | — | — |
| 4 | `TokenFamilyId` | `uniqueidentifier` | NOT NULL | — | — | — |
| 5 | `CreatedAt` | `datetime2(0)` | NOT NULL | — | `DF_RefreshTokens_CreatedAt`: `(sysutcdatetime())` | — |
| 6 | `ExpiresAt` | `datetime2(0)` | NOT NULL | — | — | — |
| 7 | `RevokedAt` | `datetime2(0)` | NULL | — | — | — |
| 8 | `ReplacedByTokenId` | `bigint` | NULL | FK -> `auth.RefreshTokens(RefreshTokenId)` | — | — |
| 9 | `RevocationReason` | `nvarchar(250)` | NULL | — | — | — |
| 10 | `CreatedByIp` | `varchar(45)` | NULL | — | — | — |
| 11 | `UserAgent` | `nvarchar(500)` | NULL | — | — | — |
| 12 | `RowVersion` | `rowversion (timestamp)` | NOT NULL | — | — | Auto-incrementing optimistic concurrency token |

**Indexes & Keys:**

| Name | Kind | Key Columns | Included Columns | Filter |
|------|------|-------------|------------------|--------|
| `PK_RefreshTokens` | PRIMARY KEY (CLUSTERED) | `RefreshTokenId` | — | — |
| `UQ_RefreshTokens_TokenHash` | UNIQUE CONSTRAINT (NONCLUSTERED) | `TokenHash` | — | — |

**Foreign Keys:**

| Constraint | Column | References | On Delete / On Update |
|------------|--------|------------|-----------------------|
| `FK_RefreshTokens_ReplacedBy` | `ReplacedByTokenId` | `auth.RefreshTokens(RefreshTokenId)` | `NO_ACTION` / `NO_ACTION` |
| `FK_RefreshTokens_Users` | `UserId` | `auth.Users(UserId)` | `NO_ACTION` / `NO_ACTION` |

**Check Constraints:**

| Constraint | Column | Definition |
|------------|--------|------------|
| `CK_RefreshTokens_Expiry` | *(table-level)* | `([ExpiresAt]>[CreatedAt])` |
| `CK_RefreshTokens_ReplacedBy` | *(table-level)* | `([ReplacedByTokenId] IS NULL OR [ReplacedByTokenId]<>[RefreshTokenId])` |
| `CK_RefreshTokens_Revocation` | *(table-level)* | `([RevokedAt] IS NULL AND [ReplacedByTokenId] IS NULL OR [RevokedAt] IS NOT NULL)` |

#### `auth.Roles`

- **Live Row Count:** 4 | **Columns:** 9 | **Foreign Keys:** 0 | **Check Constraints:** 1

| # | Column | SQL Type | Nullability | Identity / Key | Default | Notes |
|---|--------|----------|-------------|----------------|---------|-------|
| 1 | `RoleId` | `bigint` | NOT NULL | PK, IDENTITY(1,1) | — | — |
| 2 | `RoleName` | `nvarchar(50)` | NOT NULL | — | — | — |
| 3 | `NormalizedRoleName` | `nvarchar(50)` | NOT NULL | — | — | — |
| 4 | `Description` | `nvarchar(250)` | NULL | — | — | — |
| 5 | `IsSystemRole` | `bit` | NOT NULL | — | `DF_Roles_IsSystemRole`: `((0))` | — |
| 6 | `IsActive` | `bit` | NOT NULL | — | `DF_Roles_IsActive`: `((1))` | — |
| 7 | `CreatedAt` | `datetime2(0)` | NOT NULL | — | `DF_Roles_CreatedAt`: `(sysutcdatetime())` | — |
| 8 | `UpdatedAt` | `datetime2(0)` | NULL | — | — | — |
| 9 | `RowVersion` | `rowversion (timestamp)` | NOT NULL | — | — | Auto-incrementing optimistic concurrency token |

**Indexes & Keys:**

| Name | Kind | Key Columns | Included Columns | Filter |
|------|------|-------------|------------------|--------|
| `PK_Roles` | PRIMARY KEY (CLUSTERED) | `RoleId` | — | — |
| `UQ_Roles_NormalizedRoleName` | UNIQUE CONSTRAINT (NONCLUSTERED) | `NormalizedRoleName` | — | — |

**Check Constraints:**

| Constraint | Column | Definition |
|------------|--------|------------|
| `CK_Roles_RoleName` | *(table-level)* | `(len(Trim([RoleName]))>(0) AND [NormalizedRoleName]=upper(Trim([RoleName])))` |

#### `auth.UserRoles`

- **Live Row Count:** 0 | **Columns:** 5 | **Foreign Keys:** 3 | **Check Constraints:** 0

| # | Column | SQL Type | Nullability | Identity / Key | Default | Notes |
|---|--------|----------|-------------|----------------|---------|-------|
| 1 | `UserRoleId` | `bigint` | NOT NULL | PK, IDENTITY(1,1) | — | — |
| 2 | `UserId` | `bigint` | NOT NULL | FK -> `auth.Users(UserId)` | — | — |
| 3 | `RoleId` | `bigint` | NOT NULL | FK -> `auth.Roles(RoleId)` | — | — |
| 4 | `AssignedAt` | `datetime2(0)` | NOT NULL | — | `DF_UserRoles_AssignedAt`: `(sysutcdatetime())` | — |
| 5 | `AssignedBy` | `bigint` | NULL | FK -> `auth.Users(UserId)` | — | — |

**Indexes & Keys:**

| Name | Kind | Key Columns | Included Columns | Filter |
|------|------|-------------|------------------|--------|
| `PK_UserRoles` | PRIMARY KEY (CLUSTERED) | `UserRoleId` | — | — |
| `UQ_UserRoles_UserId_RoleId` | UNIQUE CONSTRAINT (NONCLUSTERED) | `UserId`, `RoleId` | — | — |

**Foreign Keys:**

| Constraint | Column | References | On Delete / On Update |
|------------|--------|------------|-----------------------|
| `FK_UserRoles_AssignedBy` | `AssignedBy` | `auth.Users(UserId)` | `NO_ACTION` / `NO_ACTION` |
| `FK_UserRoles_Roles` | `RoleId` | `auth.Roles(RoleId)` | `NO_ACTION` / `NO_ACTION` |
| `FK_UserRoles_Users` | `UserId` | `auth.Users(UserId)` | `NO_ACTION` / `NO_ACTION` |

#### `auth.Users`

- **Live Row Count:** 0 | **Columns:** 18 | **Foreign Keys:** 0 | **Check Constraints:** 8

| # | Column | SQL Type | Nullability | Identity / Key | Default | Notes |
|---|--------|----------|-------------|----------------|---------|-------|
| 1 | `UserId` | `bigint` | NOT NULL | PK, IDENTITY(1,1) | — | — |
| 2 | `FirstName` | `nvarchar(100)` | NOT NULL | — | — | — |
| 3 | `LastName` | `nvarchar(100)` | NOT NULL | — | — | — |
| 4 | `Email` | `nvarchar(320)` | NOT NULL | — | — | — |
| 5 | `NormalizedEmail` | `nvarchar(320)` | NOT NULL | — | — | — |
| 6 | `PhoneNumber` | `nvarchar(16)` | NULL | — | — | — |
| 7 | `PasswordHash` | `nvarchar(512)` | NOT NULL | — | — | — |
| 8 | `IsEmailVerified` | `bit` | NOT NULL | — | `DF_Users_IsEmailVerified`: `((0))` | — |
| 9 | `IsActive` | `bit` | NOT NULL | — | `DF_Users_IsActive`: `((1))` | — |
| 10 | `IsLocked` | `bit` | NOT NULL | — | `DF_Users_IsLocked`: `((0))` | — |
| 11 | `FailedLoginAttempts` | `int` | NOT NULL | — | `DF_Users_FailedLoginAttempts`: `((0))` | — |
| 12 | `LockoutEnd` | `datetime2(0)` | NULL | — | — | — |
| 13 | `PasswordChangedAt` | `datetime2(0)` | NULL | — | — | — |
| 14 | `LastLoginAt` | `datetime2(0)` | NULL | — | — | — |
| 15 | `EmailVerifiedAt` | `datetime2(0)` | NULL | — | — | — |
| 16 | `CreatedAt` | `datetime2(0)` | NOT NULL | — | `DF_Users_CreatedAt`: `(sysutcdatetime())` | — |
| 17 | `UpdatedAt` | `datetime2(0)` | NULL | — | — | — |
| 18 | `RowVersion` | `rowversion (timestamp)` | NOT NULL | — | — | Auto-incrementing optimistic concurrency token |

**Indexes & Keys:**

| Name | Kind | Key Columns | Included Columns | Filter |
|------|------|-------------|------------------|--------|
| `PK_Users` | PRIMARY KEY (CLUSTERED) | `UserId` | — | — |
| `UQ_Users_NormalizedEmail` | UNIQUE CONSTRAINT (NONCLUSTERED) | `NormalizedEmail` | — | — |

**Check Constraints:**

| Constraint | Column | Definition |
|------------|--------|------------|
| `CK_Users_Email` | `Email` | `([Email]=Trim([Email]) AND [Email] like '%_@_%._%')` |
| `CK_Users_EmailVerification` | *(table-level)* | `([IsEmailVerified]=(0) AND [EmailVerifiedAt] IS NULL OR [IsEmailVerified]=(1) AND [EmailVerifiedAt] IS NOT NULL)` |
| `CK_Users_FailedLoginAttempts` | `FailedLoginAttempts` | `([FailedLoginAttempts]>=(0))` |
| `CK_Users_FirstName` | `FirstName` | `(len(Trim([FirstName]))>(0))` |
| `CK_Users_LastName` | `LastName` | `(len(Trim([LastName]))>(0))` |
| `CK_Users_Lockout` | *(table-level)* | `([IsLocked]=(1) OR [LockoutEnd] IS NULL)` |
| `CK_Users_NormalizedEmail` | *(table-level)* | `([NormalizedEmail]=upper(Trim([Email])))` |
| `CK_Users_PhoneNumber` | `PhoneNumber` | `([PhoneNumber] IS NULL OR [PhoneNumber] like '+[1-9][0-9]%' AND (len([PhoneNumber])>=(8) AND len([PhoneNumber])<=(16)))` |

### Schema: `billing`

#### `billing.PaymentOrders`

- **Live Row Count:** 0 | **Columns:** 14 | **Foreign Keys:** 2 | **Check Constraints:** 3

| # | Column | SQL Type | Nullability | Identity / Key | Default | Notes |
|---|--------|----------|-------------|----------------|---------|-------|
| 1 | `PaymentOrderId` | `bigint` | NOT NULL | PK, IDENTITY(1,1) | — | — |
| 2 | `BookingId` | `bigint` | NOT NULL | FK -> `booking.Bookings(BookingId)` | — | — |
| 3 | `UserId` | `bigint` | NOT NULL | FK -> `auth.Users(UserId)` | — | — |
| 4 | `OrderNumber` | `varchar(60)` | NOT NULL | — | — | — |
| 5 | `Provider` | `varchar(40)` | NOT NULL | — | — | — |
| 6 | `ProviderOrderId` | `nvarchar(150)` | NULL | — | — | — |
| 7 | `Amount` | `decimal(18,2)` | NOT NULL | — | — | — |
| 8 | `CurrencyCode` | `char(3)` | NOT NULL | — | `DF_PaymentOrders_Currency`: `('INR')` | — |
| 9 | `Status` | `varchar(30)` | NOT NULL | — | `DF_PaymentOrders_Status`: `('CREATED')` | — |
| 10 | `IdempotencyKey` | `varchar(100)` | NOT NULL | — | — | — |
| 11 | `ExpiresAt` | `datetime2(0)` | NULL | — | — | — |
| 12 | `CreatedAt` | `datetime2(0)` | NOT NULL | — | `DF_PaymentOrders_CreatedAt`: `(sysutcdatetime())` | — |
| 13 | `UpdatedAt` | `datetime2(0)` | NULL | — | — | — |
| 14 | `RowVersion` | `rowversion (timestamp)` | NOT NULL | — | — | Auto-incrementing optimistic concurrency token |

**Indexes & Keys:**

| Name | Kind | Key Columns | Included Columns | Filter |
|------|------|-------------|------------------|--------|
| `PK_PaymentOrders` | PRIMARY KEY (CLUSTERED) | `PaymentOrderId` | — | — |
| `UQ_PaymentOrders_IdempotencyKey` | UNIQUE CONSTRAINT (NONCLUSTERED) | `IdempotencyKey` | — | — |
| `UQ_PaymentOrders_OrderNumber` | UNIQUE CONSTRAINT (NONCLUSTERED) | `OrderNumber` | — | — |
| `IX_PaymentOrders_Booking` | INDEX (NONCLUSTERED) | `BookingId` | — | — |

**Foreign Keys:**

| Constraint | Column | References | On Delete / On Update |
|------------|--------|------------|-----------------------|
| `FK_PaymentOrders_Booking` | `BookingId` | `booking.Bookings(BookingId)` | `NO_ACTION` / `NO_ACTION` |
| `FK_PaymentOrders_User` | `UserId` | `auth.Users(UserId)` | `NO_ACTION` / `NO_ACTION` |

**Check Constraints:**

| Constraint | Column | Definition |
|------------|--------|------------|
| `CK_PaymentOrders_Amount` | `Amount` | `([Amount]>(0))` |
| `CK_PaymentOrders_Provider` | `Provider` | `([Provider]='OTHER' OR [Provider]='PAYU' OR [Provider]='STRIPE' OR [Provider]='RAZORPAY')` |
| `CK_PaymentOrders_Status` | `Status` | `([Status]='EXPIRED' OR [Status]='CANCELLED' OR [Status]='FAILED' OR [Status]='PAID' OR [Status]='AUTHORIZED' OR [Status]='PENDING' OR [Status]='CREATED')` |

#### `billing.PaymentTransactions`

- **Live Row Count:** 0 | **Columns:** 12 | **Foreign Keys:** 1 | **Check Constraints:** 3

| # | Column | SQL Type | Nullability | Identity / Key | Default | Notes |
|---|--------|----------|-------------|----------------|---------|-------|
| 1 | `PaymentTransactionId` | `bigint` | NOT NULL | PK, IDENTITY(1,1) | — | — |
| 2 | `PaymentOrderId` | `bigint` | NOT NULL | FK -> `billing.PaymentOrders(PaymentOrderId)` | — | — |
| 3 | `ProviderTransactionId` | `nvarchar(150)` | NULL | — | — | — |
| 4 | `TransactionType` | `varchar(30)` | NOT NULL | — | — | — |
| 5 | `Amount` | `decimal(18,2)` | NOT NULL | — | — | — |
| 6 | `CurrencyCode` | `char(3)` | NOT NULL | — | `DF_PaymentTransactions_Currency`: `('INR')` | — |
| 7 | `Status` | `varchar(30)` | NOT NULL | — | — | — |
| 8 | `PaymentMethod` | `varchar(30)` | NULL | — | — | — |
| 9 | `FailureCode` | `varchar(100)` | NULL | — | — | — |
| 10 | `FailureMessage` | `nvarchar(500)` | NULL | — | — | — |
| 11 | `ProcessedAt` | `datetime2(0)` | NULL | — | — | — |
| 12 | `CreatedAt` | `datetime2(0)` | NOT NULL | — | `DF_PaymentTransactions_CreatedAt`: `(sysutcdatetime())` | — |

**Indexes & Keys:**

| Name | Kind | Key Columns | Included Columns | Filter |
|------|------|-------------|------------------|--------|
| `PK_PaymentTransactions` | PRIMARY KEY (CLUSTERED) | `PaymentTransactionId` | — | — |
| `UX_PaymentTransactions_ProviderTransaction` | UNIQUE INDEX (NONCLUSTERED) | `ProviderTransactionId` | — | `([ProviderTransactionId] IS NOT NULL)` |
| `IX_PaymentTransactions_Order` | INDEX (NONCLUSTERED) | `PaymentOrderId` | — | — |

**Foreign Keys:**

| Constraint | Column | References | On Delete / On Update |
|------------|--------|------------|-----------------------|
| `FK_PaymentTransactions_Order` | `PaymentOrderId` | `billing.PaymentOrders(PaymentOrderId)` | `NO_ACTION` / `NO_ACTION` |

**Check Constraints:**

| Constraint | Column | Definition |
|------------|--------|------------|
| `CK_PaymentTransactions_Amount` | `Amount` | `([Amount]>(0))` |
| `CK_PaymentTransactions_Status` | `Status` | `([Status]='FAILED' OR [Status]='SUCCESS' OR [Status]='PENDING' OR [Status]='INITIATED')` |
| `CK_PaymentTransactions_Type` | `TransactionType` | `([TransactionType]='VOID' OR [TransactionType]='CAPTURE' OR [TransactionType]='PAYMENT')` |

#### `billing.PaymentWebhookEvents`

- **Live Row Count:** 0 | **Columns:** 11 | **Foreign Keys:** 0 | **Check Constraints:** 3

| # | Column | SQL Type | Nullability | Identity / Key | Default | Notes |
|---|--------|----------|-------------|----------------|---------|-------|
| 1 | `PaymentWebhookEventId` | `bigint` | NOT NULL | PK, IDENTITY(1,1) | — | — |
| 2 | `Provider` | `varchar(40)` | NOT NULL | — | — | — |
| 3 | `ProviderEventId` | `nvarchar(200)` | NOT NULL | — | — | — |
| 4 | `EventType` | `nvarchar(100)` | NOT NULL | — | — | — |
| 5 | `Payload` | `nvarchar(max)` | NOT NULL | — | — | — |
| 6 | `SignatureVerified` | `bit` | NOT NULL | — | `DF_Webhook_SignatureVerified`: `((0))` | — |
| 7 | `ProcessingStatus` | `varchar(30)` | NOT NULL | — | `DF_Webhook_ProcessingStatus`: `('RECEIVED')` | — |
| 8 | `ProcessingAttempts` | `int` | NOT NULL | — | `DF_Webhook_Attempts`: `((0))` | — |
| 9 | `ReceivedAt` | `datetime2(0)` | NOT NULL | — | `DF_Webhook_ReceivedAt`: `(sysutcdatetime())` | — |
| 10 | `ProcessedAt` | `datetime2(0)` | NULL | — | — | — |
| 11 | `ErrorMessage` | `nvarchar(1000)` | NULL | — | — | — |

**Indexes & Keys:**

| Name | Kind | Key Columns | Included Columns | Filter |
|------|------|-------------|------------------|--------|
| `PK_PaymentWebhookEvents` | PRIMARY KEY (CLUSTERED) | `PaymentWebhookEventId` | — | — |
| `UQ_PaymentWebhookEvents_ProviderEvent` | UNIQUE CONSTRAINT (NONCLUSTERED) | `Provider`, `ProviderEventId` | — | — |
| `IX_WebhookEvents_Status` | INDEX (NONCLUSTERED) | `ProcessingStatus`, `ReceivedAt` | — | — |

**Check Constraints:**

| Constraint | Column | Definition |
|------------|--------|------------|
| `CK_Webhook_Attempts` | `ProcessingAttempts` | `([ProcessingAttempts]>=(0))` |
| `CK_Webhook_Payload` | `Payload` | `(isjson([Payload])=(1))` |
| `CK_Webhook_ProcessingStatus` | `ProcessingStatus` | `([ProcessingStatus]='FAILED' OR [ProcessingStatus]='PROCESSED' OR [ProcessingStatus]='PROCESSING' OR [ProcessingStatus]='RECEIVED')` |

#### `billing.Refunds`

- **Live Row Count:** 0 | **Columns:** 10 | **Foreign Keys:** 2 | **Check Constraints:** 2

| # | Column | SQL Type | Nullability | Identity / Key | Default | Notes |
|---|--------|----------|-------------|----------------|---------|-------|
| 1 | `RefundId` | `bigint` | NOT NULL | PK, IDENTITY(1,1) | — | — |
| 2 | `PaymentTransactionId` | `bigint` | NOT NULL | FK -> `billing.PaymentTransactions(PaymentTransactionId)` | — | — |
| 3 | `RefundNumber` | `varchar(60)` | NOT NULL | — | — | — |
| 4 | `ProviderRefundId` | `nvarchar(150)` | NULL | — | — | — |
| 5 | `Amount` | `decimal(18,2)` | NOT NULL | — | — | — |
| 6 | `Reason` | `nvarchar(500)` | NULL | — | — | — |
| 7 | `Status` | `varchar(30)` | NOT NULL | — | `DF_Refunds_Status`: `('REQUESTED')` | — |
| 8 | `RequestedAt` | `datetime2(0)` | NOT NULL | — | `DF_Refunds_RequestedAt`: `(sysutcdatetime())` | — |
| 9 | `ProcessedAt` | `datetime2(0)` | NULL | — | — | — |
| 10 | `CreatedBy` | `bigint` | NULL | FK -> `auth.Users(UserId)` | — | — |

**Indexes & Keys:**

| Name | Kind | Key Columns | Included Columns | Filter |
|------|------|-------------|------------------|--------|
| `PK_Refunds` | PRIMARY KEY (CLUSTERED) | `RefundId` | — | — |
| `UQ_Refunds_RefundNumber` | UNIQUE CONSTRAINT (NONCLUSTERED) | `RefundNumber` | — | — |
| `UX_Refunds_ProviderRefundId` | UNIQUE INDEX (NONCLUSTERED) | `ProviderRefundId` | — | `([ProviderRefundId] IS NOT NULL)` |
| `IX_Refunds_Transaction` | INDEX (NONCLUSTERED) | `PaymentTransactionId` | — | — |

**Foreign Keys:**

| Constraint | Column | References | On Delete / On Update |
|------------|--------|------------|-----------------------|
| `FK_Refunds_CreatedBy` | `CreatedBy` | `auth.Users(UserId)` | `NO_ACTION` / `NO_ACTION` |
| `FK_Refunds_PaymentTransaction` | `PaymentTransactionId` | `billing.PaymentTransactions(PaymentTransactionId)` | `NO_ACTION` / `NO_ACTION` |

**Check Constraints:**

| Constraint | Column | Definition |
|------------|--------|------------|
| `CK_Refunds_Amount` | `Amount` | `([Amount]>(0))` |
| `CK_Refunds_Status` | `Status` | `([Status]='CANCELLED' OR [Status]='FAILED' OR [Status]='COMPLETED' OR [Status]='PROCESSING' OR [Status]='REQUESTED')` |

### Schema: `booking`

#### `booking.BookingCharges`

- **Live Row Count:** 0 | **Columns:** 9 | **Foreign Keys:** 1 | **Check Constraints:** 2

| # | Column | SQL Type | Nullability | Identity / Key | Default | Notes |
|---|--------|----------|-------------|----------------|---------|-------|
| 1 | `BookingChargeId` | `bigint` | NOT NULL | PK, IDENTITY(1,1) | — | — |
| 2 | `BookingId` | `bigint` | NOT NULL | FK -> `booking.Bookings(BookingId)` | — | — |
| 3 | `ChargeType` | `varchar(40)` | NOT NULL | — | — | — |
| 4 | `Description` | `nvarchar(250)` | NULL | — | — | — |
| 5 | `Quantity` | `decimal(10,2)` | NOT NULL | — | `DF_BookingCharges_Quantity`: `((1))` | — |
| 6 | `UnitPrice` | `decimal(18,2)` | NOT NULL | — | — | — |
| 7 | `Amount` | `decimal(18,2)` | NOT NULL | — | — | — |
| 8 | `IsRefundable` | `bit` | NOT NULL | — | `DF_BookingCharges_Refundable`: `((0))` | — |
| 9 | `CreatedAt` | `datetime2(0)` | NOT NULL | — | `DF_BookingCharges_CreatedAt`: `(sysutcdatetime())` | — |

**Indexes & Keys:**

| Name | Kind | Key Columns | Included Columns | Filter |
|------|------|-------------|------------------|--------|
| `PK_BookingCharges` | PRIMARY KEY (CLUSTERED) | `BookingChargeId` | — | — |
| `IX_BookingCharges_Booking` | INDEX (NONCLUSTERED) | `BookingId` | — | — |

**Foreign Keys:**

| Constraint | Column | References | On Delete / On Update |
|------------|--------|------------|-----------------------|
| `FK_BookingCharges_Booking` | `BookingId` | `booking.Bookings(BookingId)` | `NO_ACTION` / `NO_ACTION` |

**Check Constraints:**

| Constraint | Column | Definition |
|------------|--------|------------|
| `CK_BookingCharges_Amount` | *(table-level)* | `([Quantity]>(0) AND [UnitPrice]>=(0) AND [Amount]>=(0))` |
| `CK_BookingCharges_Type` | `ChargeType` | `([ChargeType]='OTHER' OR [ChargeType]='TAX' OR [ChargeType]='DISCOUNT' OR [ChargeType]='DAMAGE_FEE' OR [ChargeType]='LATE_FEE' OR [ChargeType]='SERVICE_FEE' OR [ChargeType]='PICKUP' OR [ChargeType]='DELIVERY' OR [ChargeType]='SECURITY_DEPOSIT' OR [ChargeType]='RENTAL')` |

#### `booking.Bookings`

- **Live Row Count:** 0 | **Columns:** 22 | **Foreign Keys:** 4 | **Check Constraints:** 5

| # | Column | SQL Type | Nullability | Identity / Key | Default | Notes |
|---|--------|----------|-------------|----------------|---------|-------|
| 1 | `BookingId` | `bigint` | NOT NULL | PK, IDENTITY(1,1) | — | — |
| 2 | `BookingNumber` | `varchar(40)` | NOT NULL | — | — | — |
| 3 | `EquipmentId` | `bigint` | NOT NULL | FK -> `market.Equipment(EquipmentId)` | — | — |
| 4 | `RenterId` | `bigint` | NOT NULL | FK -> `auth.Users(UserId)` | — | — |
| 5 | `PickupAddressId` | `bigint` | NULL | FK -> `core.Addresses(AddressId)` | — | — |
| 6 | `DeliveryAddressId` | `bigint` | NULL | FK -> `core.Addresses(AddressId)` | — | — |
| 7 | `StartAt` | `datetime2(0)` | NOT NULL | — | — | — |
| 8 | `EndAt` | `datetime2(0)` | NOT NULL | — | — | — |
| 9 | `ActualReturnAt` | `datetime2(0)` | NULL | — | — | — |
| 10 | `RentalDays` | `int` | NOT NULL | — | — | — |
| 11 | `RentalPricePerDay` | `decimal(18,2)` | NOT NULL | — | — | — |
| 12 | `SecurityDeposit` | `decimal(18,2)` | NOT NULL | — | — | — |
| 13 | `SubTotal` | `decimal(18,2)` | NOT NULL | — | — | — |
| 14 | `TotalAmount` | `decimal(18,2)` | NOT NULL | — | — | — |
| 15 | `CurrencyCode` | `char(3)` | NOT NULL | — | `DF_Bookings_Currency`: `('INR')` | — |
| 16 | `Status` | `varchar(30)` | NOT NULL | — | `DF_Bookings_Status`: `('PENDING')` | — |
| 17 | `RenterNotes` | `nvarchar(1000)` | NULL | — | — | — |
| 18 | `CancellationReason` | `nvarchar(500)` | NULL | — | — | — |
| 19 | `CancelledAt` | `datetime2(0)` | NULL | — | — | — |
| 20 | `CreatedAt` | `datetime2(0)` | NOT NULL | — | `DF_Bookings_CreatedAt`: `(sysutcdatetime())` | — |
| 21 | `UpdatedAt` | `datetime2(0)` | NULL | — | — | — |
| 22 | `RowVersion` | `rowversion (timestamp)` | NOT NULL | — | — | Auto-incrementing optimistic concurrency token |

**Indexes & Keys:**

| Name | Kind | Key Columns | Included Columns | Filter |
|------|------|-------------|------------------|--------|
| `PK_Bookings` | PRIMARY KEY (CLUSTERED) | `BookingId` | — | — |
| `UQ_Bookings_BookingNumber` | UNIQUE CONSTRAINT (NONCLUSTERED) | `BookingNumber` | — | — |
| `IX_Bookings_Equipment_Dates` | INDEX (NONCLUSTERED) | `EquipmentId`, `StartAt`, `EndAt` | — | — |
| `IX_Bookings_Renter_Status` | INDEX (NONCLUSTERED) | `RenterId`, `Status` | — | — |

**Foreign Keys:**

| Constraint | Column | References | On Delete / On Update |
|------------|--------|------------|-----------------------|
| `FK_Bookings_DeliveryAddress` | `DeliveryAddressId` | `core.Addresses(AddressId)` | `NO_ACTION` / `NO_ACTION` |
| `FK_Bookings_Equipment` | `EquipmentId` | `market.Equipment(EquipmentId)` | `NO_ACTION` / `NO_ACTION` |
| `FK_Bookings_PickupAddress` | `PickupAddressId` | `core.Addresses(AddressId)` | `NO_ACTION` / `NO_ACTION` |
| `FK_Bookings_Renter` | `RenterId` | `auth.Users(UserId)` | `NO_ACTION` / `NO_ACTION` |

**Check Constraints:**

| Constraint | Column | Definition |
|------------|--------|------------|
| `CK_Bookings_ActualReturn` | *(table-level)* | `([ActualReturnAt] IS NULL OR [ActualReturnAt]>=[StartAt])` |
| `CK_Bookings_Amounts` | *(table-level)* | `([RentalPricePerDay]>(0) AND [SecurityDeposit]>=(0) AND [SubTotal]>=(0) AND [TotalAmount]>=(0))` |
| `CK_Bookings_Dates` | *(table-level)* | `([EndAt]>[StartAt])` |
| `CK_Bookings_RentalDays` | `RentalDays` | `([RentalDays]>(0))` |
| `CK_Bookings_Status` | `Status` | `([Status]='EXPIRED' OR [Status]='DISPUTED' OR [Status]='COMPLETED' OR [Status]='ONGOING' OR [Status]='CANCELLED' OR [Status]='REJECTED' OR [Status]='CONFIRMED' OR [Status]='PENDING')` |

#### `booking.BookingStatusHistory`

- **Live Row Count:** 0 | **Columns:** 7 | **Foreign Keys:** 2 | **Check Constraints:** 1

| # | Column | SQL Type | Nullability | Identity / Key | Default | Notes |
|---|--------|----------|-------------|----------------|---------|-------|
| 1 | `BookingStatusHistoryId` | `bigint` | NOT NULL | PK, IDENTITY(1,1) | — | — |
| 2 | `BookingId` | `bigint` | NOT NULL | FK -> `booking.Bookings(BookingId)` | — | — |
| 3 | `PreviousStatus` | `varchar(30)` | NULL | — | — | — |
| 4 | `NewStatus` | `varchar(30)` | NOT NULL | — | — | — |
| 5 | `ChangedBy` | `bigint` | NULL | FK -> `auth.Users(UserId)` | — | — |
| 6 | `ChangeReason` | `nvarchar(500)` | NULL | — | — | — |
| 7 | `ChangedAt` | `datetime2(0)` | NOT NULL | — | `DF_BookingStatusHistory_ChangedAt`: `(sysutcdatetime())` | — |

**Indexes & Keys:**

| Name | Kind | Key Columns | Included Columns | Filter |
|------|------|-------------|------------------|--------|
| `PK_BookingStatusHistory` | PRIMARY KEY (CLUSTERED) | `BookingStatusHistoryId` | — | — |
| `IX_BookingStatusHistory_Booking` | INDEX (NONCLUSTERED) | `BookingId`, `ChangedAt` DESC | — | — |

**Foreign Keys:**

| Constraint | Column | References | On Delete / On Update |
|------------|--------|------------|-----------------------|
| `FK_BookingStatusHistory_Booking` | `BookingId` | `booking.Bookings(BookingId)` | `NO_ACTION` / `NO_ACTION` |
| `FK_BookingStatusHistory_User` | `ChangedBy` | `auth.Users(UserId)` | `NO_ACTION` / `NO_ACTION` |

**Check Constraints:**

| Constraint | Column | Definition |
|------------|--------|------------|
| `CK_BookingStatusHistory_NewStatus` | `NewStatus` | `([NewStatus]='EXPIRED' OR [NewStatus]='DISPUTED' OR [NewStatus]='COMPLETED' OR [NewStatus]='ONGOING' OR [NewStatus]='CANCELLED' OR [NewStatus]='REJECTED' OR [NewStatus]='CONFIRMED' OR [NewStatus]='PENDING')` |

### Schema: `communication`

#### `communication.ConversationParticipants`

- **Live Row Count:** 0 | **Columns:** 7 | **Foreign Keys:** 2 | **Check Constraints:** 1

| # | Column | SQL Type | Nullability | Identity / Key | Default | Notes |
|---|--------|----------|-------------|----------------|---------|-------|
| 1 | `ConversationParticipantId` | `bigint` | NOT NULL | PK, IDENTITY(1,1) | — | — |
| 2 | `ConversationId` | `bigint` | NOT NULL | FK -> `communication.Conversations(ConversationId)` | — | — |
| 3 | `UserId` | `bigint` | NOT NULL | FK -> `auth.Users(UserId)` | — | — |
| 4 | `JoinedAt` | `datetime2(0)` | NOT NULL | — | `DF_ConversationParticipants_JoinedAt`: `(sysutcdatetime())` | — |
| 5 | `LeftAt` | `datetime2(0)` | NULL | — | — | — |
| 6 | `LastReadAt` | `datetime2(0)` | NULL | — | — | — |
| 7 | `IsActive` | `bit` | NOT NULL | — | `DF_ConversationParticipants_IsActive`: `((1))` | — |

**Indexes & Keys:**

| Name | Kind | Key Columns | Included Columns | Filter |
|------|------|-------------|------------------|--------|
| `PK_ConversationParticipants` | PRIMARY KEY (CLUSTERED) | `ConversationParticipantId` | — | — |
| `UQ_ConversationParticipants` | UNIQUE CONSTRAINT (NONCLUSTERED) | `ConversationId`, `UserId` | — | — |
| `IX_ConversationParticipants_User` | INDEX (NONCLUSTERED) | `UserId` | — | — |

**Foreign Keys:**

| Constraint | Column | References | On Delete / On Update |
|------------|--------|------------|-----------------------|
| `FK_ConversationParticipants_Conversation` | `ConversationId` | `communication.Conversations(ConversationId)` | `NO_ACTION` / `NO_ACTION` |
| `FK_ConversationParticipants_User` | `UserId` | `auth.Users(UserId)` | `NO_ACTION` / `NO_ACTION` |

**Check Constraints:**

| Constraint | Column | Definition |
|------------|--------|------------|
| `CK_ConversationParticipants_LeftAt` | *(table-level)* | `([LeftAt] IS NULL OR [LeftAt]>=[JoinedAt])` |

#### `communication.Conversations`

- **Live Row Count:** 0 | **Columns:** 7 | **Foreign Keys:** 1 | **Check Constraints:** 1

| # | Column | SQL Type | Nullability | Identity / Key | Default | Notes |
|---|--------|----------|-------------|----------------|---------|-------|
| 1 | `ConversationId` | `bigint` | NOT NULL | PK, IDENTITY(1,1) | — | — |
| 2 | `ConversationType` | `varchar(30)` | NOT NULL | — | — | — |
| 3 | `BookingId` | `bigint` | NULL | FK -> `booking.Bookings(BookingId)` | — | — |
| 4 | `Subject` | `nvarchar(200)` | NULL | — | — | — |
| 5 | `CreatedAt` | `datetime2(0)` | NOT NULL | — | `DF_Conversations_CreatedAt`: `(sysutcdatetime())` | — |
| 6 | `UpdatedAt` | `datetime2(0)` | NULL | — | — | — |
| 7 | `IsActive` | `bit` | NOT NULL | — | `DF_Conversations_IsActive`: `((1))` | — |

**Indexes & Keys:**

| Name | Kind | Key Columns | Included Columns | Filter |
|------|------|-------------|------------------|--------|
| `PK_Conversations` | PRIMARY KEY (CLUSTERED) | `ConversationId` | — | — |

**Foreign Keys:**

| Constraint | Column | References | On Delete / On Update |
|------------|--------|------------|-----------------------|
| `FK_Conversations_Booking` | `BookingId` | `booking.Bookings(BookingId)` | `NO_ACTION` / `NO_ACTION` |

**Check Constraints:**

| Constraint | Column | Definition |
|------------|--------|------------|
| `CK_Conversations_Type` | `ConversationType` | `([ConversationType]='GROUP' OR [ConversationType]='SUPPORT' OR [ConversationType]='BOOKING' OR [ConversationType]='DIRECT')` |

#### `communication.Messages`

- **Live Row Count:** 0 | **Columns:** 9 | **Foreign Keys:** 2 | **Check Constraints:** 2

| # | Column | SQL Type | Nullability | Identity / Key | Default | Notes |
|---|--------|----------|-------------|----------------|---------|-------|
| 1 | `MessageId` | `bigint` | NOT NULL | PK, IDENTITY(1,1) | — | — |
| 2 | `ConversationId` | `bigint` | NOT NULL | FK -> `communication.Conversations(ConversationId)` | — | — |
| 3 | `SenderId` | `bigint` | NOT NULL | FK -> `auth.Users(UserId)` | — | — |
| 4 | `MessageType` | `varchar(30)` | NOT NULL | — | `DF_Messages_Type`: `('TEXT')` | — |
| 5 | `MessageContent` | `nvarchar(max)` | NULL | — | — | — |
| 6 | `AttachmentUrl` | `nvarchar(1000)` | NULL | — | — | — |
| 7 | `SentAt` | `datetime2(0)` | NOT NULL | — | `DF_Messages_SentAt`: `(sysutcdatetime())` | — |
| 8 | `EditedAt` | `datetime2(0)` | NULL | — | — | — |
| 9 | `DeletedAt` | `datetime2(0)` | NULL | — | — | — |

**Indexes & Keys:**

| Name | Kind | Key Columns | Included Columns | Filter |
|------|------|-------------|------------------|--------|
| `PK_Messages` | PRIMARY KEY (CLUSTERED) | `MessageId` | — | — |
| `IX_Messages_Conversation_Date` | INDEX (NONCLUSTERED) | `ConversationId`, `SentAt` DESC | — | — |

**Foreign Keys:**

| Constraint | Column | References | On Delete / On Update |
|------------|--------|------------|-----------------------|
| `FK_Messages_Conversation` | `ConversationId` | `communication.Conversations(ConversationId)` | `NO_ACTION` / `NO_ACTION` |
| `FK_Messages_Sender` | `SenderId` | `auth.Users(UserId)` | `NO_ACTION` / `NO_ACTION` |

**Check Constraints:**

| Constraint | Column | Definition |
|------------|--------|------------|
| `CK_Messages_Content` | *(table-level)* | `([MessageType]<>'TEXT' OR [MessageContent] IS NOT NULL)` |
| `CK_Messages_Type` | `MessageType` | `([MessageType]='SYSTEM' OR [MessageType]='DOCUMENT' OR [MessageType]='IMAGE' OR [MessageType]='TEXT')` |

#### `communication.Notifications`

- **Live Row Count:** 0 | **Columns:** 10 | **Foreign Keys:** 1 | **Check Constraints:** 1

| # | Column | SQL Type | Nullability | Identity / Key | Default | Notes |
|---|--------|----------|-------------|----------------|---------|-------|
| 1 | `NotificationId` | `bigint` | NOT NULL | PK, IDENTITY(1,1) | — | — |
| 2 | `UserId` | `bigint` | NOT NULL | FK -> `auth.Users(UserId)` | — | — |
| 3 | `NotificationType` | `varchar(50)` | NOT NULL | — | — | — |
| 4 | `Title` | `nvarchar(200)` | NOT NULL | — | — | — |
| 5 | `Message` | `nvarchar(1000)` | NOT NULL | — | — | — |
| 6 | `ReferenceType` | `varchar(50)` | NULL | — | — | — |
| 7 | `ReferenceId` | `bigint` | NULL | — | — | — |
| 8 | `IsRead` | `bit` | NOT NULL | — | `DF_Notifications_IsRead`: `((0))` | — |
| 9 | `ReadAt` | `datetime2(0)` | NULL | — | — | — |
| 10 | `CreatedAt` | `datetime2(0)` | NOT NULL | — | `DF_Notifications_CreatedAt`: `(sysutcdatetime())` | — |

**Indexes & Keys:**

| Name | Kind | Key Columns | Included Columns | Filter |
|------|------|-------------|------------------|--------|
| `PK_Notifications` | PRIMARY KEY (CLUSTERED) | `NotificationId` | — | — |
| `IX_Notifications_User_Unread` | INDEX (NONCLUSTERED) | `UserId`, `CreatedAt` DESC | — | `([IsRead]=(0))` |

**Foreign Keys:**

| Constraint | Column | References | On Delete / On Update |
|------------|--------|------------|-----------------------|
| `FK_Notifications_User` | `UserId` | `auth.Users(UserId)` | `NO_ACTION` / `NO_ACTION` |

**Check Constraints:**

| Constraint | Column | Definition |
|------------|--------|------------|
| `CK_Notifications_ReadAt` | *(table-level)* | `([IsRead]=(0) AND [ReadAt] IS NULL OR [IsRead]=(1) AND [ReadAt] IS NOT NULL)` |

### Schema: `core`

#### `core.Addresses`

- **Live Row Count:** 0 | **Columns:** 16 | **Foreign Keys:** 2 | **Check Constraints:** 6

| # | Column | SQL Type | Nullability | Identity / Key | Default | Notes |
|---|--------|----------|-------------|----------------|---------|-------|
| 1 | `AddressId` | `bigint` | NOT NULL | PK, IDENTITY(1,1) | — | — |
| 2 | `UserId` | `bigint` | NOT NULL | FK -> `auth.Users(UserId)` | — | — |
| 3 | `AddressType` | `varchar(30)` | NOT NULL | — | — | — |
| 4 | `AddressLine1` | `nvarchar(200)` | NOT NULL | — | — | — |
| 5 | `AddressLine2` | `nvarchar(200)` | NULL | — | — | — |
| 6 | `Village` | `nvarchar(100)` | NULL | — | — | — |
| 7 | `Locality` | `nvarchar(100)` | NULL | — | — | — |
| 8 | `DistrictId` | `bigint` | NOT NULL | FK -> `core.Districts(DistrictId)` | — | — |
| 9 | `PostalCode` | `varchar(10)` | NOT NULL | — | — | — |
| 10 | `Latitude` | `decimal(9,6)` | NULL | — | — | — |
| 11 | `Longitude` | `decimal(9,6)` | NULL | — | — | — |
| 12 | `IsDefault` | `bit` | NOT NULL | — | `DF_Addresses_IsDefault`: `((0))` | — |
| 13 | `IsActive` | `bit` | NOT NULL | — | `DF_Addresses_IsActive`: `((1))` | — |
| 14 | `CreatedAt` | `datetime2(0)` | NOT NULL | — | `DF_Addresses_CreatedAt`: `(sysutcdatetime())` | — |
| 15 | `UpdatedAt` | `datetime2(0)` | NULL | — | — | — |
| 16 | `RowVersion` | `rowversion (timestamp)` | NOT NULL | — | — | Auto-incrementing optimistic concurrency token |

**Indexes & Keys:**

| Name | Kind | Key Columns | Included Columns | Filter |
|------|------|-------------|------------------|--------|
| `PK_Addresses` | PRIMARY KEY (CLUSTERED) | `AddressId` | — | — |
| `IX_Addresses_DistrictId` | INDEX (NONCLUSTERED) | `DistrictId` | — | — |
| `IX_Addresses_UserId` | INDEX (NONCLUSTERED) | `UserId` | `DistrictId`, `AddressType`, `IsDefault` | — |

**Foreign Keys:**

| Constraint | Column | References | On Delete / On Update |
|------------|--------|------------|-----------------------|
| `FK_Addresses_Districts` | `DistrictId` | `core.Districts(DistrictId)` | `NO_ACTION` / `NO_ACTION` |
| `FK_Addresses_Users` | `UserId` | `auth.Users(UserId)` | `NO_ACTION` / `NO_ACTION` |

**Check Constraints:**

| Constraint | Column | Definition |
|------------|--------|------------|
| `CK_Addresses_AddressLine1` | `AddressLine1` | `(len(Trim([AddressLine1]))>(0))` |
| `CK_Addresses_AddressType` | `AddressType` | `([AddressType]='OTHER' OR [AddressType]='DELIVERY' OR [AddressType]='PICKUP' OR [AddressType]='BILLING' OR [AddressType]='BUSINESS' OR [AddressType]='HOME')` |
| `CK_Addresses_Latitude` | `Latitude` | `([Latitude] IS NULL OR [Latitude]>=(-90) AND [Latitude]<=(90))` |
| `CK_Addresses_LocationCoordinates` | *(table-level)* | `([Latitude] IS NULL AND [Longitude] IS NULL OR [Latitude] IS NOT NULL AND [Longitude] IS NOT NULL)` |
| `CK_Addresses_Longitude` | `Longitude` | `([Longitude] IS NULL OR [Longitude]>=(-180) AND [Longitude]<=(180))` |
| `CK_Addresses_PostalCode` | `PostalCode` | `(len([PostalCode])>=(5) AND len([PostalCode])<=(10) AND NOT [PostalCode] like '%[^0-9]%')` |

#### `core.AuditLogs`

- **Live Row Count:** 0 | **Columns:** 12 | **Foreign Keys:** 1 | **Check Constraints:** 3

| # | Column | SQL Type | Nullability | Identity / Key | Default | Notes |
|---|--------|----------|-------------|----------------|---------|-------|
| 1 | `AuditLogId` | `bigint` | NOT NULL | PK, IDENTITY(1,1) | — | — |
| 2 | `UserId` | `bigint` | NULL | FK -> `auth.Users(UserId)` | — | — |
| 3 | `SchemaName` | `varchar(50)` | NOT NULL | — | — | — |
| 4 | `TableName` | `varchar(100)` | NOT NULL | — | — | — |
| 5 | `RecordId` | `nvarchar(100)` | NOT NULL | — | — | — |
| 6 | `ActionType` | `varchar(20)` | NOT NULL | — | — | — |
| 7 | `OldValues` | `nvarchar(max)` | NULL | — | — | — |
| 8 | `NewValues` | `nvarchar(max)` | NULL | — | — | — |
| 9 | `IpAddress` | `varchar(45)` | NULL | — | — | — |
| 10 | `UserAgent` | `nvarchar(500)` | NULL | — | — | — |
| 11 | `CorrelationId` | `uniqueidentifier` | NULL | — | — | — |
| 12 | `CreatedAt` | `datetime2(3)` | NOT NULL | — | `DF_AuditLogs_CreatedAt`: `(sysutcdatetime())` | — |

**Indexes & Keys:**

| Name | Kind | Key Columns | Included Columns | Filter |
|------|------|-------------|------------------|--------|
| `PK_AuditLogs` | PRIMARY KEY (CLUSTERED) | `AuditLogId` | — | — |
| `IX_AuditLogs_Record` | INDEX (NONCLUSTERED) | `SchemaName`, `TableName`, `RecordId`, `CreatedAt` DESC | — | — |
| `IX_AuditLogs_UserId_CreatedAt` | INDEX (NONCLUSTERED) | `UserId`, `CreatedAt` DESC | — | — |

**Foreign Keys:**

| Constraint | Column | References | On Delete / On Update |
|------------|--------|------------|-----------------------|
| `FK_AuditLogs_Users` | `UserId` | `auth.Users(UserId)` | `NO_ACTION` / `NO_ACTION` |

**Check Constraints:**

| Constraint | Column | Definition |
|------------|--------|------------|
| `CK_AuditLogs_ActionType` | `ActionType` | `([ActionType]='OTHER' OR [ActionType]='SECURITY' OR [ActionType]='LOGOUT' OR [ActionType]='LOGIN' OR [ActionType]='DELETE' OR [ActionType]='UPDATE' OR [ActionType]='INSERT')` |
| `CK_AuditLogs_NewValues_JSON` | `NewValues` | `([NewValues] IS NULL OR isjson([NewValues])=(1))` |
| `CK_AuditLogs_OldValues_JSON` | `OldValues` | `([OldValues] IS NULL OR isjson([OldValues])=(1))` |

#### `core.Districts`

- **Live Row Count:** 233 | **Columns:** 8 | **Foreign Keys:** 1 | **Check Constraints:** 2

| # | Column | SQL Type | Nullability | Identity / Key | Default | Notes |
|---|--------|----------|-------------|----------------|---------|-------|
| 1 | `DistrictId` | `bigint` | NOT NULL | PK, IDENTITY(1,1) | — | — |
| 2 | `StateId` | `bigint` | NOT NULL | FK -> `core.States(StateId)` | — | — |
| 3 | `DistrictCode` | `varchar(20)` | NULL | — | — | — |
| 4 | `DistrictName` | `nvarchar(100)` | NOT NULL | — | — | — |
| 5 | `IsActive` | `bit` | NOT NULL | — | `DF_Districts_IsActive`: `((1))` | — |
| 6 | `CreatedAt` | `datetime2(0)` | NOT NULL | — | `DF_Districts_CreatedAt`: `(sysutcdatetime())` | — |
| 7 | `UpdatedAt` | `datetime2(0)` | NULL | — | — | — |
| 8 | `RowVersion` | `rowversion (timestamp)` | NOT NULL | — | — | Auto-incrementing optimistic concurrency token |

**Indexes & Keys:**

| Name | Kind | Key Columns | Included Columns | Filter |
|------|------|-------------|------------------|--------|
| `PK_Districts` | PRIMARY KEY (CLUSTERED) | `DistrictId` | — | — |
| `UQ_Districts_State_DistrictName` | UNIQUE CONSTRAINT (NONCLUSTERED) | `StateId`, `DistrictName` | — | — |
| `IX_Districts_StateId` | INDEX (NONCLUSTERED) | `StateId` | `DistrictName`, `DistrictCode`, `IsActive` | — |

**Foreign Keys:**

| Constraint | Column | References | On Delete / On Update |
|------------|--------|------------|-----------------------|
| `FK_Districts_States` | `StateId` | `core.States(StateId)` | `NO_ACTION` / `NO_ACTION` |

**Check Constraints:**

| Constraint | Column | Definition |
|------------|--------|------------|
| `CK_Districts_DistrictCode` | `DistrictCode` | `([DistrictCode] IS NULL OR len(Trim([DistrictCode]))>(0))` |
| `CK_Districts_DistrictName` | `DistrictName` | `(len(Trim([DistrictName]))>(0))` |

#### `core.States`

- **Live Row Count:** 36 | **Columns:** 8 | **Foreign Keys:** 0 | **Check Constraints:** 3

| # | Column | SQL Type | Nullability | Identity / Key | Default | Notes |
|---|--------|----------|-------------|----------------|---------|-------|
| 1 | `StateId` | `bigint` | NOT NULL | PK, IDENTITY(1,1) | — | — |
| 2 | `StateCode` | `varchar(10)` | NOT NULL | — | — | — |
| 3 | `StateName` | `nvarchar(100)` | NOT NULL | — | — | — |
| 4 | `StateType` | `varchar(20)` | NOT NULL | — | `DF_States_StateType`: `('STATE')` | — |
| 5 | `IsActive` | `bit` | NOT NULL | — | `DF_States_IsActive`: `((1))` | — |
| 6 | `CreatedAt` | `datetime2(0)` | NOT NULL | — | `DF_States_CreatedAt`: `(sysutcdatetime())` | — |
| 7 | `UpdatedAt` | `datetime2(0)` | NULL | — | — | — |
| 8 | `RowVersion` | `rowversion (timestamp)` | NOT NULL | — | — | Auto-incrementing optimistic concurrency token |

**Indexes & Keys:**

| Name | Kind | Key Columns | Included Columns | Filter |
|------|------|-------------|------------------|--------|
| `PK_States` | PRIMARY KEY (CLUSTERED) | `StateId` | — | — |
| `UQ_States_StateCode` | UNIQUE CONSTRAINT (NONCLUSTERED) | `StateCode` | — | — |
| `UQ_States_StateName` | UNIQUE CONSTRAINT (NONCLUSTERED) | `StateName` | — | — |

**Check Constraints:**

| Constraint | Column | Definition |
|------------|--------|------------|
| `CK_States_StateCode` | `StateCode` | `(len([StateCode])>=(2) AND len([StateCode])<=(10) AND [StateCode]=upper([StateCode]))` |
| `CK_States_StateName` | `StateName` | `(len(Trim([StateName]))>(0))` |
| `CK_States_StateType` | `StateType` | `([StateType]='UNION_TERRITORY' OR [StateType]='STATE')` |

### Schema: `engagement`

#### `engagement.Disputes`

- **Live Row Count:** 0 | **Columns:** 15 | **Foreign Keys:** 4 | **Check Constraints:** 3

| # | Column | SQL Type | Nullability | Identity / Key | Default | Notes |
|---|--------|----------|-------------|----------------|---------|-------|
| 1 | `DisputeId` | `bigint` | NOT NULL | PK, IDENTITY(1,1) | — | — |
| 2 | `BookingId` | `bigint` | NOT NULL | FK -> `booking.Bookings(BookingId)` | — | — |
| 3 | `RaisedBy` | `bigint` | NOT NULL | FK -> `auth.Users(UserId)` | — | — |
| 4 | `AssignedTo` | `bigint` | NULL | FK -> `auth.Users(UserId)` | — | — |
| 5 | `DisputeNumber` | `varchar(50)` | NOT NULL | — | — | — |
| 6 | `DisputeType` | `varchar(50)` | NOT NULL | — | — | — |
| 7 | `Description` | `nvarchar(2000)` | NOT NULL | — | — | — |
| 8 | `EvidenceUrl` | `nvarchar(1000)` | NULL | — | — | — |
| 9 | `Status` | `varchar(30)` | NOT NULL | — | `DF_Disputes_Status`: `('OPEN')` | — |
| 10 | `Resolution` | `nvarchar(2000)` | NULL | — | — | — |
| 11 | `ResolvedBy` | `bigint` | NULL | FK -> `auth.Users(UserId)` | — | — |
| 12 | `ResolvedAt` | `datetime2(0)` | NULL | — | — | — |
| 13 | `CreatedAt` | `datetime2(0)` | NOT NULL | — | `DF_Disputes_CreatedAt`: `(sysutcdatetime())` | — |
| 14 | `UpdatedAt` | `datetime2(0)` | NULL | — | — | — |
| 15 | `RowVersion` | `rowversion (timestamp)` | NOT NULL | — | — | Auto-incrementing optimistic concurrency token |

**Indexes & Keys:**

| Name | Kind | Key Columns | Included Columns | Filter |
|------|------|-------------|------------------|--------|
| `PK_Disputes` | PRIMARY KEY (CLUSTERED) | `DisputeId` | — | — |
| `UQ_Disputes_DisputeNumber` | UNIQUE CONSTRAINT (NONCLUSTERED) | `DisputeNumber` | — | — |
| `IX_Disputes_Booking` | INDEX (NONCLUSTERED) | `BookingId` | — | — |
| `IX_Disputes_Status` | INDEX (NONCLUSTERED) | `Status`, `CreatedAt` DESC | — | — |

**Foreign Keys:**

| Constraint | Column | References | On Delete / On Update |
|------------|--------|------------|-----------------------|
| `FK_Disputes_AssignedTo` | `AssignedTo` | `auth.Users(UserId)` | `NO_ACTION` / `NO_ACTION` |
| `FK_Disputes_Booking` | `BookingId` | `booking.Bookings(BookingId)` | `NO_ACTION` / `NO_ACTION` |
| `FK_Disputes_RaisedBy` | `RaisedBy` | `auth.Users(UserId)` | `NO_ACTION` / `NO_ACTION` |
| `FK_Disputes_ResolvedBy` | `ResolvedBy` | `auth.Users(UserId)` | `NO_ACTION` / `NO_ACTION` |

**Check Constraints:**

| Constraint | Column | Definition |
|------------|--------|------------|
| `CK_Disputes_Description` | `Description` | `(len(Trim([Description]))>(0))` |
| `CK_Disputes_Status` | `Status` | `([Status]='CLOSED' OR [Status]='REJECTED' OR [Status]='RESOLVED' OR [Status]='AWAITING_INFORMATION' OR [Status]='UNDER_REVIEW' OR [Status]='OPEN')` |
| `CK_Disputes_Type` | `DisputeType` | `([DisputeType]='OTHER' OR [DisputeType]='FRAUD' OR [DisputeType]='CANCELLATION' OR [DisputeType]='DELIVERY' OR [DisputeType]='LATE_RETURN' OR [DisputeType]='PAYMENT' OR [DisputeType]='EQUIPMENT_DAMAGE')` |

#### `engagement.Reviews`

- **Live Row Count:** 0 | **Columns:** 12 | **Foreign Keys:** 4 | **Check Constraints:** 2

| # | Column | SQL Type | Nullability | Identity / Key | Default | Notes |
|---|--------|----------|-------------|----------------|---------|-------|
| 1 | `ReviewId` | `bigint` | NOT NULL | PK, IDENTITY(1,1) | — | — |
| 2 | `BookingId` | `bigint` | NOT NULL | FK -> `booking.Bookings(BookingId)` | — | — |
| 3 | `ReviewerId` | `bigint` | NOT NULL | FK -> `auth.Users(UserId)` | — | — |
| 4 | `RevieweeId` | `bigint` | NOT NULL | FK -> `auth.Users(UserId)` | — | — |
| 5 | `EquipmentId` | `bigint` | NOT NULL | FK -> `market.Equipment(EquipmentId)` | — | — |
| 6 | `Rating` | `tinyint` | NOT NULL | — | — | — |
| 7 | `ReviewTitle` | `nvarchar(150)` | NULL | — | — | — |
| 8 | `ReviewComment` | `nvarchar(2000)` | NULL | — | — | — |
| 9 | `IsVerified` | `bit` | NOT NULL | — | `DF_Reviews_IsVerified`: `((0))` | — |
| 10 | `IsVisible` | `bit` | NOT NULL | — | `DF_Reviews_IsVisible`: `((1))` | — |
| 11 | `CreatedAt` | `datetime2(0)` | NOT NULL | — | `DF_Reviews_CreatedAt`: `(sysutcdatetime())` | — |
| 12 | `UpdatedAt` | `datetime2(0)` | NULL | — | — | — |

**Indexes & Keys:**

| Name | Kind | Key Columns | Included Columns | Filter |
|------|------|-------------|------------------|--------|
| `PK_Reviews` | PRIMARY KEY (CLUSTERED) | `ReviewId` | — | — |
| `UQ_Reviews_Booking_Reviewer` | UNIQUE CONSTRAINT (NONCLUSTERED) | `BookingId`, `ReviewerId` | — | — |
| `IX_Reviews_Equipment` | INDEX (NONCLUSTERED) | `EquipmentId`, `CreatedAt` DESC | — | — |

**Foreign Keys:**

| Constraint | Column | References | On Delete / On Update |
|------------|--------|------------|-----------------------|
| `FK_Reviews_Booking` | `BookingId` | `booking.Bookings(BookingId)` | `NO_ACTION` / `NO_ACTION` |
| `FK_Reviews_Equipment` | `EquipmentId` | `market.Equipment(EquipmentId)` | `NO_ACTION` / `NO_ACTION` |
| `FK_Reviews_Reviewee` | `RevieweeId` | `auth.Users(UserId)` | `NO_ACTION` / `NO_ACTION` |
| `FK_Reviews_Reviewer` | `ReviewerId` | `auth.Users(UserId)` | `NO_ACTION` / `NO_ACTION` |

**Check Constraints:**

| Constraint | Column | Definition |
|------------|--------|------------|
| `CK_Reviews_Rating` | `Rating` | `([Rating]>=(1) AND [Rating]<=(5))` |
| `CK_Reviews_Users` | *(table-level)* | `([ReviewerId]<>[RevieweeId])` |

#### `engagement.SavedEquipment`

- **Live Row Count:** 0 | **Columns:** 4 | **Foreign Keys:** 2 | **Check Constraints:** 0

| # | Column | SQL Type | Nullability | Identity / Key | Default | Notes |
|---|--------|----------|-------------|----------------|---------|-------|
| 1 | `SavedEquipmentId` | `bigint` | NOT NULL | PK, IDENTITY(1,1) | — | — |
| 2 | `UserId` | `bigint` | NOT NULL | FK -> `auth.Users(UserId)` | — | — |
| 3 | `EquipmentId` | `bigint` | NOT NULL | FK -> `market.Equipment(EquipmentId)` | — | — |
| 4 | `SavedAt` | `datetime2(0)` | NOT NULL | — | `DF_SavedEquipment_SavedAt`: `(sysutcdatetime())` | — |

**Indexes & Keys:**

| Name | Kind | Key Columns | Included Columns | Filter |
|------|------|-------------|------------------|--------|
| `PK_SavedEquipment` | PRIMARY KEY (CLUSTERED) | `SavedEquipmentId` | — | — |
| `UQ_SavedEquipment_User_Equipment` | UNIQUE CONSTRAINT (NONCLUSTERED) | `UserId`, `EquipmentId` | — | — |
| `IX_SavedEquipment_User` | INDEX (NONCLUSTERED) | `UserId` | — | — |

**Foreign Keys:**

| Constraint | Column | References | On Delete / On Update |
|------------|--------|------------|-----------------------|
| `FK_SavedEquipment_Equipment` | `EquipmentId` | `market.Equipment(EquipmentId)` | `NO_ACTION` / `NO_ACTION` |
| `FK_SavedEquipment_User` | `UserId` | `auth.Users(UserId)` | `NO_ACTION` / `NO_ACTION` |

### Schema: `market`

#### `market.Equipment`

- **Live Row Count:** 0 | **Columns:** 21 | **Foreign Keys:** 3 | **Check Constraints:** 8

| # | Column | SQL Type | Nullability | Identity / Key | Default | Notes |
|---|--------|----------|-------------|----------------|---------|-------|
| 1 | `EquipmentId` | `bigint` | NOT NULL | PK, IDENTITY(1,1) | — | — |
| 2 | `OwnerId` | `bigint` | NOT NULL | FK -> `auth.Users(UserId)` | — | — |
| 3 | `CategoryId` | `bigint` | NOT NULL | FK -> `market.EquipmentCategories(CategoryId)` | — | — |
| 4 | `AddressId` | `bigint` | NOT NULL | FK -> `core.Addresses(AddressId)` | — | — |
| 5 | `EquipmentName` | `nvarchar(150)` | NOT NULL | — | — | — |
| 6 | `Slug` | `varchar(180)` | NOT NULL | — | — | — |
| 7 | `Description` | `nvarchar(max)` | NOT NULL | — | — | — |
| 8 | `Brand` | `nvarchar(100)` | NULL | — | — | — |
| 9 | `Model` | `nvarchar(100)` | NULL | — | — | — |
| 10 | `ManufacturingYear` | `smallint` | NULL | — | — | — |
| 11 | `Condition` | `varchar(30)` | NOT NULL | — | — | — |
| 12 | `RentalPricePerDay` | `decimal(18,2)` | NOT NULL | — | — | — |
| 13 | `SecurityDeposit` | `decimal(18,2)` | NOT NULL | — | `DF_Equipment_SecurityDeposit`: `((0))` | — |
| 14 | `MinimumRentalDays` | `smallint` | NOT NULL | — | `DF_Equipment_MinRentalDays`: `((1))` | — |
| 15 | `MaximumRentalDays` | `smallint` | NULL | — | — | — |
| 16 | `Status` | `varchar(30)` | NOT NULL | — | `DF_Equipment_Status`: `('DRAFT')` | — |
| 17 | `IsVerified` | `bit` | NOT NULL | — | `DF_Equipment_IsVerified`: `((0))` | — |
| 18 | `PublishedAt` | `datetime2(0)` | NULL | — | — | — |
| 19 | `CreatedAt` | `datetime2(0)` | NOT NULL | — | `DF_Equipment_CreatedAt`: `(sysutcdatetime())` | — |
| 20 | `UpdatedAt` | `datetime2(0)` | NULL | — | — | — |
| 21 | `RowVersion` | `rowversion (timestamp)` | NOT NULL | — | — | Auto-incrementing optimistic concurrency token |

**Indexes & Keys:**

| Name | Kind | Key Columns | Included Columns | Filter |
|------|------|-------------|------------------|--------|
| `PK_Equipment` | PRIMARY KEY (CLUSTERED) | `EquipmentId` | — | — |
| `UQ_Equipment_Slug` | UNIQUE CONSTRAINT (NONCLUSTERED) | `Slug` | — | — |
| `IX_Equipment_Category_Status` | INDEX (NONCLUSTERED) | `CategoryId`, `Status` | — | — |
| `IX_Equipment_OwnerId` | INDEX (NONCLUSTERED) | `OwnerId` | — | — |

**Foreign Keys:**

| Constraint | Column | References | On Delete / On Update |
|------------|--------|------------|-----------------------|
| `FK_Equipment_Address` | `AddressId` | `core.Addresses(AddressId)` | `NO_ACTION` / `NO_ACTION` |
| `FK_Equipment_Category` | `CategoryId` | `market.EquipmentCategories(CategoryId)` | `NO_ACTION` / `NO_ACTION` |
| `FK_Equipment_Owner` | `OwnerId` | `auth.Users(UserId)` | `NO_ACTION` / `NO_ACTION` |

**Check Constraints:**

| Constraint | Column | Definition |
|------------|--------|------------|
| `CK_Equipment_Condition` | `Condition` | `([Condition]='FAIR' OR [Condition]='GOOD' OR [Condition]='EXCELLENT' OR [Condition]='NEW')` |
| `CK_Equipment_Deposit` | `SecurityDeposit` | `([SecurityDeposit]>=(0))` |
| `CK_Equipment_ManufacturingYear` | `ManufacturingYear` | `([ManufacturingYear] IS NULL OR [ManufacturingYear]>=(1900) AND [ManufacturingYear]<=(2100))` |
| `CK_Equipment_MaximumDays` | *(table-level)* | `([MaximumRentalDays] IS NULL OR [MaximumRentalDays]>=[MinimumRentalDays])` |
| `CK_Equipment_MinimumDays` | `MinimumRentalDays` | `([MinimumRentalDays]>=(1))` |
| `CK_Equipment_Name` | `EquipmentName` | `(len(Trim([EquipmentName]))>(0))` |
| `CK_Equipment_Price` | `RentalPricePerDay` | `([RentalPricePerDay]>(0))` |
| `CK_Equipment_Status` | `Status` | `([Status]='ARCHIVED' OR [Status]='UNAVAILABLE' OR [Status]='SUSPENDED' OR [Status]='REJECTED' OR [Status]='PUBLISHED' OR [Status]='PENDING_APPROVAL' OR [Status]='DRAFT')` |

#### `market.EquipmentAvailabilityBlocks`

- **Live Row Count:** 0 | **Columns:** 8 | **Foreign Keys:** 2 | **Check Constraints:** 2

| # | Column | SQL Type | Nullability | Identity / Key | Default | Notes |
|---|--------|----------|-------------|----------------|---------|-------|
| 1 | `AvailabilityBlockId` | `bigint` | NOT NULL | PK, IDENTITY(1,1) | — | — |
| 2 | `EquipmentId` | `bigint` | NOT NULL | FK -> `market.Equipment(EquipmentId)` | — | — |
| 3 | `StartAt` | `datetime2(0)` | NOT NULL | — | — | — |
| 4 | `EndAt` | `datetime2(0)` | NOT NULL | — | — | — |
| 5 | `BlockType` | `varchar(30)` | NOT NULL | — | — | — |
| 6 | `Reason` | `nvarchar(250)` | NULL | — | — | — |
| 7 | `CreatedBy` | `bigint` | NULL | FK -> `auth.Users(UserId)` | — | — |
| 8 | `CreatedAt` | `datetime2(0)` | NOT NULL | — | `DF_AvailabilityBlocks_CreatedAt`: `(sysutcdatetime())` | — |

**Indexes & Keys:**

| Name | Kind | Key Columns | Included Columns | Filter |
|------|------|-------------|------------------|--------|
| `PK_EquipmentAvailabilityBlocks` | PRIMARY KEY (CLUSTERED) | `AvailabilityBlockId` | — | — |
| `IX_Availability_Equipment_Dates` | INDEX (NONCLUSTERED) | `EquipmentId`, `StartAt`, `EndAt` | — | — |

**Foreign Keys:**

| Constraint | Column | References | On Delete / On Update |
|------------|--------|------------|-----------------------|
| `FK_AvailabilityBlocks_CreatedBy` | `CreatedBy` | `auth.Users(UserId)` | `NO_ACTION` / `NO_ACTION` |
| `FK_AvailabilityBlocks_Equipment` | `EquipmentId` | `market.Equipment(EquipmentId)` | `NO_ACTION` / `NO_ACTION` |

**Check Constraints:**

| Constraint | Column | Definition |
|------------|--------|------------|
| `CK_AvailabilityBlocks_Date` | *(table-level)* | `([EndAt]>[StartAt])` |
| `CK_AvailabilityBlocks_Type` | `BlockType` | `([BlockType]='OTHER' OR [BlockType]='BOOKING' OR [BlockType]='OWNER_BLOCK' OR [BlockType]='MAINTENANCE')` |

#### `market.EquipmentCategories`

- **Live Row Count:** 17 | **Columns:** 9 | **Foreign Keys:** 1 | **Check Constraints:** 2

| # | Column | SQL Type | Nullability | Identity / Key | Default | Notes |
|---|--------|----------|-------------|----------------|---------|-------|
| 1 | `CategoryId` | `bigint` | NOT NULL | PK, IDENTITY(1,1) | — | — |
| 2 | `ParentCategoryId` | `bigint` | NULL | FK -> `market.EquipmentCategories(CategoryId)` | — | — |
| 3 | `CategoryName` | `nvarchar(100)` | NOT NULL | — | — | — |
| 4 | `CategorySlug` | `varchar(120)` | NOT NULL | — | — | — |
| 5 | `Description` | `nvarchar(500)` | NULL | — | — | — |
| 6 | `IsActive` | `bit` | NOT NULL | — | `DF_EquipmentCategories_IsActive`: `((1))` | — |
| 7 | `CreatedAt` | `datetime2(0)` | NOT NULL | — | `DF_EquipmentCategories_CreatedAt`: `(sysutcdatetime())` | — |
| 8 | `UpdatedAt` | `datetime2(0)` | NULL | — | — | — |
| 9 | `RowVersion` | `rowversion (timestamp)` | NOT NULL | — | — | Auto-incrementing optimistic concurrency token |

**Indexes & Keys:**

| Name | Kind | Key Columns | Included Columns | Filter |
|------|------|-------------|------------------|--------|
| `PK_EquipmentCategories` | PRIMARY KEY (CLUSTERED) | `CategoryId` | — | — |
| `UQ_EquipmentCategories_Slug` | UNIQUE CONSTRAINT (NONCLUSTERED) | `CategorySlug` | — | — |

**Foreign Keys:**

| Constraint | Column | References | On Delete / On Update |
|------------|--------|------------|-----------------------|
| `FK_EquipmentCategories_Parent` | `ParentCategoryId` | `market.EquipmentCategories(CategoryId)` | `NO_ACTION` / `NO_ACTION` |

**Check Constraints:**

| Constraint | Column | Definition |
|------------|--------|------------|
| `CK_EquipmentCategories_Name` | `CategoryName` | `(len(Trim([CategoryName]))>(0))` |
| `CK_EquipmentCategories_Parent` | *(table-level)* | `([ParentCategoryId] IS NULL OR [ParentCategoryId]<>[CategoryId])` |

#### `market.EquipmentImages`

- **Live Row Count:** 0 | **Columns:** 8 | **Foreign Keys:** 1 | **Check Constraints:** 2

| # | Column | SQL Type | Nullability | Identity / Key | Default | Notes |
|---|--------|----------|-------------|----------------|---------|-------|
| 1 | `EquipmentImageId` | `bigint` | NOT NULL | PK, IDENTITY(1,1) | — | — |
| 2 | `EquipmentId` | `bigint` | NOT NULL | FK -> `market.Equipment(EquipmentId)` | — | — |
| 3 | `ImageUrl` | `nvarchar(1000)` | NOT NULL | — | — | — |
| 4 | `StorageKey` | `nvarchar(500)` | NOT NULL | — | — | — |
| 5 | `AltText` | `nvarchar(250)` | NULL | — | — | — |
| 6 | `DisplayOrder` | `smallint` | NOT NULL | — | `DF_EquipmentImages_DisplayOrder`: `((0))` | — |
| 7 | `IsPrimary` | `bit` | NOT NULL | — | `DF_EquipmentImages_IsPrimary`: `((0))` | — |
| 8 | `CreatedAt` | `datetime2(0)` | NOT NULL | — | `DF_EquipmentImages_CreatedAt`: `(sysutcdatetime())` | — |

**Indexes & Keys:**

| Name | Kind | Key Columns | Included Columns | Filter |
|------|------|-------------|------------------|--------|
| `PK_EquipmentImages` | PRIMARY KEY (CLUSTERED) | `EquipmentImageId` | — | — |
| `UQ_EquipmentImages_StorageKey` | UNIQUE CONSTRAINT (NONCLUSTERED) | `StorageKey` | — | — |
| `UX_EquipmentImages_Primary` | UNIQUE INDEX (NONCLUSTERED) | `EquipmentId` | — | `([IsPrimary]=(1))` |
| `IX_EquipmentImages_EquipmentId` | INDEX (NONCLUSTERED) | `EquipmentId` | — | — |

**Foreign Keys:**

| Constraint | Column | References | On Delete / On Update |
|------------|--------|------------|-----------------------|
| `FK_EquipmentImages_Equipment` | `EquipmentId` | `market.Equipment(EquipmentId)` | `NO_ACTION` / `NO_ACTION` |

**Check Constraints:**

| Constraint | Column | Definition |
|------------|--------|------------|
| `CK_EquipmentImages_DisplayOrder` | `DisplayOrder` | `([DisplayOrder]>=(0))` |
| `CK_EquipmentImages_ImageUrl` | `ImageUrl` | `(len(Trim([ImageUrl]))>(0))` |

#### `market.OwnerDocuments`

- **Live Row Count:** 0 | **Columns:** 12 | **Foreign Keys:** 2 | **Check Constraints:** 3

| # | Column | SQL Type | Nullability | Identity / Key | Default | Notes |
|---|--------|----------|-------------|----------------|---------|-------|
| 1 | `OwnerDocumentId` | `bigint` | NOT NULL | PK, IDENTITY(1,1) | — | — |
| 2 | `OwnerId` | `bigint` | NOT NULL | FK -> `auth.Users(UserId)` | — | — |
| 3 | `DocumentType` | `varchar(50)` | NOT NULL | — | — | — |
| 4 | `DocumentNumber` | `nvarchar(100)` | NULL | — | — | — |
| 5 | `DocumentUrl` | `nvarchar(1000)` | NOT NULL | — | — | — |
| 6 | `StorageKey` | `nvarchar(500)` | NOT NULL | — | — | — |
| 7 | `VerificationStatus` | `varchar(30)` | NOT NULL | — | `DF_OwnerDocuments_Status`: `('PENDING')` | — |
| 8 | `VerifiedBy` | `bigint` | NULL | FK -> `auth.Users(UserId)` | — | — |
| 9 | `VerifiedAt` | `datetime2(0)` | NULL | — | — | — |
| 10 | `RejectionReason` | `nvarchar(500)` | NULL | — | — | — |
| 11 | `UploadedAt` | `datetime2(0)` | NOT NULL | — | `DF_OwnerDocuments_UploadedAt`: `(sysutcdatetime())` | — |
| 12 | `RowVersion` | `rowversion (timestamp)` | NOT NULL | — | — | Auto-incrementing optimistic concurrency token |

**Indexes & Keys:**

| Name | Kind | Key Columns | Included Columns | Filter |
|------|------|-------------|------------------|--------|
| `PK_OwnerDocuments` | PRIMARY KEY (CLUSTERED) | `OwnerDocumentId` | — | — |
| `UQ_OwnerDocuments_StorageKey` | UNIQUE CONSTRAINT (NONCLUSTERED) | `StorageKey` | — | — |
| `IX_OwnerDocuments_Owner_Status` | INDEX (NONCLUSTERED) | `OwnerId`, `VerificationStatus` | — | — |

**Foreign Keys:**

| Constraint | Column | References | On Delete / On Update |
|------------|--------|------------|-----------------------|
| `FK_OwnerDocuments_Owner` | `OwnerId` | `auth.Users(UserId)` | `NO_ACTION` / `NO_ACTION` |
| `FK_OwnerDocuments_VerifiedBy` | `VerifiedBy` | `auth.Users(UserId)` | `NO_ACTION` / `NO_ACTION` |

**Check Constraints:**

| Constraint | Column | Definition |
|------------|--------|------------|
| `CK_OwnerDocuments_Status` | `VerificationStatus` | `([VerificationStatus]='EXPIRED' OR [VerificationStatus]='REJECTED' OR [VerificationStatus]='VERIFIED' OR [VerificationStatus]='PENDING')` |
| `CK_OwnerDocuments_Type` | `DocumentType` | `([DocumentType]='OTHER' OR [DocumentType]='OWNERSHIP_PROOF' OR [DocumentType]='BUSINESS_LICENSE' OR [DocumentType]='DRIVING_LICENSE' OR [DocumentType]='PAN' OR [DocumentType]='AADHAAR')` |
| `CK_OwnerDocuments_Verification` | *(table-level)* | `([VerificationStatus]='VERIFIED' AND [VerifiedAt] IS NOT NULL AND [VerifiedBy] IS NOT NULL OR [VerificationStatus]<>'VERIFIED')` |

---

## 5. SQLAlchemy 2.x Model-to-Table Mapping

The FastAPI backend (`backend/app/`) maps all **30 live `AgriRentDB` tables** using **SQLAlchemy 2.x** (`sqlalchemy>=2.0.36` + `pyodbc>=5.3.0` inside `backend/.venv`). The dedicated `intelligence/` FastAPI microservice (`intelligence/app/`, port `8001`, `intelligence/.venv`) also reads `AgriRentDB` **read-only** via SQLAlchemy 2.x + `pyodbc` across `agri.*`, `market.*`, `booking.Bookings`, `core.{States,Districts,Addresses}`, and `engagement.Reviews`. Live connectivity to `THEJAS\SQLEXPRESS` / `AgriRentDB` via `ODBC Driver 18 for SQL Server` was verified (`('AgriRentDB', 30)`), and targeting `sqlalchemy>=2.0.36` avoids the `SAWarning: Unrecognized server version info '17.0.1000.7'` emitted by `SQLAlchemy 2.0.29` on SQL Server 2025.

> [!IMPORTANT]
> - **Target Model Layout (Phase 2):** `backend/app/models/*.py` defines explicit declarative mappings (`__tablename__` + `__table_args__ = {"schema": "<schema>"}`) against the immutable `AgriRentDB` tables—never call `Base.metadata.create_all()` or alter database DDL from ORM models.
> - **Pending Auth Token Tables:** `auth.EmailVerificationTokens` and `auth.PasswordResetTokens` do **not** exist in the 30 live tables and remain documented in [`docs/sql/add-auth-token-tables.sql`](./sql/add-auth-token-tables.sql) pending user approval; do not register active runtime ORM classes for them until the SQL script is executed.

### Package Structure (`backend/app/models/`)

- `backend/app/core/database.py`: Shared `Base(DeclarativeBase)` and SQLAlchemy engine/session factory.
- `backend/app/models/__init__.py`: Re-exports all 30 ORM model classes for repository imports and metadata inspection (read-only).
- One module per SQL Server schema: `agri.py`, `auth.py`, `billing.py`, `booking.py`, `communication.py`, `core.py`, `engagement.py`, `market.py`.

### Complete 30-Table Mapping

| Module (`backend/app/models/...`) | SQLAlchemy Model Class | Exact SQL Server Table | Surrogate PK (`bigint IDENTITY`) | `RowVersion` (`TIMESTAMP`) | Key Constraints / Notes |
|---|---|---|---|---|---|
| `agri.py` | `Crop` | `[agri].[Crops]` | `CropId` | No | `UQ_Crops_CropName`, 17 seeded rows |
| `agri.py` | `CropOperation` | `[agri].[CropOperations]` | `CropOperationId` | No | `UQ_CropOperations_Code`, 138 seeded rows |
| `agri.py` | `OperationEquipmentCategory` | `[agri].[OperationEquipmentCategories]` | `OperationEquipmentCategoryId` | No | `UQ_OperationEquipment`, 341 seeded rows |
| `auth.py` | `User` | `[auth].[Users]` | `UserId` | Yes | `UQ_Users_NormalizedEmail`, `CK_Users_NormalizedEmail` |
| `auth.py` | `Role` | `[auth].[Roles]` | `RoleId` | Yes | `UQ_Roles_NormalizedRoleName`, 4 seeded rows |
| `auth.py` | `UserRole` | `[auth].[UserRoles]` | `UserRoleId` | No | `UQ_UserRoles_UserId_RoleId`, 3 `NO_ACTION` FKs |
| `auth.py` | `RefreshToken` | `[auth].[RefreshTokens]` | `RefreshTokenId` | Yes | `TokenHash` (`binary(32)`), `TokenFamilyId` (`uniqueidentifier`), self-FK `ReplacedByTokenId` |
| `billing.py` | `PaymentOrder` | `[billing].[PaymentOrders]` | `PaymentOrderId` | Yes | `UQ_PaymentOrders_IdempotencyKey`, `UQ_PaymentOrders_OrderNumber` |
| `billing.py` | `PaymentTransaction` | `[billing].[PaymentTransactions]` | `PaymentTransactionId` | No | Filtered unique index `UX_PaymentTransactions_ProviderTransaction` |
| `billing.py` | `PaymentWebhookEvent` | `[billing].[PaymentWebhookEvents]` | `PaymentWebhookEventId` | No | `UQ_PaymentWebhookEvents_ProviderEvent`, `CK_Webhook_Payload` (`isjson = 1`) |
| `billing.py` | `Refund` | `[billing].[Refunds]` | `RefundId` | No | `UQ_Refunds_RefundNumber`, filtered unique index `UX_Refunds_ProviderRefundId` |
| `booking.py` | `Booking` | `[booking].[Bookings]` | `BookingId` | Yes | `UQ_Bookings_BookingNumber`, serialized via `UPDLOCK, HOLDLOCK` |
| `booking.py` | `BookingCharge` | `[booking].[BookingCharges]` | `BookingChargeId` | No | Itemized charges (`RENTAL`, `SECURITY_DEPOSIT`, `DELIVERY`, `TAX`, etc.) |
| `booking.py` | `BookingStatusHistory` | `[booking].[BookingStatusHistory]` | `BookingStatusHistoryId` | No | Immutable status transition audit trail |
| `communication.py` | `Conversation` | `[communication].[Conversations]` | `ConversationId` | No | `CK_Conversations_Type` (`DIRECT`, `BOOKING`, `SUPPORT`, `GROUP`) |
| `communication.py` | `ConversationParticipant` | `[communication].[ConversationParticipants]` | `ConversationParticipantId` | No | `UQ_ConversationParticipants` (`ConversationId`, `UserId`) |
| `communication.py` | `Message` | `[communication].[Messages]` | `MessageId` | No | `CK_Messages_Content`, `CK_Messages_Type` |
| `communication.py` | `Notification` | `[communication].[Notifications]` | `NotificationId` | No | Filtered index `IX_Notifications_User_Unread` (`IsRead = 0`) |
| `core.py` | `State` | `[core].[States]` | `StateId` | Yes | `UQ_States_StateCode`, `UQ_States_StateName`, 36 seeded rows |
| `core.py` | `District` | `[core].[Districts]` | `DistrictId` | Yes | `UQ_Districts_State_DistrictName`, 233 seeded rows |
| `core.py` | `Address` | `[core].[Addresses]` | `AddressId` | Yes | `CK_Addresses_LocationCoordinates` (`Latitude`/`Longitude` pair) |
| `core.py` | `AuditLog` | `[core].[AuditLogs]` | `AuditLogId` | No | `CreatedAt` is `datetime2(3)`; `OldValues`/`NewValues` (`isjson = 1`) |
| `engagement.py` | `Dispute` | `[engagement].[Disputes]` | `DisputeId` | Yes | `UQ_Disputes_DisputeNumber`, `CK_Disputes_Status`, `CK_Disputes_Type` |
| `engagement.py` | `Review` | `[engagement].[Reviews]` | `ReviewId` | No | `UQ_Reviews_Booking_Reviewer`, `CK_Reviews_Rating`, `CK_Reviews_Users` |
| `engagement.py` | `SavedEquipment` | `[engagement].[SavedEquipment]` | `SavedEquipmentId` | No | `UQ_SavedEquipment_User_Equipment` |
| `market.py` | `EquipmentCategory` | `[market].[EquipmentCategories]` | `CategoryId` | Yes | `UQ_EquipmentCategories_Slug`, self-FK `ParentCategoryId`, 17 seeded rows |
| `market.py` | `Equipment` | `[market].[Equipment]` | `EquipmentId` | Yes | `UQ_Equipment_Slug`, `Status = 'PUBLISHED'` & `IsVerified = 1` gate |
| `market.py` | `EquipmentImage` | `[market].[EquipmentImages]` | `EquipmentImageId` | No | `UQ_EquipmentImages_StorageKey`, filtered unique index `UX_EquipmentImages_Primary` |
| `market.py` | `EquipmentAvailabilityBlock` | `[market].[EquipmentAvailabilityBlocks]` | `AvailabilityBlockId` | No | `CK_AvailabilityBlocks_Date`, `CK_AvailabilityBlocks_Type` |
| `market.py` | `OwnerDocument` | `[market].[OwnerDocuments]` | `OwnerDocumentId` | Yes | `UQ_OwnerDocuments_StorageKey`, `CK_OwnerDocuments_Verification` |

### SQLAlchemy 2.x Column & Relationship Conventions

1. **Explicit Column Name Binding:** Map Python `snake_case` attributes explicitly to exact PascalCase SQL Server column names (e.g., `user_id: Mapped[int] = mapped_column("UserId", BigInteger, primary_key=True, autoincrement=True)`), preserving case-accurate `AgriRentDB` column names without altering SQL Server.
2. **Schema-Qualified Foreign Keys:** All `ForeignKey(...)` definitions must include the SQL Server schema prefix (`ForeignKey("auth.Users.UserId", ondelete="NO ACTION", onupdate="NO ACTION")`). Never enable ORM `cascade="all, delete-orphan"` against referenced parent entities, because all 49 FKs enforce `NO_ACTION`.
3. **Server-Generated `RowVersion` Columns:** On the 12 `RowVersion` tables, map `row_version: Mapped[bytes] = mapped_column("RowVersion", TIMESTAMP, server_default=FetchedValue(), nullable=False)` and never pass `row_version` in `INSERT` or `UPDATE` value dicts (use it only in `WHERE` predicates for optimistic concurrency).
4. **Explicitly Normalized Columns:** `auth.Users.NormalizedEmail` and `auth.Roles.NormalizedRoleName` are regular `nvarchar` columns guarded by `CHECK` constraints—always populate them via `.strip().upper()` in application/repository code before flush.
5. **Typed Precision Mapping:** Map `decimal(18,2)` / `decimal(10,2)` / `decimal(9,6)` to `Numeric(precision, scale, asdecimal=True)` so Python always uses `decimal.Decimal`, `binary(32)` to `LargeBinary(32)`, and `uniqueidentifier` to `UNIQUEIDENTIFIER(as_uuid=True)`.

