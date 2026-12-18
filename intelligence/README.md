# AgriRent Intelligence Microservice (`intelligence/`)

Standalone read-only FastAPI microservice (port `8001`) providing deterministic, explainable agricultural equipment intelligence backed by `AgriRentDB` (`THEJAS\SQLEXPRESS`) via SQLAlchemy 2.x + `pyodbc`.

## Capabilities

- **Natural Language Query Parser (`POST /api/v1/search/parse`, `POST /api/v1/search`)**: Deterministic + structured parser converting natural language farmer queries into validated Pydantic `ParsedSearchFilters` (`crop`, `operation_keyword`, `category_slug`, `location`, `max_price_per_day`, `rental_days`) with zero LLM/raw SQL generation.
- **10-Step Explainable Recommendation Engine (`POST /api/v1/recommend`)**: Queries `agri.Crops`, `agri.CropOperations`, `agri.OperationEquipmentCategories`, `market.EquipmentCategories`, `market.Equipment`, `market.EquipmentAvailabilityBlocks`, `booking.Bookings`, `core.Addresses`, `core.Districts`, and `core.States` via parameterized SQLAlchemy queries. Strictly excludes equipment with availability blocks or overlapping `PENDING`/`CONFIRMED`/`ONGOING`/`DISPUTED` bookings from immediately bookable results, and returns human-readable `reasons[]` without fabricated confidence scores.
- **Deterministic Pricing Estimator (`POST /api/v1/pricing/estimate`)**: Computes `RentalPricePerDay * rental_days + SecurityDeposit + optional booking_charges + configured tax` using `Decimal` (`ROUND_HALF_UP`) without altering owner prices.
- **Regional Agricultural Context (`GET /api/v1/agriculture/context`)**: Grounded agronomic mechanization profiles for Karnataka (`KA`), Tamil Nadu (`TN`), and Kerala (`KL`) with explicit limitation and uncertainty disclosures when district-specific data is unavailable or outside curated regions.
- **Health Probes (`GET /api/v1/health`, `GET /api/v1/health/db`)**: Process liveness and live SQL Server `AgriRentDB` readiness verification.

## Local Setup

```powershell
cd intelligence
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
copy .env.example .env
uvicorn app.main:app --host 0.0.0.0 --port 8001 --reload
```

## Running Tests

```powershell
cd intelligence
.\.venv\Scripts\python.exe -m pytest tests -v
```
