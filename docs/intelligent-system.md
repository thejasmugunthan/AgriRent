# AgriRent Intelligent System Architecture (FastAPI + SQLAlchemy 2.x)

> **Status:** Target Implementation Specification  
> **Service Topology:** Dedicated **`intelligence/`** FastAPI microservice (`:8001`, `intelligence/.venv`) reading `AgriRentDB` **read-only** via SQLAlchemy 2.x + `pyodbc`, invoked internally by **`backend/`** (`:8000`, `backend/.venv`) over `httpx`  
> **External Integrations:** OpenWeatherMap API (server-side), Google Gemini API (server-side structured JSON & tool calling), Multilingual Voice STT/TTS adapters (`kn`, `ta`, `ml`, `en`)  
> **Retired Legacy Artifacts:** `agrirent_ml/`, `frontend/back/`, `backend/controllers/priceController.js`, `backend/models/Prediction.js`, `frontend/src/api/cropLogic.js`, `frontend/src/api/weatherApi.js`

---

## 1. Architectural Principles & Legacy Retirement

### 1.1 Hard Invariants

1. **Explainability Over Black-Box Prediction:** Equipment recommendations and rental cost calculations must be deterministic, inspectable, and grounded in `AgriRentDB` records and documented agronomic/pricing rules. Conventional ML price and demand prediction models are retired.
2. **No Fabricated Confidence or Hidden Price Overrides:** Never emit synthetic confidence labels (`"High"` / `"Medium"` / `"Low"` derived from static seasonal multipliers) and never silently alter an equipment owner's `market.Equipment.RentalPricePerDay`.
3. **Database & Availability Truthfulness:** Never recommend `DRAFT`, `PENDING_APPROVAL`, `REJECTED`, `SUSPENDED`, `UNAVAILABLE`, `ARCHIVED`, or unverified (`IsVerified = 0`) equipment as bookable, and never represent equipment with overlapping `booking.Bookings` or `market.EquipmentAvailabilityBlocks` as open for those dates.
4. **Epistemic Transparency:** Every intelligence response must distinguish **verified database facts**, **attributed external data** (e.g., OpenWeatherMap with `source` and timestamps), **regional rule-based guidance**, and **missing or uncertain local knowledge**.
5. **Server-Side Isolation & Zero LLM-Generated SQL:** All external API keys (`OPENWEATHER_API_KEY`, `GEMINI_API_KEY`, voice provider keys) remain strictly server-side via `pydantic-settings`. LLMs never generate SQL strings and never bypass Pydantic v2 validation, RBAC, or ownership checks.
6. **Honest Unconfigured / Degraded Adapters:** When external provider keys are absent in local development or an upstream API times out, adapters must surface explicit `UNCONFIGURED` / `UNAVAILABLE` / `KEYWORD_FALLBACK` status metadata rather than fabricating mock temperatures or fake AI claims disguised as live output.

### 1.2 Retirement of Legacy ML & Prototype Scripts

The following legacy files are retired and replaced by the dedicated **`intelligence/`** FastAPI service (`:8001`) and `backend/` gateway/adapter modules (`:8000`):

| Legacy Artifact | Observed Prototype Behavior | Replacement in `intelligence/` & `backend/` |
| :--- | :--- | :--- |
| `agrirent_ml/api.py`, `train_price_model.py`, `train_demand_model.py`, `services/*`, `ml/*.joblib`, `retrain/*` | Hardcoded multipliers (`base = 450`, `demand = 1.25`) with fabricated `"High"`/`"Medium"`/`"Low"` confidence labels and Random Forest models trained on synthetic features (`water_scarcity_index`, `road_quality_index`). | **`intelligence/`** (`:8001`): `engines/pricing.py` (deterministic pricing) & `engines/recommendation.py` (10-step explainable recommender). |
| `frontend/back/` (`api.py`, `predict.py`, `smart_predict.py`, `train.py`, `seasonal_demand.py`, `demand_stats.py`, `pincode.py`, `weather.py`, `data/rentals_raw_150k*.csv`) | Duplicate FastAPI service referencing missing `.pkl` models (`xgb.pkl`, `lgbm.pkl`, `cat.pkl`) trained on 150k synthetic rows, unverified `dailyfuelpriceindia.com` scraping, and hardcoded weather/machine defaults. | Retired completely; replaced by **`intelligence/`** engines backed by read-only `AgriRentDB` and server-side OpenWeatherMap calls in `backend/`. |
| `backend/controllers/priceController.js`, `backend/models/Prediction.js` | Legacy Express + Mongoose controller forwarding requests to `ML_SERVICE_URL` (`127.0.0.1:5001/predict`) with `marketTrend` overrides. | Retired with Express parity migration; replaced by `intelligence/app/engines/pricing.py` deterministic cost breakdown. |
| `frontend/src/api/cropLogic.js` | Hardcodes 6 generic crops and static `demandMultiplier` values (`0.95`–`1.20`) in browser JavaScript. | Replaced by `intelligence/app/engines/agri_context.py` & `recommendation.py` querying `agri.Crops`, `agri.CropOperations`, `agri.OperationEquipmentCategories`. |
| `frontend/src/api/weatherApi.js` | Calls OpenWeatherMap from the browser with `REACT_APP_OPENWEATHER_KEY` and silently returns fake `28°C / Clear` weather on error. | Replaced by **Module 4** server-side OpenWeatherMap adapter in `backend/` with source/timestamp attribution. |

### 1.3 Three-Folder Intelligence Service & Gateway Layout

```text
intelligence/                       # Dedicated FastAPI intelligence microservice (:8001, intelligence/.venv)
├── app/
│   ├── main.py                     # FastAPI app (:8001), /api/v1 router, X-Request-Id middleware
│   ├── core/
│   │   ├── config.py               # pydantic-settings (read-only AgriRentDB ODBC, pricing bps)
│   │   ├── database.py             # SQLAlchemy 2.x + pyodbc read-only engine & session
│   │   ├── exceptions.py           # Normalized validation & error responses
│   │   └── logging.py              # Structured JSON logging
│   ├── engines/
│   │   ├── nl_parser.py            # Deterministic + structured NL query -> ParsedSearchFilters
│   │   ├── pricing.py              # Pure Decimal rental cost breakdown (shared formula)
│   │   ├── agri_context.py         # KA/TN/KL regional context & uncertainty disclosures
│   │   └── recommendation.py       # 10-step explainable recommender querying live AgriRentDB
│   └── api/v1/endpoints/
│       ├── health.py               # GET /api/v1/health & GET /api/v1/health/db
│       ├── recommend.py            # POST /api/v1/recommend
│       ├── search.py               # POST /api/v1/search/parse & POST /api/v1/search
│       ├── pricing.py              # POST /api/v1/pricing/estimate
│       └── agriculture.py          # GET /api/v1/agriculture/context
└── tests/                          # test_health.py & test_engines.py

backend/app/                        # Core FastAPI gateway (:8000, backend/.venv) calling intelligence/ via httpx
├── core/
│   ├── config.py                   # pydantic-settings (INTELLIGENCE_SERVICE_URL=http://127.0.0.1:8001, API keys)
│   └── pricing.py                  # Shared Decimal rental cost helper for bookings parity
├── adapters/
│   ├── weather.py                  # WeatherAdapter Protocol (OpenWeatherMap + Unconfigured fallback)
│   ├── llm.py                      # LlmAdapter Protocol (Google Gemini + Deterministic fallback)
│   └── voice.py                    # VoiceAdapter Protocol (Sarvam/Google Cloud STT/TTS + fallback metadata)
├── modules/
│   ├── intelligence/               # /api/v1/intelligence/{search,recommendations,price-breakdown,nl-search} -> httpx(:8001)
│   ├── agriculture/                # /api/v1/agriculture/* -> agri.* & intelligence/ context
│   ├── weather/                    # Module 4 (Weather Telemetry & Rule-Based Scheduling Advisory)
│   ├── assistant/                  # Module 6 (Server-side LLM Tool-Calling Assistant)
│   └── voice/                      # Module 7 (Multilingual Voice STT/TTS & Turn Pipeline)
```

---

## 2. Module 1: Equipment Recommendation Engine

### 2.1 Grounded `AgriRentDB` Tables

The recommendation engine joins live, verified tables in `AgriRentDB` via SQLAlchemy 2.x (`select(...)` statements, never raw unparameterized strings):

| Table | Key Columns Used | Role in Pipeline |
| :--- | :--- | :--- |
| `agri.Crops` | `CropId`, `CropName`, `ScientificName`, `CropType`, `IsActive` | 17 seeded crops (`Paddy (Rice)`, `Wheat`, `Maize`, `Sorghum (Jowar)`, `Pearl Millet (Bajra)`, `Chickpea (Chana)`, `Pigeon Pea (Tur)`, `Soybean`, `Groundnut`, `Mustard`, `Sugarcane`, `Cotton`, `Potato`, `Onion`, `Tomato`, `Mango`, `Grapes`). |
| `agri.CropOperations` | `CropOperationId`, `CropId`, `OperationName`, `OperationCode`, `SequenceOrder`, `IsActive` | 138 seeded crop operations ordered by agronomic stage (`SequenceOrder >= 1`). |
| `agri.OperationEquipmentCategories` | `OperationEquipmentCategoryId`, `CropOperationId`, `CategoryId`, `IsRecommended`, `Priority` | 341 mappings linking operations to equipment categories (`Priority >= 1`, `1` = highest priority). |
| `market.EquipmentCategories` | `CategoryId`, `ParentCategoryId`, `CategoryName`, `CategorySlug`, `IsActive` | 17 categories (13 top-level + 4 sub-categories under `Tractors` and `Harvesters`). |
| `market.Equipment` | `EquipmentId`, `OwnerId`, `CategoryId`, `AddressId`, `EquipmentName`, `Condition`, `RentalPricePerDay`, `SecurityDeposit`, `MinimumRentalDays`, `MaximumRentalDays`, `Status`, `IsVerified` | Owner machinery listings with status, verification gate, duration limits, and pricing. |
| `market.EquipmentAvailabilityBlocks` | `AvailabilityBlockId`, `EquipmentId`, `StartAt`, `EndAt`, `BlockType` | Explicit unavailability windows (`BOOKING`, `OWNER_BLOCK`, `MAINTENANCE`, `OTHER`). |
| `booking.Bookings` | `BookingId`, `EquipmentId`, `StartAt`, `EndAt`, `Status` | Active/held reservations (`PENDING`, `CONFIRMED`, `ONGOING`, `DISPUTED`) that block overlapping dates. |
| `core.Addresses`, `core.Districts`, `core.States` | `AddressId`, `DistrictId`, `StateId`, `PostalCode`, `Latitude`, `Longitude` | Location matching and optional Haversine proximity calculation. |
| `engagement.Reviews` | `EquipmentId`, `Rating` (`1..5`) | Historical verified renter rating summary (`AVG(Rating)`, `COUNT(*)`). |

### 2.2 10-Step Explainable Ranking Pipeline

**Endpoint:** `POST /api/v1/intelligence/recommendations`

```mermaid
flowchart TD
    S1["Step 1: Pydantic v2 Validation & Date Normalization"] --> S2["Step 2: Crop & Operation Resolution (agri.Crops, agri.CropOperations)"]
    S2 --> S3["Step 3: Category Mapping & Hierarchy Expansion (agri.OperationEquipmentCategories, market.EquipmentCategories)"]
    S3 --> S4["Step 4: Listing Eligibility Gate (Status='PUBLISHED', IsVerified=1)"]
    S4 --> S5["Step 5: Duration Bounds Check (MinimumRentalDays..MaximumRentalDays)"]
    S5 --> S6["Step 6: Availability Conflict Filter (Bookings + EquipmentAvailabilityBlocks)"]
    S6 --> S7["Step 7: Location & Haversine Proximity Resolution (core.Addresses/Districts/States)"]
    S7 --> S8["Step 8: Budget & Deterministic Cost Alignment"]
    S8 --> S9["Step 9: 100-Point Deterministic Ranking & Tie-Breaking"]
    S9 --> S10["Step 10: Explainable Response (reasons[], scoreBreakdown, unavailableAlternatives[])"]
```

1. **Step 1 — Input Validation & Duration Derivation:**
   - Validate request with Pydantic v2 (`endAt > startAt` when dates are supplied; `maxDailyBudget > 0`; valid `stateCode`, `districtId`, or 6-digit `postalCode`).
   - Derive `rentalDays = math.ceil((endAt - startAt).total_seconds() / 86400)` (minimum `1`). If dates are omitted, set `availabilityStatus = "DATES_NOT_SPECIFIED"` and `bookable = False` rather than asserting availability.
2. **Step 2 — Crop & Operation Resolution:**
   - Resolve `cropId` (or case-insensitive match on `agri.Crops.CropName` where `IsActive = 1`).
   - Resolve `cropOperationId` / `operationCode`, or retrieve active operations for the crop ordered by `SequenceOrder ASC`.
   - If the crop is not among the 17 seeded `agri.Crops`, return an explicit `unsupportedCrop` notice in `limitations[]` and allow category-direct search without fabricating crop-operation mappings.
3. **Step 3 — Category Mapping & Hierarchy Expansion:**
   - Fetch matching `agri.OperationEquipmentCategories` retaining `IsRecommended` and `Priority`.
   - Expand parent categories via `market.EquipmentCategories.ParentCategoryId` (for example, `Tractors` expands to `Mini & Orchard Tractors` and `Heavy Duty 4WD Tractors`; `Harvesters` expands to `Combine Harvesters` and `Sugarcane Harvesters`), marking child matches as secondary expansions so direct matches rank ahead of indirect expansions.
4. **Step 4 — Listing Eligibility Gate:**
   - Filter `market.Equipment` strictly to `Status == "PUBLISHED"` and `IsVerified == True`, joined with active `market.EquipmentCategories` (`IsActive = 1`) and active `core.Addresses` (`IsActive = 1`).
   - Equipment in `DRAFT`, `PENDING_APPROVAL`, `REJECTED`, `SUSPENDED`, `UNAVAILABLE`, or `ARCHIVED` is excluded.
5. **Step 5 — Rental Duration Constraint Check:**
   - When `rentalDays` is known, verify `MinimumRentalDays <= rentalDays` and `(MaximumRentalDays IS NULL OR rentalDays <= MaximumRentalDays)`. Out-of-bounds listings are excluded from primary results.
6. **Step 6 — Real-Time Availability Verification (Hard Safety Invariant):**
   - When `[startAt, endAt)` is supplied, check date overlap (`existing.StartAt < requested.end_at AND existing.EndAt > requested.start_at`) against:
     - `market.EquipmentAvailabilityBlocks` (`BOOKING`, `OWNER_BLOCK`, `MAINTENANCE`, `OTHER`)
     - `booking.Bookings` where `Status IN ('PENDING', 'CONFIRMED', 'ONGOING', 'DISPUTED')`
   - **Hard Rule:** Any listing with an overlap is **excluded** from `recommendations[]`. If `includeUnavailableAlternatives=True`, it may be returned separately in `unavailableAlternatives[]` with `availabilityStatus = "UNAVAILABLE_FOR_DATES"` and `bookable = False`.
7. **Step 7 — Geographic Location & Proximity Resolution:**
   - Join `core.Addresses` -> `core.Districts` -> `core.States` and classify tier: `SAME_POSTAL_CODE`, `SAME_DISTRICT`, `SAME_STATE`, or `OUT_OF_STATE`.
   - Compute Haversine `distanceKm` when both farmer coordinates and equipment `Latitude`/`Longitude` are present; otherwise return `distanceKm: null` and rank by administrative match tier.
8. **Step 8 — Budget & Deterministic Cost Alignment:**
   - Compare `market.Equipment.RentalPricePerDay` against `maxDailyBudget` (and deterministic subtotal/total from Module 2 against `maxTotalBudget`). Over-budget listings are filtered out (or returned separately in `overBudgetAlternatives[]` if requested).
9. **Step 9 — Deterministic Multi-Factor Ranking (100-Point Rubric):**
   - **Agronomic Operation Priority (0–40 pts):** `IsRecommended = 1` + inverse `Priority` rank from `agri.OperationEquipmentCategories` (direct category match outranks parent/child expansion).
   - **Geographic Proximity (0–30 pts):** Tier base + linear distance decay within configured search radius (e.g., 100 km) when coordinates exist.
   - **Budget Fit (0–15 pts):** Lower `RentalPricePerDay` relative to `maxDailyBudget` (or category peer range when no budget is passed).
   - **Verified Rating & Condition (0–15 pts):** Mean rating from `engagement.Reviews` (full weight only when `reviewCount >= 3`; `0` reviews yields a neutral baseline without penalty or fake boost) + `Condition` (`NEW` > `EXCELLENT` > `GOOD` > `FAIR`).
   - **Deterministic Tie-Breaking:** `(deterministicScore DESC, operationPriority ASC, distanceKm ASC NULLS LAST, rentalPricePerDay ASC, equipmentId ASC)`.
10. **Step 10 — Explainable Response & Honest Empty States:**
    - Every recommended item returns `bookable`, `availabilityStatus`, `pricingSummary`, `locationSummary`, `scoreBreakdown` (explicitly labeled as a deterministic ranking score, **never** a confidence percentage), and human-readable `reasons[]`.
    - When zero listings match in the district/window, return `recommendations: []` with actionable `limitations[]` (e.g., `"No published verified rotavators available in Mandya for 2026-07-10 to 2026-07-13"`).

---

## 3. Module 2: Rental Cost Intelligence

### 3.1 Owner Rate Sovereignty & Precision Arithmetic

- **Owner Rate Sovereignty:** `market.Equipment.RentalPricePerDay` and `market.Equipment.SecurityDeposit` are set exclusively by the verified equipment owner. The platform never applies ML surge pricing or hidden rate multipliers.
- **Single Pure Calculator:** `intelligence/app/engines/pricing.py` (and shared Decimal calculator in `backend/app/core/pricing.py`) exposes deterministic rental cost breakdown using Python `decimal.Decimal` (`ROUND_HALF_UP` to `0.01`) matching SQL Server `decimal(18,2)`. Both `POST /api/v1/intelligence/price-breakdown` (via `intelligence/` `POST /api/v1/pricing/estimate`) and `POST /api/v1/bookings` apply this exact formula so preview quotes reconcile bit-for-bit with persisted `booking.Bookings` and `booking.BookingCharges` rows.

### 3.2 Deterministic Cost Formula & `booking.BookingCharges` Mapping

Given an active `market.Equipment` record (`Status = 'PUBLISHED'`, `IsVerified = 1`) and validated booking parameters (`start_at`, `end_at`, `fulfillment_mode`, optional `discount_code`):

| Line Item | `booking.BookingCharges.ChargeType` | Calculation Rule | `IsRefundable` | `AgriRentDB` Target |
| :--- | :--- | :--- | :--- | :--- |
| **Base Rental** | `RENTAL` | `rental_days * Equipment.RentalPricePerDay` (`rental_days = ceil((end_at - start_at) / 86400s)`, `>= MinimumRentalDays`, `<= MaximumRentalDays`) | `False` (`0`) | `Bookings.SubTotal` + `BookingCharges` row |
| **Security Deposit** | `SECURITY_DEPOSIT` | `Equipment.SecurityDeposit` (`>= 0`) | `True` (`1`) | `Bookings.SecurityDeposit` + `BookingCharges` row |
| **Fulfillment** | `DELIVERY` / `PICKUP` | Applied only when farmer selects owner delivery/pickup instead of self-pickup, from disclosed flat/distance schedule | `False` (`0`) | `BookingCharges` row |
| **Platform Service Fee** | `SERVICE_FEE` | `round2(rental_subtotal * settings.PRICING_SERVICE_FEE_BPS / 10000)` (explicitly itemized; `0.00` if `0` bps) | `False` (`0`) | `BookingCharges` row |
| **Configured Tax (GST)** | `TAX` | `round2(taxable_base * settings.PRICING_GST_BPS / 10000)` from `pydantic-settings` validated GST config (never hardcoded guesses or LLM values) | `False` (`0`) | `BookingCharges` row |
| **Verified Discount** | `DISCOUNT` | `>= 0.00`, validated rule only, capped so `SubTotal` and `TotalAmount` remain `>= 0.00` per `CK_Bookings_Amounts` and `CK_BookingCharges_Amount` | `False` (`0`) | `BookingCharges` row |

- **Total Payable (`booking.Bookings.TotalAmount`):**
  ```text
  total_payable_now = rental_subtotal + delivery_fee + pickup_fee + service_fee + tax_amount - discount_amount + security_deposit
  net_rental_cost   = total_payable_now - security_deposit
  ```
- **Post-Booking Adjustments:** `booking.BookingCharges` also supports `LATE_FEE`, `DAMAGE_FEE`, and `OTHER` (`CK_BookingCharges_Type`) when settled during return inspection or dispute resolution.
- **Immutability Audit:** Persisting itemized `booking.BookingCharges` rows at booking creation guarantees historical bookings remain auditable even if configured tax rates or service fee basis points change later.

### 3.3 Descriptive Market Benchmark (Owner Guidance Only)

**Endpoint:** `GET /api/v1/intelligence/market-benchmark`

Replaces the retired ML price predictor for owners setting their listing price:
- Queries `market.Equipment` (`CategoryId`, `Status = 'PUBLISHED'`, `IsVerified = 1`) in the owner's `DistrictId` (falling back to `StateId` if sample size `n < 5`).
- Returns descriptive statistics (`minDailyRate`, `medianDailyRate`, `maxDailyRate`, `sampleSize`, `geographicScope`: `"DISTRICT" | "STATE" | "INSUFFICIENT_DATA"`).
- When `n < 3`, explicitly sets `insufficientData: true` and `medianDailyRate: null` rather than fabricating a benchmark.

---

## 4. Module 3: Agricultural Context Engine (KA / TN / KL)

### 4.1 Grounded Regional Coverage

**Endpoints:**
- `GET /api/v1/agriculture/crops`
- `GET /api/v1/agriculture/crops/{crop_id}/operations`
- `GET /api/v1/agriculture/regions/{state_code}/context`

The engine combines live read-only `AgriRentDB` queries (`agri.Crops`, `agri.CropOperations`, `agri.OperationEquipmentCategories`, `core.States`, `core.Districts`) with a version-controlled Python regional knowledge registry (`intelligence/app/engines/agri_context.py`, exposed via `GET /api/v1/agriculture/context` and proxied by `backend/app/modules/agriculture/`) for **Karnataka (`KA`)**, **Tamil Nadu (`TN`)**, and **Kerala (`KL`)**:

| State | `StateCode` | Seeded `core.Districts` in `AgriRentDB` | Actual Administrative Districts | Regional Seasons & Mechanization Profile |
| :--- | :---: | :---: | :---: | :--- |
| **Karnataka** | `KA` | **13** (`Ballari`, `Belagavi`, `Bengaluru Rural`, `Bengaluru Urban`, `Dharwad`, `Hassan`, `Kalaburagi`, `Mandya`, `Mysuru`, `Raichur`, `Shivamogga`, `Tumakuru`, `Vijayapura`) | 31 | **Mungaru / Kharif** (Jun–Sep), **Hingaru / Rabi** (Oct–Feb), **Summer / Zaid** (Mar–May); wetland puddlers & harvesters in Cauvery/Tungabhadra belts (Mandya, Mysuru, Raichur, Ballari); mini/orchard tractors & air-blast sprayers in Vijayapura/Bengaluru horticulture belts. |
| **Tamil Nadu** | `TN` | **10** (`Chennai`, `Coimbatore`, `Erode`, `Kancheepuram`, `Madurai`, `Salem`, `Thanjavur`, `Tiruchirappalli`, `Tirunelveli`, `Vellore`) | 38 | **Kuruvai** (Jun–Sep), **Samba / Thaladi** (Aug–Jan), **Navarai / Kodai** (Dec–May); Cauvery delta paddy transplanters, combine harvesters, and balers (Thanjavur, Tiruchirappalli); sugarcane harvesters & heavy tillage in Erode/Salem/Vellore. |
| **Kerala** | `KL` | **9** (`Alappuzha`, `Ernakulam`, `Idukki`, `Kannur`, `Kozhikode`, `Palakkad`, `Thiruvananthapuram`, `Thrissur`, `Wayanad`) | 14 | **Virippu** (Apr/May–Sep), **Mundakan** (Sep/Oct–Jan/Feb), **Puncha** (Dec/Jan–Mar/Apr); compact/mini tractors, power-tillers, and lightweight paddy equipment in Kuttanad/Kole wetlands (Alappuzha, Thrissur, Palakkad) vs. high-slope constraints in Idukki/Wayanad. |

### 4.2 Explicit Uncertainty & Limitation Handling

Every agricultural context payload includes `coverageStatus` and `limitations[]`. The service **must explicitly disclose uncertainty** whenever:

1. **Unseeded District (`coverageStatus = "STATE_LEVEL_FALLBACK"`):** The user selects a district in KA, TN, or KL outside the 32 seeded KA/TN/KL rows in `core.Districts`. State-level seasonal guidance is returned with an explicit notice that district-specific calibration is unavailable.
2. **Unsupported State (`coverageStatus = "OUTSIDE_REGIONAL_CURATION"`):** Requests for any of the remaining 33 `core.States` still return `agri.*` crop operations and categories, while explicitly disclosing that localized seasonal calendars are curated only for `KA`, `TN`, and `KL`.
3. **Unmodeled Crop:** Crops common in South India that are **not** in the 17 seeded `agri.Crops` (such as Coconut, Arecanut, Coffee, Cardamom, Black Pepper, Rubber, Banana, or Ragi) trigger an explicit statement: `"Crop calendar and operation taxonomy for <crop> are not currently seeded in AgriRentDB; browse general equipment categories instead."`
4. **Agronomic Scope Boundary:** Every response includes a standard disclaimer clarifying that AgriRent provides **mechanization guidance only**—not soil-lab fertilizer schedules, pesticide dosage prescriptions, or local irrigation guarantees—and advises consulting the district Krishi Vigyan Kendra (KVK) or State Agriculture Department.

---

## 5. Module 4: Weather Intelligence

### 5.1 Server-Side `WeatherAdapter` Architecture

**Endpoints:**
- `GET /api/v1/weather/current`
- `GET /api/v1/weather/forecast`
- `GET /api/v1/weather/advisory`

All weather calls execute server-side in `backend/app/adapters/weather.py` using `httpx.AsyncClient` against OpenWeatherMap (`Current Weather /data/2.5/weather` and `5-Day/3-Hour Forecast /data/2.5/forecast`), resolving coordinates from `core.Addresses` (`Latitude`, `Longitude`), district centroids, or cached geocoding.

### 5.2 Attribution, Caching & Honest Failure Handling

Every weather response enforces mandatory attribution and freshness fields:

| Field | Type / Values | Purpose |
| :--- | :--- | :--- |
| `status` | `"OK" \| "UNCONFIGURED" \| "UNAVAILABLE"` | Truthfully reports whether `OPENWEATHER_API_KEY` is configured and reachable. |
| `source` | `"OpenWeatherMap"` (or `null` when unavailable) | Explicit third-party data source attribution. |
| `observedAt` | ISO-8601 UTC string (from OWM `dt`) | Upstream meteorological observation timestamp. |
| `fetchedAt` | ISO-8601 UTC string | Exact server retrieval timestamp. |
| `cacheHit` / `stale` | `bool` / `bool` | Indicates TTL cache reuse (e.g., 15–30 min current, 60 min forecast, 24h geocode). |
| `locationResolvedBy` | `"EQUIPMENT_ADDRESS" \| "DISTRICT_CENTROID" \| "POSTAL_GEOCODE"` | Explains how coordinates were resolved. |

- **No Fake Telemetry:** If `OPENWEATHER_API_KEY` is unset (`UNCONFIGURED`) or OpenWeatherMap fails/times out (`UNAVAILABLE`), return `weather: null` (or `503 Service Unavailable` on strict telemetry routes)—**never** fabricate fallback numbers such as `28°C / Clear`.

### 5.3 Rule-Based Equipment Scheduling Advisory

`GET /api/v1/weather/advisory` evaluates OpenWeatherMap telemetry against deterministic thresholds:

| Equipment / Operation Group | Telemetry Trigger | Advisory Message |
| :--- | :--- | :--- |
| **Sprayers** | `windSpeedKmh > 15` or `rainfallMm3h >= 1.0` | High wind or forecasted rainfall may cause spray drift or wash-off; consider rescheduling. |
| **Harvesters / Threshers / Balers** | `rainfallMm3h >= 2.5` or `humidityPct >= 88` | Forecasted rain or high humidity may wet grain/crop residue and delay combine harvesting or baling. |
| **Dry Land Prep (Ploughs / Cultivators)** | `rainfallMm3h >= 10.0` | Heavy rainfall may cause waterlogging and wheel slip for dry tillage (excluding wet paddy puddling). |
| **Irrigation Pumps** | `rainfallMm3h >= 5.0` | Significant rainfall forecast; verify field moisture before booking supplemental pumping. |

Mandatory disclaimer included on every advisory response: `"Scheduling guidance is rule-based using third-party OpenWeatherMap forecasts. AgriRent does not generate independent meteorological predictions."`

---

## 6. Module 5: Natural Language Search

### 6.1 Pipeline: LLM Query -> Pydantic Validation -> Parameterized SQLAlchemy

**Endpoints:** `POST /api/v1/intelligence/search` (frontend unified search -> `intelligence/` `:8001` `POST /api/v1/search`) and `POST /api/v1/intelligence/nl-search` (`intelligence/` `:8001` `POST /api/v1/search/parse`)

```mermaid
flowchart LR
    Q["Farmer Query (<= 500 chars)"] --> G["Pre-sanitization & Rate Limit"]
    G --> L["Google Gemini API (Structured JSON Output)"]
    L --> P["Pydantic v2 Validation (NlSearchFilters, extra='forbid')"]
    P --> R["Deterministic DB Entity Resolution (CropId, CategoryId, DistrictId)"]
    R --> S["Parameterized SQLAlchemy 2.x Query + Availability Check"]
    S --> O["Matched Equipment + appliedFilters[] + unmappedTerms[]"]
    L -.->|"Unconfigured / Error / Validation Failure"| F["Deterministic Keyword Fallback (KEYWORD_FALLBACK)"]
    F --> S
```

1. **Strict Pydantic v2 Extraction Contract (`NlSearchFilters`):**
   - Configured with `model_config = ConfigDict(extra="forbid")`.
   - Typed fields only: `crop_name: str | None`, `operation_keyword: str | None`, `category_slug_or_keyword: str | None`, `state_code: Literal["KA", "TN", "KL"] | None`, `district_name: str | None`, `postal_code: Annotated[str, Field(pattern=r"^\d{6}$")] | None`, `start_date_iso: date | None`, `end_date_iso: date | None`, `duration_days: int | None` (`1..90`), `max_price_per_day: Decimal | None` (`> 0`, `<= 100000`), `condition: Literal["NEW", "EXCELLENT", "GOOD", "FAIR"] | None`, `sort_by: Literal["RELEVANCE", "PRICE_ASC", "PRICE_DESC", "RATING_DESC"]`, `unmapped_terms: list[str]`.
2. **Never LLM-Generated SQL:**
   - The LLM **never** emits SQL fragments, table names, or `WHERE` clauses.
   - Resolved IDs (`CategoryId`, `DistrictId`, `StateId`) and validated scalars feed exclusively into SQLAlchemy 2.x parameterized queries (`select(Equipment).where(Equipment.Status == "PUBLISHED", Equipment.IsVerified.is_(True), ...)`), ensuring SQL injection via natural language prompts is impossible.
3. **Relative Date Grounding & Editable Chips:**
   - The Gemini system prompt receives the server's current `Asia/Kolkata` (`IST`) date so phrases like `"next Friday"` resolve deterministically.
   - The response returns `appliedFilters` and `unmappedTerms` so the frontend displays editable filter chips for user confirmation.
4. **Deterministic Fallback (`searchMode = "KEYWORD_FALLBACK"`):**
   - If `GEMINI_API_KEY` is unconfigured, Gemini times out, or Pydantic rejects the LLM output, the service falls back to deterministic token matching against `agri.Crops`, `market.EquipmentCategories`, `core.Districts`, and `market.Equipment` (`EquipmentName`, `Description`) via parameterized `ILIKE`/`LIKE` queries.

---

## 7. Module 6: AgriRent Assistant

### 7.1 Server-Side Tool-Calling Orchestration

**Endpoints:**
- `POST /api/v1/assistant/chat`
- `GET /api/v1/assistant/sessions/{session_id}`
- `DELETE /api/v1/assistant/sessions/{session_id}`

The AgriRent Assistant uses server-side Google Gemini function/tool calling (`LlmAdapter`) over validated FastAPI domain services:

1. **Authenticate First:** FastAPI `get_current_user` (or optional guest context for public catalog questions) extracts `UserId` and `Roles` from the verified JWT. The LLM can never set or override `user_id` or role claims.
2. **Bounded Tool Loop:** Capped at a maximum of **4 tool-execution rounds** per user message to prevent runaway loops and latency spikes.
3. **Pydantic v2 Tool Argument Validation:** Every tool call emitted by Gemini is parsed into an explicit Pydantic v2 `BaseModel` (`extra="forbid"`) before calling the backend service. Invalid tool arguments return a structured validation error to the model or abort cleanly.

### 7.2 Approved Tool Catalog & Provenance Tags

| Tool Name | Backend Service Called | Auth / Scope Guardrail | Provenance Tag |
| :--- | :--- | :--- | :--- |
| `search_available_equipment` | Module 1 / Equipment search | Public read (`Status = 'PUBLISHED'`, `IsVerified = 1` only) | `DATABASE_FACT` |
| `get_rental_price_breakdown` | Module 2 deterministic calculator | Public read (`EquipmentId` + dates) | `DATABASE_FACT` |
| `get_crop_operations_and_categories` | Module 3 `agri.*` service | Public read (`agri.Crops`, `CropOperations`, `OperationEquipmentCategories`) | `DATABASE_FACT` |
| `get_regional_agri_context` | Module 3 KA/TN/KL service | Public read (always includes `limitations[]`) | `REGIONAL_GUIDANCE` |
| `get_weather_advisory` | Module 4 `WeatherAdapter` | Public read (always includes `source` + timestamps) | `EXTERNAL_WEATHER` |
| `get_my_bookings_summary` | Bookings service | **Requires authenticated user**; server injects `current_user.user_id` | `DATABASE_FACT` |
| `get_owner_equipment_summary` | Equipment service | **Requires `EquipmentOwner` role**; server injects `current_user.user_id` | `DATABASE_FACT` |

### 7.3 Safety & Epistemic Controls

- **Read/Advisory-Only:** The assistant may surface booking deep-links or pre-filled quote summaries, but **never** writes directly to `booking.Bookings` or triggers `billing.PaymentOrders` without explicit user submission in the checkout flow.
- **Prompt Injection Defense:** Equipment descriptions and user reviews passed into tool outputs are delimited as untrusted data; system prompts instruct the model to ignore imperative instructions embedded in DB text fields.
- **Zero PII/Secret Leakage:** `PasswordHash`, `TokenHash`, user emails/phone numbers of other users, and `core.AuditLogs` are never accessible to assistant tools.
- **Unconfigured Fallback:** When `GEMINI_API_KEY` is absent, `POST /api/v1/assistant/chat` honestly returns `status: "UNCONFIGURED"` with direct links to deterministic search, crop context, and pricing endpoints.

---

## 8. Module 7: Voice Interaction Plan (`kn`, `ta`, `ml`, `en`)

### 8.1 Supported Languages & Pipeline

Target languages: **Kannada (`kn-IN`)**, **Tamil (`ta-IN`)**, **Malayalam (`ml-IN`)**, and **English (`en-IN`)**.

**Endpoints:**
- `GET /api/v1/voice/languages`
- `POST /api/v1/voice/stt`
- `POST /api/v1/voice/tts`
- `POST /api/v1/voice/turn`

```text
Audio Upload (audio/webm, audio/ogg, audio/wav; max 10 MB / 60s)
  │
  ▼ [UPLOADED -> VALIDATING] Magic-byte & MIME/duration checks
  ▼ [TRANSCRIBING -> TRANSCRIBED] VoiceAdapter.transcribe_audio(language)
  ▼ [Transcript Confirmation Gate] Return recognized transcript for user verification
  ▼ [PROCESSING_INTENT] Route transcript through Module 5 (NL Search) / Module 6 (Assistant)
  ▼ [SYNTHESIZING_SPEECH -> COMPLETED] VoiceAdapter.synthesize_speech(reply_text, language)
```

### 8.2 Adapter Strategy & Honest Status Tracking

All voice providers sit behind `backend/app/adapters/voice.py` (`VoiceAdapter` Protocol):

| Tier | Provider Option | Role & Trade-offs |
| :--- | :--- | :--- |
| **Primary Cloud Adapter** | **Sarvam AI** (`saarika` / `bulbul`) or **Google Cloud STT v2 & TTS** | Strong accuracy on South Indian agricultural terms and code-mixed speech (e.g., Kannada + `"rotavator"`). Requires provisioned cloud API key. |
| **Zero-Key Client Fallback** | **Browser Web Speech API** (`SpeechRecognition` / `speechSynthesis`) | Zero server key required during development; `GET /api/v1/voice/languages` advertises server capability so the frontend activates browser speech only when server STT/TTS is `UNCONFIGURED`. |
| **Optional Local/Offline Adapter** | In-process/sidecar Faster-Whisper or AI4Bharat IndicConformer / IndicTTS | Only added if offline/on-prem audio inference is explicitly required; strictly isolated to audio-to-text and text-to-audio without duplicating pricing or DB logic. |

- **Honest Status State Machine:** Every voice response explicitly returns `pipelineStatus`:
  - Happy path: `UPLOADED` -> `VALIDATING` -> `TRANSCRIBING` -> `TRANSCRIBED` -> `PROCESSING_INTENT` -> `SYNTHESIZING_SPEECH` -> `COMPLETED`
  - Degraded / Terminal states: `UNCONFIGURED` (no cloud STT/TTS key configured), `STT_FAILED`, `TTS_UNAVAILABLE` (text response still returned cleanly), `LOW_CLARITY_RETRY` (low-confidence or empty transcript asks the farmer to repeat or edit text).
- **Privacy & Ephemeral Audio Handling:** Uploaded audio clips are processed in memory or short-lived temp buffers and discarded immediately after transcription. `core.AuditLogs` logs operational metadata (`UserId`, `language`, `pipelineStatus`, `CorrelationId`) without storing raw voice audio.

---

## 9. Related Specifications

- [docs/architecture.md](./architecture.md) — Target FastAPI + React system topology
- [docs/database-schema-reference.md](./database-schema-reference.md) — Verified 30-table `AgriRentDB` schema & SQLAlchemy model mapping
- [docs/database-integration.md](./database-integration.md) — SQLAlchemy 2.x + `pyodbc` sessions, pooling, and transaction locking
- [docs/api-contracts.md](./api-contracts.md) — `/api/v1` REST & `/api/v1/ws` WebSocket contracts
- [docs/testing.md](./testing.md) — Pytest, `AgriRentDB` integration, Vitest, and Playwright verification strategy
