from __future__ import annotations

from functools import lru_cache
from typing import Literal
from urllib.parse import quote_plus

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables / .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    APP_NAME: str = "AgriRent Intelligence Service"
    APP_VERSION: str = "1.0.0"
    ENVIRONMENT: Literal["development", "staging", "production", "test"] = "development"
    DEBUG: bool = False
    HOST: str = "0.0.0.0"
    PORT: int = 8001
    API_V1_PREFIX: str = "/api/v1"

    # CORS
    CORS_ORIGINS: str = (
        "http://localhost:3000,http://localhost:4173,"
        "http://localhost:8000,http://127.0.0.1:8000"
    )

    # Read-only Microsoft SQL Server (AgriRentDB)
    DB_DRIVER: str = "ODBC Driver 18 for SQL Server"
    DB_SERVER: str = r"THEJAS\SQLEXPRESS"
    DB_NAME: str = "AgriRentDB"
    DB_TRUSTED_CONNECTION: bool = True
    DB_USERNAME: str | None = None
    DB_PASSWORD: str | None = None
    DB_TRUST_SERVER_CERTIFICATE: bool = True
    DB_ENCRYPT: bool = False
    DB_READ_ONLY: bool = True
    DB_POOL_SIZE: int = Field(default=10, ge=1, le=50)
    DB_MAX_OVERFLOW: int = Field(default=20, ge=0, le=100)
    DB_POOL_TIMEOUT: int = Field(default=30, ge=5, le=120)
    DB_POOL_RECYCLE: int = Field(default=1800, ge=60)
    DB_ECHO: bool = False

    # Deterministic pricing policy
    CURRENCY_CODE: str = "INR"
    PRICING_SERVICE_FEE_BPS: int = Field(default=0, ge=0, le=5000)
    PRICING_GST_BPS: int = Field(default=1800, ge=0, le=5000)

    # Recommendation & search defaults
    DEFAULT_SEARCH_RADIUS_KM: float = Field(default=100.0, gt=0.0, le=1000.0)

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

        if self.DB_READ_ONLY:
            parts.append("ApplicationIntent=ReadOnly")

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
