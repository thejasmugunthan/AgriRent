from __future__ import annotations

from functools import lru_cache
from typing import Literal
from urllib.parse import quote_plus

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_DEV_JWT_SECRET_PLACEHOLDER = "dev-only-change-before-production-minimum-32-chars"


class Settings(BaseSettings):
    """Application settings loaded from environment variables / .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    APP_NAME: str = "AgriRent API"
    APP_VERSION: str = "1.0.0"
    ENVIRONMENT: Literal["development", "staging", "production", "test"] = "development"
    DEBUG: bool = False
    API_V1_PREFIX: str = "/api/v1"

    # CORS
    CORS_ORIGINS: str = "http://localhost:3000,http://localhost:4173,http://127.0.0.1:3000,http://127.0.0.1:4173"

    # Microsoft SQL Server (AgriRentDB)
    DB_DRIVER: str = "ODBC Driver 18 for SQL Server"
    DB_SERVER: str = r"THEJAS\SQLEXPRESS"
    DB_NAME: str = "AgriRentDB"
    DB_TRUSTED_CONNECTION: bool = True
    DB_USERNAME: str | None = None
    DB_PASSWORD: str | None = None
    DB_TRUST_SERVER_CERTIFICATE: bool = True
    DB_ENCRYPT: bool = False
    DB_POOL_SIZE: int = Field(default=10, ge=1, le=50)
    DB_MAX_OVERFLOW: int = Field(default=20, ge=0, le=100)
    DB_POOL_TIMEOUT: int = Field(default=30, ge=5, le=120)
    DB_POOL_RECYCLE: int = Field(default=1800, ge=60)
    DB_ECHO: bool = False
    # Use NullPool on AWS Lambda to avoid stale pooled connections across execution freezes
    DB_USE_NULL_POOL: bool = False

    # JWT / Auth (override via environment in staging/production)
    JWT_SECRET_KEY: str = _DEV_JWT_SECRET_PLACEHOLDER
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # Intelligence now runs in-process (no separate port 8001 service needed).
    # Kept optional/deprecated for backwards compatibility with older configs.
    INTELLIGENCE_SERVICE_URL: str | None = None
    INTELLIGENCE_TIMEOUT_SECONDS: float = 10.0

    @model_validator(mode="after")
    def _validate_production_secrets(self) -> Settings:
        if (
            self.ENVIRONMENT == "production"
            and self.JWT_SECRET_KEY == _DEV_JWT_SECRET_PLACEHOLDER
        ):
            raise ValueError(
                "JWT_SECRET_KEY must be overridden with a strong secret when ENVIRONMENT=production"
            )
        return self

    @property
    # Parse comma-separated CORS origins into a trimmed list.
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    # Build the ODBC connection string for SQL Server from settings.
    def build_odbc_connection_string(self) -> str:
        """Build a pyodbc connection string supporting Windows Auth (local) and SQL Auth (prod)."""
        parts = [
            f"DRIVER={{{self.DB_DRIVER}}}",
            f"SERVER={self.DB_SERVER}",
            f"DATABASE={self.DB_NAME}",
        ]
        if self.DB_TRUSTED_CONNECTION:
            parts.append("Trusted_Connection=yes")
        else:
            if not self.DB_USERNAME or not self.DB_PASSWORD:
                raise ValueError(
                    "DB_USERNAME and DB_PASSWORD are required when DB_TRUSTED_CONNECTION is false"
                )
            parts.append(f"UID={self.DB_USERNAME}")
            parts.append(f"PWD={self.DB_PASSWORD}")

        parts.append(f"Encrypt={'yes' if self.DB_ENCRYPT else 'no'}")
        if self.DB_TRUST_SERVER_CERTIFICATE:
            parts.append("TrustServerCertificate=yes")

        return ";".join(parts) + ";"

    @property
    # Build the SQLAlchemy pyodbc connection URL.
    def sqlalchemy_database_url(self) -> str:
        odbc_str = self.build_odbc_connection_string()
        return f"mssql+pyodbc:///?odbc_connect={quote_plus(odbc_str)}"


@lru_cache
# Return the cached application Settings instance.
def get_settings() -> Settings:
    return Settings()
