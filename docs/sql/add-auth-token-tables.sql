/*
===============================================================================
  AgriRentDB - Additive Auth Token Tables DDL (Manual Review & Execution)
===============================================================================
  Target Instance : THEJAS\SQLEXPRESS
  Target Database : AgriRentDB
  Target Schema   : auth
  Purpose         : Add auth.EmailVerificationTokens and auth.PasswordResetTokens
                    matching existing AgriRentDB conventions (bigint IDENTITY,
                    binary(32) SHA-256 TokenHash, datetime2(0) UTC timestamps,
                    NO_ACTION FKs to auth.Users, named constraints, rowversion).

  IMPORTANT:
  - Non-destructive, additive-only script (guarded by OBJECT_ID checks).
  - Review carefully and execute manually via sqlcmd or SSMS when ready.
  - After executing, run `npx prisma db pull` and `npx prisma generate`.
===============================================================================
*/

SET NOCOUNT ON;
SET XACT_ABORT ON;
GO

BEGIN TRANSACTION;

IF OBJECT_ID(N'auth.EmailVerificationTokens', N'U') IS NULL
BEGIN
    CREATE TABLE [auth].[EmailVerificationTokens]
    (
        [EmailVerificationTokenId] BIGINT IDENTITY(1,1) NOT NULL,
        [UserId]                   BIGINT               NOT NULL,
        [Email]                    NVARCHAR(320)        NOT NULL,
        [TokenHash]                BINARY(32)           NOT NULL,
        [CreatedAt]                DATETIME2(0)         NOT NULL CONSTRAINT [DF_EmailVerificationTokens_CreatedAt] DEFAULT (sysutcdatetime()),
        [ExpiresAt]                DATETIME2(0)         NOT NULL,
        [VerifiedAt]               DATETIME2(0)         NULL,
        [RevokedAt]                DATETIME2(0)         NULL,
        [CreatedByIp]              VARCHAR(45)          NULL,
        [UserAgent]                NVARCHAR(500)        NULL,
        [RowVersion]               ROWVERSION           NOT NULL,

        CONSTRAINT [PK_EmailVerificationTokens] PRIMARY KEY CLUSTERED ([EmailVerificationTokenId] ASC),
        CONSTRAINT [UQ_EmailVerificationTokens_TokenHash] UNIQUE NONCLUSTERED ([TokenHash] ASC),
        CONSTRAINT [FK_EmailVerificationTokens_Users] FOREIGN KEY ([UserId])
            REFERENCES [auth].[Users] ([UserId])
            ON DELETE NO ACTION
            ON UPDATE NO ACTION,
        CONSTRAINT [CK_EmailVerificationTokens_Email] CHECK ([Email] = Trim([Email]) AND [Email] LIKE '%_@_%._%'),
        CONSTRAINT [CK_EmailVerificationTokens_Expiry] CHECK ([ExpiresAt] > [CreatedAt]),
        CONSTRAINT [CK_EmailVerificationTokens_VerifiedAt] CHECK ([VerifiedAt] IS NULL OR [VerifiedAt] >= [CreatedAt]),
        CONSTRAINT [CK_EmailVerificationTokens_RevokedAt] CHECK ([RevokedAt] IS NULL OR [RevokedAt] >= [CreatedAt]),
        CONSTRAINT [CK_EmailVerificationTokens_State] CHECK (NOT ([VerifiedAt] IS NOT NULL AND [RevokedAt] IS NOT NULL))
    );

    CREATE NONCLUSTERED INDEX [IX_EmailVerificationTokens_User]
        ON [auth].[EmailVerificationTokens] ([UserId] ASC, [ExpiresAt] DESC);
END;

IF OBJECT_ID(N'auth.PasswordResetTokens', N'U') IS NULL
BEGIN
    CREATE TABLE [auth].[PasswordResetTokens]
    (
        [PasswordResetTokenId] BIGINT IDENTITY(1,1) NOT NULL,
        [UserId]               BIGINT               NOT NULL,
        [TokenHash]            BINARY(32)           NOT NULL,
        [CreatedAt]            DATETIME2(0)         NOT NULL CONSTRAINT [DF_PasswordResetTokens_CreatedAt] DEFAULT (sysutcdatetime()),
        [ExpiresAt]            DATETIME2(0)         NOT NULL,
        [UsedAt]               DATETIME2(0)         NULL,
        [RevokedAt]            DATETIME2(0)         NULL,
        [RequestedByIp]        VARCHAR(45)          NULL,
        [UsedByIp]             VARCHAR(45)          NULL,
        [UserAgent]            NVARCHAR(500)        NULL,
        [RowVersion]           ROWVERSION           NOT NULL,

        CONSTRAINT [PK_PasswordResetTokens] PRIMARY KEY CLUSTERED ([PasswordResetTokenId] ASC),
        CONSTRAINT [UQ_PasswordResetTokens_TokenHash] UNIQUE NONCLUSTERED ([TokenHash] ASC),
        CONSTRAINT [FK_PasswordResetTokens_Users] FOREIGN KEY ([UserId])
            REFERENCES [auth].[Users] ([UserId])
            ON DELETE NO ACTION
            ON UPDATE NO ACTION,
        CONSTRAINT [CK_PasswordResetTokens_Expiry] CHECK ([ExpiresAt] > [CreatedAt]),
        CONSTRAINT [CK_PasswordResetTokens_UsedAt] CHECK ([UsedAt] IS NULL OR [UsedAt] >= [CreatedAt]),
        CONSTRAINT [CK_PasswordResetTokens_RevokedAt] CHECK ([RevokedAt] IS NULL OR [RevokedAt] >= [CreatedAt]),
        CONSTRAINT [CK_PasswordResetTokens_State] CHECK (NOT ([UsedAt] IS NOT NULL AND [RevokedAt] IS NOT NULL))
    );

    CREATE NONCLUSTERED INDEX [IX_PasswordResetTokens_User]
        ON [auth].[PasswordResetTokens] ([UserId] ASC, [ExpiresAt] DESC);
END;

COMMIT TRANSACTION;
GO
