-- Idempotent T-SQL migration for hourly/daily rental models, pricing charges,
-- operating availability windows, booking hold expiry, and query performance indexes.

SET NOCOUNT ON;
GO

/* ============================================================================
   1. market.Equipment new columns
   ============================================================================ */

IF COL_LENGTH('market.Equipment', 'RentalModel') IS NULL
BEGIN
    ALTER TABLE [market].[Equipment]
        ADD [RentalModel] VARCHAR(20) NOT NULL
            CONSTRAINT [DF_Equipment_RentalModel] DEFAULT ('DAILY');
END;
GO

IF COL_LENGTH('market.Equipment', 'RentalPricePerHour') IS NULL
BEGIN
    ALTER TABLE [market].[Equipment]
        ADD [RentalPricePerHour] DECIMAL(18, 2) NULL;
END;
GO

IF COL_LENGTH('market.Equipment', 'MinimumRentalHours') IS NULL
BEGIN
    ALTER TABLE [market].[Equipment]
        ADD [MinimumRentalHours] SMALLINT NOT NULL
            CONSTRAINT [DF_Equipment_MinimumRentalHours] DEFAULT (1);
END;
GO

IF COL_LENGTH('market.Equipment', 'MaximumRentalHours') IS NULL
BEGIN
    ALTER TABLE [market].[Equipment]
        ADD [MaximumRentalHours] SMALLINT NULL;
END;
GO

IF COL_LENGTH('market.Equipment', 'DriverIncluded') IS NULL
BEGIN
    ALTER TABLE [market].[Equipment]
        ADD [DriverIncluded] BIT NOT NULL
            CONSTRAINT [DF_Equipment_DriverIncluded] DEFAULT (0);
END;
GO

IF COL_LENGTH('market.Equipment', 'FuelIncluded') IS NULL
BEGIN
    ALTER TABLE [market].[Equipment]
        ADD [FuelIncluded] BIT NOT NULL
            CONSTRAINT [DF_Equipment_FuelIncluded] DEFAULT (0);
END;
GO

IF COL_LENGTH('market.Equipment', 'TransportationIncluded') IS NULL
BEGIN
    ALTER TABLE [market].[Equipment]
        ADD [TransportationIncluded] BIT NOT NULL
            CONSTRAINT [DF_Equipment_TransportationIncluded] DEFAULT (0);
END;
GO

IF COL_LENGTH('market.Equipment', 'AdditionalHourlyCharge') IS NULL
BEGIN
    ALTER TABLE [market].[Equipment]
        ADD [AdditionalHourlyCharge] DECIMAL(18, 2) NOT NULL
            CONSTRAINT [DF_Equipment_AdditionalHourlyCharge] DEFAULT (0);
END;
GO

IF COL_LENGTH('market.Equipment', 'TransportationCharge') IS NULL
BEGIN
    ALTER TABLE [market].[Equipment]
        ADD [TransportationCharge] DECIMAL(18, 2) NOT NULL
            CONSTRAINT [DF_Equipment_TransportationCharge] DEFAULT (0);
END;
GO

IF COL_LENGTH('market.Equipment', 'FuelCharge') IS NULL
BEGIN
    ALTER TABLE [market].[Equipment]
        ADD [FuelCharge] DECIMAL(18, 2) NOT NULL
            CONSTRAINT [DF_Equipment_FuelCharge] DEFAULT (0);
END;
GO

IF COL_LENGTH('market.Equipment', 'ServiceArea') IS NULL
BEGIN
    ALTER TABLE [market].[Equipment]
        ADD [ServiceArea] NVARCHAR(250) NULL;
END;
GO

IF COL_LENGTH('market.Equipment', 'OperatingHoursStart') IS NULL
BEGIN
    ALTER TABLE [market].[Equipment]
        ADD [OperatingHoursStart] VARCHAR(5) NULL;
END;
GO

IF COL_LENGTH('market.Equipment', 'OperatingHoursEnd') IS NULL
BEGIN
    ALTER TABLE [market].[Equipment]
        ADD [OperatingHoursEnd] VARCHAR(5) NULL;
END;
GO

IF COL_LENGTH('market.Equipment', 'AvailableWeekdays') IS NULL
BEGIN
    ALTER TABLE [market].[Equipment]
        ADD [AvailableWeekdays] VARCHAR(50) NULL;
END;
GO

IF COL_LENGTH('market.Equipment', 'BookingNoticeHours') IS NULL
BEGIN
    ALTER TABLE [market].[Equipment]
        ADD [BookingNoticeHours] SMALLINT NOT NULL
            CONSTRAINT [DF_Equipment_BookingNoticeHours] DEFAULT (0);
END;
GO

IF NOT EXISTS (
    SELECT 1
    FROM sys.check_constraints
    WHERE name = 'CK_Equipment_RentalModel'
      AND parent_object_id = OBJECT_ID('market.Equipment')
)
BEGIN
    ALTER TABLE [market].[Equipment]
        ADD CONSTRAINT [CK_Equipment_RentalModel]
            CHECK ([RentalModel] IN ('HOURLY', 'DAILY', 'BOTH'));
END;
GO

/* ============================================================================
   2. booking.Bookings new columns
   ============================================================================ */

IF COL_LENGTH('booking.Bookings', 'RentalType') IS NULL
BEGIN
    ALTER TABLE [booking].[Bookings]
        ADD [RentalType] VARCHAR(20) NOT NULL
            CONSTRAINT [DF_Bookings_RentalType] DEFAULT ('DAILY');
END;
GO

IF COL_LENGTH('booking.Bookings', 'RentalHours') IS NULL
BEGIN
    ALTER TABLE [booking].[Bookings]
        ADD [RentalHours] SMALLINT NULL;
END;
GO

IF COL_LENGTH('booking.Bookings', 'HourlyRate') IS NULL
BEGIN
    ALTER TABLE [booking].[Bookings]
        ADD [HourlyRate] DECIMAL(18, 2) NULL;
END;
GO

IF COL_LENGTH('booking.Bookings', 'DriverIncluded') IS NULL
BEGIN
    ALTER TABLE [booking].[Bookings]
        ADD [DriverIncluded] BIT NOT NULL
            CONSTRAINT [DF_Bookings_DriverIncluded] DEFAULT (0);
END;
GO

IF COL_LENGTH('booking.Bookings', 'HoldExpiresAt') IS NULL
BEGIN
    ALTER TABLE [booking].[Bookings]
        ADD [HoldExpiresAt] DATETIME2(0) NULL;
END;
GO

IF NOT EXISTS (
    SELECT 1
    FROM sys.check_constraints
    WHERE name = 'CK_Bookings_RentalType'
      AND parent_object_id = OBJECT_ID('booking.Bookings')
)
BEGIN
    ALTER TABLE [booking].[Bookings]
        ADD CONSTRAINT [CK_Bookings_RentalType]
            CHECK ([RentalType] IN ('HOURLY', 'DAILY'));
END;
GO

/* ============================================================================
   3. Performance indexes
   ============================================================================ */

IF NOT EXISTS (
    SELECT 1
    FROM sys.indexes
    WHERE name = 'IX_Equipment_OwnerId_Status_CreatedAt'
      AND object_id = OBJECT_ID('market.Equipment')
)
BEGIN
    CREATE NONCLUSTERED INDEX [IX_Equipment_OwnerId_Status_CreatedAt]
        ON [market].[Equipment] ([OwnerId], [Status], [CreatedAt] DESC);
END;
GO

IF NOT EXISTS (
    SELECT 1
    FROM sys.indexes
    WHERE name = 'IX_Bookings_EquipmentId_Status_Dates'
      AND object_id = OBJECT_ID('booking.Bookings')
)
BEGIN
    CREATE NONCLUSTERED INDEX [IX_Bookings_EquipmentId_Status_Dates]
        ON [booking].[Bookings] ([EquipmentId], [Status], [StartAt], [EndAt]);
END;
GO
