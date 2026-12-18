from __future__ import annotations

from pydantic import AliasChoices, BaseModel, ConfigDict, Field


class IntelligenceQueryRequest(BaseModel):
    """Validated request body forwarded to the intelligence microservice."""

    model_config = ConfigDict(
        populate_by_name=True,
        str_strip_whitespace=True,
        extra="forbid",
    )

    query: str = Field(..., min_length=3, max_length=500)
    location: str | None = Field(default=None, max_length=120)
    crop: str | None = Field(default=None, max_length=120)
    budget_per_day: float | None = Field(
        default=None,
        gt=0,
        validation_alias=AliasChoices("budget_per_day", "budgetPerDay"),
    )
    rental_days: int | None = Field(
        default=None,
        ge=1,
        le=365,
        validation_alias=AliasChoices("rental_days", "rentalDays"),
    )
