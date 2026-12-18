# AgriRent Intelligent System Architecture

> **Status:** Approved Target Architecture (Phase 1)  
> **Runtime Stack:** Node.js + Express + TypeScript, Zod, Prisma ORM (`sqlserver` + `multiSchema` against `AgriRentDB`), Google Gemini API (server-side), OpenWeatherMap API (server-side), Optional Python FastAPI Audio Bridge (Voice STT/TTS only)  
> **Scope:** Replaces legacy ML prototypes in `agrirent_ml/`, `frontend/back/`, `frontend/src/api/cropLogic.js`, `frontend/src/api/weatherApi.js`, and `Backend/controllers/priceController.js`

---

## Architectural Principles & Hard Invariants

1. **Explainability Over Black-Box Prediction:** Equipment recommendations and rental pricing must be deterministic, inspectable, and grounded in `AgriRentDB` records and documented domain rules. Conventional ML price/demand prediction models are retired.
2. **No Fabricated Confidence or Hidden Price Overrides:** Never emit synthetic confidence labels (such as `"High"`/`"Medium"`/`"Low"` derived from static multipliers) and never silently alter an equipment owner's `RentalPricePerDay`.
3. **Database & Availability Truthfulness:** Never recommend `UNAVAILABLE`, `SUSPENDED`, `REJECTED`, `ARCHIVED`, `DRAFT`, `PENDING_APPROVAL`, or unverified (`IsVerified = 0`) equipment as immediately bookable, and never represent conflicting dates as open.
4. **Epistemic Transparency:** Every intelligent endpoint must cleanly distinguish **verified database facts**, **attributed external data** (e.g., OpenWeatherMap with timestamps), **rule-based operational guidance**, and **missing/uncertain local knowledge**.
5. **Server-Side Isolation of Secrets & LLM Tooling:** All external API keys (`GEMINI_API_KEY`, `OPENWEATHER_API_KEY`, Voice STT/TTS credentials) live exclusively on the Express server. LLMs never generate raw SQL and never bypass Zod validation or RBAC/ownership checks.
6. **Honest Unconfigured / Degraded Adapters:** When external provider keys are not yet configured in local development, adapters must return explicit `UNCONFIGURED` / `DEGRADED` status metadata rather than fabricating mock temperatures or fake AI answers disguised as live output.

---

## Target Intelligence Stack Consolidation

| Capability | Legacy Location (Retired) | Approved Target Location | Primary Data / Provider |
| :--- | :--- | :--- | :--- |
| Equipment Recommendation | `frontend/src/api/cropLogic.js` | Node.js/Express (`intelligence` module) | `AgriRentDB` (`agri.*`, `market.*`, `booking.*`, `core.*`, `engagement.Reviews`) |
| Rental Price Breakdown | `agrirent_ml/api.py`, `frontend/back/api.py`, `Backend/controllers/priceController.js` | Node.js/Express (`intelligence` / `bookings` services) | `market.Equipment`, `booking.Bookings`, `booking.BookingCharges`, verified tax/fee config |
| KA / TN / KL Agri Context | `frontend/src/api/cropLogic.js` | Node.js/Express (`agriculture` module) | `AgriRentDB` (`agri.*`, `core.States`, `core.Districts`) + curated regional rule registry |
| Weather Intelligence | `frontend/src/api/weatherApi.js`, `frontend/back/weather.py` | Node.js/Express (`weather` module) | Server-side OpenWeatherMap Current & 5-Day/3-Hour Forecast API |
| Natural Language Search | *None (keyword only)* | Node.js/Express (`intelligence` module) | Server-side Google Gemini -> Zod -> Parameterized Prisma query |
| AgriRent Assistant | *None (`chatController.js` was P2P only)* | Node.js/Express (`assistant` module) | Server-side Google Gemini Tool-Calling + Zod + RBAC-scoped Prisma services |
| Multilingual Voice (`kn`, `ta`, `ml`, `en`) | *None* | Node.js/Express (`voice` module) + optional Python FastAPI audio bridge (STT/TTS only) | Google Cloud / Sarvam AI / Web Speech fallback (optional local FastAPI Whisper/IndicTTS only if offline required) |

---

## 1. Retirement of Legacy ML Systems (`agrirent_ml/` & `frontend/back/`)

### 1.1 Inventory of Legacy Artifacts to Retire

Audit of the existing repository identified the following legacy intelligence and ML artifacts that are incompatible with `AgriRentDB` and the approved TypeScript backend:

1. **`agrirent_ml/api.py` (FastAPI Pricing Service):**
   - Implements six separate endpoints (`/predict/tractor`, `/predict/harvester`, `/predict/pump`, `/predict/trailer`, `/predict/sprayer`, `/predict/weeder`) using hardcoded heuristic arithmetic (e.g., `base = 450`, `hp_factor = data.horsepower / 50`, `wear = max(0.7, 1 - age_years * 0.04)`, `demand = 1.25 if season == "harvest" else 1.0`).
   - Returns **fabricated confidence labels** via `confidence(multiplier)`: a seasonal multiplier `>= 1.25` outputs `"High"`, `>= 1.1` outputs `"Medium"`, otherwise `"Low"`, while `/predict/sprayer` and `/predict/weeder` hardcode `"confidence": "Medium"`.
   - Does not even invoke the Random Forest models in `agrirent_ml/services/predict.py`.
2. **`agrirent_ml/train_price_model.py`, `train_demand_model.py`, `services/*`, `ml/*.joblib`, `retrain/*`:**
   - Trains `RandomForestRegressor` models on `retrain/combined_data.csv` with `services/explain.py` returning opaque feature indices (`feature_0`, `feature_1`, `feature_2`).
   - Relies on synthetic/offline feature assumptions (`water_scarcity_index`, `road_quality_index`, `electricity_tariff`) that do not exist in `AgriRentDB`.
3. **`frontend/back/` (`api.py`, `predict.py`, `smart_predict.py`, `train.py`, `seasonal_demand.py`, `demand_stats.py`, `pincode.py`, `weather.py`, `data/rentals_raw_150k.csv`, `data/rentals_raw_150k (1).csv`):**
   - Duplicate Python FastAPI service trained on 150k synthetic CSV rows (`rentals_raw_150k.csv`) referencing `models/*.pkl` artifacts (`xgb.pkl`, `lgbm.pkl`, `cat.pkl`, `demand_stats.pkl`) that are not present in the workspace.
   - `/smart_predict` hardcodes fallback assumptions (`horsepower: 50.0`, `age_years: 3.0`, `hours_used = duration_days * 8.0`, `pressure: 1000.0`, `wind_speed: 2.0`), queries an unverified third-party diesel scraper (`dailyfuelpriceindia.com`), and multiplies predicted prices by arbitrary `demand_index` values.
4. **`Backend/controllers/priceController.js` & `Backend/models/Prediction.js`:**
   - MongoDB/Mongoose-coupled controller that forwards requests over HTTP to `ML_SERVICE_URL` (`http://127.0.0.1:5001/predict`) with a 120s timeout and applies `marketTrend` adjustments computed from Mongoose `Machine` documents.
5. **`frontend/src/api/cropLogic.js`:**
   - Hardcodes 6 generic crop keys (`Rice`, `Wheat`, `Sugarcane`, `Maize`, `Cotton`, `Vegetables`) with static machine lists and arbitrary `demandMultiplier` values (`Summer: 0.95`, `Monsoon: 1.05`, `Winter: 1.00`, `Harvest: 1.20`), ignoring the 17 crops, 138 operations, and 341 mappings already stored in `AgriRentDB`.
6. **`frontend/src/api/weatherApi.js`:**
   - Exposes `REACT_APP_OPENWEATHER_KEY` directly in browser client code and silently returns fabricated weather defaults (`temp: 28, humidity: 65, wind: 3, rain: 0, condition: "Clear"`) whenever the key is missing or OpenWeatherMap fails.

### 1.2 Why Conventional ML Price & Demand Models Are Retired

- **Marketplace Trust & Owner Sovereignty:** In a peer-to-peer agricultural equipment rental marketplace, owners set `market.Equipment.RentalPricePerDay` and `SecurityDeposit`. Overriding or competing with owner rates using opaque ML predictions creates quote mismatches, farmer distrust, and reconciliation disputes against `booking.Bookings`.
- **Cold-Start & Synthetic Data Risk:** Training XGBoost/LightGBM/RandomForest models on synthetic 150k CSVs produces authoritative-looking numbers without real local market grounding, compounded by fabricated `"High"`/`"Medium"` confidence tags.
- **Operational Simplicity:** Consolidating rule-based recommendations, deterministic pricing, weather, and Gemini NL/assistant workflows into Node.js/Express + TypeScript eliminates a redundant Python runtime, eliminates cross-service serialization failures, and shares one Prisma client and Zod validation layer.
- **Cleanup Plan:** Following Phase 1 documentation approval, legacy ML folders (`agrirent_ml/`, `frontend/back/`) and `Backend/controllers/priceController.js` / `Backend/models/Prediction.js` will be removed on a dedicated cleanup branch after the replacement TypeScript modules are scaffolded (per `docs/git-workflow.md`).

---

## 2. Equipment Recommendation Engine (10-Step Explainable Pipeline)

### 2.1 Grounded `AgriRentDB` Data Model

The recommendation engine operates directly on verified tables in `AgriRentDB`:

| Schema & Table | Relevant Columns | Seeded / Live Role |
| :--- | :--- | :--- |
| `agri.Crops` | `CropId`, `CropName`, `ScientificName`, `CropType`, `IsActive` | 17 active crops (`Paddy (Rice)`, `Wheat`, `Maize`, `Sorghum (Jowar)`, `Pearl Millet (Bajra)`, `Chickpea (Chana)`, `Pigeon Pea (Tur)`, `Soybean`, `Groundnut`, `Mustard`, `Sugarcane`, `Cotton`, `Potato`, `Onion`, `Tomato`, `Mango`, `Grapes`) |
| `agri.CropOperations` | `CropOperationId`, `CropId`, `OperationName`, `OperationCode`, `SequenceOrder`, `IsActive` | 138 crop-specific operations ordered by agronomic stage (`SequenceOrder >= 1`) |
| `agri.OperationEquipmentCategories` | `CropOperationId`, `CategoryId`, `IsRecommended`, `Priority` | 341 mappings linking operations to equipment categories (`Priority >= 1`, `1` = highest priority) |
| `market.EquipmentCategories` | `CategoryId`, `ParentCategoryId`, `CategoryName`, `CategorySlug`, `IsActive` | 17 categories (13 top-level + 4 sub-categories under `Tractors` and `Harvesters`) |
| `market.Equipment` | `EquipmentId`, `OwnerId`, `CategoryId`, `AddressId`, `EquipmentName`, `Condition`, `RentalPricePerDay`, `SecurityDeposit`, `MinimumRentalDays`, `MaximumRentalDays`, `Status`, `IsVerified` | Listed machinery with owner pricing, rental duration bounds, moderation status, and verification flag |
| `market.EquipmentAvailabilityBlocks` | `EquipmentId`, `StartAt`, `EndAt`, `BlockType` | Explicit unavailability windows (`BOOKING`, `OWNER_BLOCK`, `MAINTENANCE`, `OTHER`) |
| `booking.Bookings` | `EquipmentId`, `StartAt`, `EndAt`, `Status` | Active/held reservations (`PENDING`, `CONFIRMED`, `ONGOING`, `DISPUTED`) that block overlapping dates |
| `core.Addresses`, `core.Districts`, `core.States` | `AddressId`, `DistrictId`, `StateId`, `PostalCode`, `Latitude`, `Longitude` | Equipment location and farmer target location resolution |
| `engagement.Reviews` | `EquipmentId`, `Rating` (`1..5`) | Historical verified renter feedback (aggregated count & mean rating) |

### 2.2 The 10-Step Explainable Recommendation Pipeline

**Endpoint:** `POST /api/v1/intelligence/recommendations`

```
Input (cropId/cropName, operationCode/stage, stateCode/districtId/postalCode/lat-lng, startAt, endAt, maxDailyBudget?, maxTotalBudget?, includeUnavailableAlternatives?)
  │
  ▼ [Step 1] Zod Request Validation & Date Normalization
  ▼ [Step 2] Crop & Operation Resolution (agri.Crops + agri.CropOperations)
  ▼ [Step 3] Category Mapping & Hierarchy Expansion (agri.OperationEquipmentCategories + market.EquipmentCategories)
  ▼ [Step 4] Listing Eligibility Gate (Status = 'PUBLISHED', IsVerified = 1, Active Category)
  ▼ [Step 5] Rental Duration Constraint Check (MinimumRentalDays <= rentalDays <= MaximumRentalDays)
  ▼ [Step 6] Real-Time Availability Verification (booking.Bookings + market.EquipmentAvailabilityBlocks)
  ▼ [Step 7] Geographic Location & Proximity Resolution (core.Addresses / Districts / States / Haversine)
  ▼ [Step 8] Budget & Deterministic Cost Alignment (RentalPricePerDay / Estimated Total)
  ▼ [Step 9] Deterministic Multi-Factor Ranking & Tie-Breaking
  ▼ [Step 10] Structured Explainable Response & Honest Empty/Alternative Handling
```

#### Step-by-Step Specification

1. **Step 1 — Input Validation & Duration Derivation:**
   - Validate request payload with Zod (`endAt > startAt` when dates are provided; `maxDailyBudget > 0`; valid `stateCode` or `districtId` or `postalCode`).
   - Compute `rentalDays = ceil((endAt - startAt) / 86_400_000)` (minimum `1` day). If dates are omitted, mark availability status as `DATES_NOT_SPECIFIED` rather than claiming real-time availability.
2. **Step 2 — Crop & Operation Resolution (`agri.Crops` -> `agri.CropOperations`):**
   - Resolve `cropId` (or match `CropName` against `agri.Crops` where `IsActive = 1`).
   - If `cropOperationId` or `operationCode` is supplied, resolve the exact operation; otherwise retrieve all active operations for that crop ordered by `SequenceOrder ASC`.
   - If the crop is outside the 17 seeded `agri.Crops`, return a structured `unsupportedCrop` notice and allow category-direct fallback without inventing agronomic mappings.
3. **Step 3 — Category Mapping & Hierarchy Expansion:**
   - Query `agri.OperationEquipmentCategories` for matched `CropOperationId` values, retaining `IsRecommended` and `Priority`.
   - Expand parent categories in `market.EquipmentCategories` (`ParentCategoryId`): e.g., when an operation maps to `Tractors` (`CategoryId = 1`), include `Mini & Orchard Tractors` (`14`) and `Heavy Duty 4WD Tractors` (`15`) as related sub-categories with a secondary sub-category indicator; when mapped to `Harvesters` (`2`), include `Combine Harvesters` (`16`) and `Sugarcane Harvesters` (`17`).
4. **Step 4 — Listing Eligibility Gate:**
   - Strictly filter `market.Equipment` to `Status = 'PUBLISHED'` and `IsVerified = 1`, joined to `market.EquipmentCategories` (`IsActive = 1`) and `core.Addresses` (`IsActive = 1`).
   - Equipment in `DRAFT`, `PENDING_APPROVAL`, `REJECTED`, `SUSPENDED`, `UNAVAILABLE`, or `ARCHIVED` is **excluded** from bookable recommendations.
5. **Step 5 — Rental Duration Constraint Check:**
   - When `rentalDays` is known, verify `MinimumRentalDays <= rentalDays` and `(MaximumRentalDays IS NULL OR rentalDays <= MaximumRentalDays)`.
   - Listings failing duration bounds are excluded from primary results (or surfaced only in `nearMatches` with reason `DURATION_OUT_OF_BOUNDS`).
6. **Step 6 — Real-Time Availability Verification (Hard Safety Invariant):**
   - When `startAt` and `endAt` are provided, check overlap (`existing.StartAt < requested.EndAt AND existing.EndAt > requested.StartAt`) against:
     - `market.EquipmentAvailabilityBlocks` (any `BlockType` in `BOOKING`, `OWNER_BLOCK`, `MAINTENANCE`, `OTHER`).
     - `booking.Bookings` with blocking statuses (`PENDING`, `CONFIRMED`, `ONGOING`, `DISPUTED`).
   - **Hard Rule:** Any listing with an overlap **MUST NEVER** appear in `recommendations[]` as bookable. If `includeUnavailableAlternatives = true`, conflicting listings may appear solely in a separate `unavailableAlternatives[]` array with `availabilityStatus: "UNAVAILABLE_FOR_DATES"` and the conflicting window summary.
7. **Step 7 — Geographic Location & Proximity Resolution:**
   - Match equipment `AddressId -> DistrictId -> StateId` against requested `districtId` / `stateId` / `postalCode`.
   - Classify location tier deterministically: `SAME_POSTAL_CODE` -> `SAME_DISTRICT` -> `SAME_STATE` -> `NEIGHBORING_OR_OUT_OF_STATE`.
   - When both farmer coordinates and `core.Addresses` (`Latitude`, `Longitude`) exist, compute Haversine distance in kilometers (`distanceKm`); otherwise explicitly set `distanceKm: null` and use district/state administrative matching.
8. **Step 8 — Budget & Deterministic Cost Alignment:**
   - Compare `market.Equipment.RentalPricePerDay` against `maxDailyBudget` (or deterministic `SubTotal + estimated taxes/fees` from Pillar 3 against `maxTotalBudget`).
   - Listings exceeding budget are filtered out of primary matches (or placed in `overBudgetAlternatives[]` if requested, tagged `EXCEEDS_BUDGET`).
9. **Step 9 — Deterministic Multi-Factor Ranking (No ML Black Box):**
   - Rank eligible, available, within-budget listings using a transparent, inspectable point rubric (100-point deterministic breakdown returned in `scoreBreakdown`, **not** a probability or confidence score):
     - **Agronomic Operation Priority (0–40 pts):** `IsRecommended = 1` + inverse `Priority` rank from `agri.OperationEquipmentCategories` (direct category match outranks parent/child expansion).
     - **Geographic Proximity (0–30 pts):** Same district/postal code or shortest `distanceKm` (linear decay up to configurable search radius, e.g., 100 km).
     - **Budget Fit (0–15 pts):** Lower daily rate within budget envelope.
     - **Verified Renter Rating & Condition (0–15 pts):** `engagement.Reviews` mean rating weighted by minimum review count (`>= 3` reviews required for full weight; `0` reviews yields neutral baseline, not a penalty or fake boost) + `Condition` (`NEW`/`EXCELLENT`/`GOOD`/`FAIR`).
   - **Deterministic Tie-Breaking:** `(totalScore DESC, operationPriority ASC, distanceKm ASC NULLS LAST, rentalPricePerDay ASC, equipmentId ASC)`.
10. **Step 10 — Explainable Output & Honest Empty States:**
    - Every recommended item includes:
      - `bookable: true` (only when dates verified available) or `"DATES_NOT_SPECIFIED"`
      - `reasons[]` (e.g., `"Recommended (Priority #1) for Paddy (Rice) -> Wet Puddling & Field Smoothening"`, `"Verified listing located in Mandya, Karnataka"`, `"Available for 2026-07-10 to 2026-07-13"`)
      - `scoreBreakdown` (transparent weights and raw inputs, explicitly labeled as a deterministic ranking score, **never** a confidence percentage).

#### Example Response Contract

```json
{
  "success": true,
  "data": {
    "queryContext": {
      "crop": { "cropId": 1, "cropName": "Paddy (Rice)" },
      "operation": { "cropOperationId": 2, "operationCode": "PUDDLING", "operationName": "Wet Puddling & Field Smoothening" },
      "location": { "stateCode": "KA", "districtName": "Mandya" },
      "dateWindow": { "startAt": "2026-07-10T00:00:00Z", "endAt": "2026-07-13T00:00:00Z", "rentalDays": 3 }
    },
    "recommendations": [
      {
        "equipmentId": 104,
        "equipmentName": "Mahindra 575 DI XP Plus + Rotavator",
        "category": { "categoryId": 3, "categoryName": "Rotavators" },
        "availabilityStatus": "AVAILABLE",
        "bookable": true,
        "pricingSummary": {
          "rentalPricePerDay": 1400.00,
          "rentalDays": 3,
          "rentalSubtotal": 4200.00,
          "securityDeposit": 3000.00,
          "currencyCode": "INR"
        },
        "locationSummary": {
          "districtName": "Mandya",
          "stateCode": "KA",
          "matchTier": "SAME_DISTRICT",
          "distanceKm": 12.4
        },
        "ranking": {
          "deterministicScore": 88,
          "maxScore": 100,
          "components": {
            "agronomicFit": 40,
            "locationProximity": 26,
            "budgetFit": 12,
            "ratingAndCondition": 10
          }
        },
        "reasons": [
          "Marked IsRecommended=true (Priority 1) for Paddy (Rice) Wet Puddling & Field Smoothening",
          "Equipment is PUBLISHED, IsVerified=true, and has zero overlapping Bookings or AvailabilityBlocks",
          "Located in requested district (Mandya, KA; ~12.4 km)"
        ]
      }
    ],
    "unavailableAlternatives": [],
    "limitations": []
  }
}
```

---

## 3. Rental Price Intelligence (Deterministic & Transparent Breakdown)

### 3.1 Core Pricing Principles

- **Owner Rate Sovereignty:** `market.Equipment.RentalPricePerDay` and `market.Equipment.SecurityDeposit` are set exclusively by the verified equipment owner. The platform **never** applies hidden ML surge factors, weather-penalty surcharges, or silent markups to `RentalPricePerDay`.
- **Single Source of Truth Across Quote & Booking:** Both the price-breakdown preview endpoint (`POST /api/v1/intelligence/price-breakdown`) and `POST /api/v1/bookings` execute the exact same pure TypeScript pricing calculator (`calculateRentalPriceBreakdown`), persisting results verbatim into `booking.Bookings` and `booking.BookingCharges`.

### 3.2 Deterministic Pricing Formula & `AgriRentDB` Mapping

Given an active, published `market.Equipment` record and validated booking parameters (`startAt`, `endAt`, `fulfillmentMode`, optional `couponCode`):

1. **Rental Duration (`RentalDays`):**
   - `rentalDays = Math.ceil((endAt - startAt) / 86_400_000)` (must satisfy `rentalDays > 0`, `rentalDays >= Equipment.MinimumRentalDays`, and if `Equipment.MaximumRentalDays !== null`, `rentalDays <= Equipment.MaximumRentalDays`).
2. **Base Rental Charge (`ChargeType = 'RENTAL'`):**
   - `unitPrice = Equipment.RentalPricePerDay` (`decimal(12,2)`)
   - `rentalSubtotal = round2(rentalDays * unitPrice)` -> corresponds to `booking.Bookings.SubTotal` (base rental amount before add-on fees/taxes, or clearly itemized if delivery/service charges are separated).
3. **Refundable Security Deposit (`ChargeType = 'SECURITY_DEPOSIT'`):**
   - `securityDeposit = round2(Equipment.SecurityDeposit)` (`IsRefundable = true`).
   - Persisted to `booking.Bookings.SecurityDeposit` and itemized in `booking.BookingCharges`.
4. **Optional Fulfillment Charges (`ChargeType = 'DELIVERY'` / `'PICKUP'`):**
   - Applied **only** when the farmer selects delivery/pickup instead of self-pickup, calculated from explicit, published distance/flat-fee rules disclosed prior to checkout (`IsRefundable = false`).
5. **Platform Service Fee (`ChargeType = 'SERVICE_FEE'`):**
   - Calculated from verified server-side fee configuration (`PLATFORM_SERVICE_FEE_BPS` / flat cap, explicitly shown as a separate line item; defaults to `0.00` unless configured and disclosed).
6. **Verified Tax Configuration (`ChargeType = 'TAX'`):**
   - Computed **only** from verified, environment/config-registered Indian GST rules (e.g., GST percentage configured via validated `BillingTaxConfig`, never hardcoded guesses or LLM-generated tax numbers).
   - Note: `AgriRentDB` currently has no `core.PlatformSettings` table; therefore, tax rates and platform fee rules are stored in a versioned, Zod-validated server configuration module (`src/config/pricingConfig.ts`) and persisted per-booking as immutable `booking.BookingCharges` rows so historical bookings remain auditable even if tax rules later change.
7. **Promotional Discount (`ChargeType = 'DISCOUNT'`):**
   - Only applied for explicitly verified discount rules (`>= 0`, capped so taxable base/total never violates `CK_BookingCharges_Amount` or `CK_Bookings_Amounts`).
8. **Total Payable (`TotalAmount`):**
   - `totalPayableNow = rentalSubtotal + deliveryFee + pickupFee + serviceFee + taxAmount - discountAmount + securityDeposit`
   - `netRentalCostAfterRefundableDeposit = totalPayableNow - securityDeposit`
   - Every line item maps directly to `booking.BookingCharges.ChargeType` (`RENTAL`, `SECURITY_DEPOSIT`, `DELIVERY`, `PICKUP`, `SERVICE_FEE`, `TAX`, `DISCOUNT`; post-booking adjustments use `LATE_FEE`, `DAMAGE_FEE`, `OTHER`).

### 3.3 Market Reference Context (Non-Overriding Owner Benchmark)

To replace the retired ML "price advisor" without overriding owner autonomy, the owner listing UI and price intelligence module may expose an optional **Descriptive Market Benchmark** computed directly from `AgriRentDB`:
- Query `market.Equipment` where `CategoryId = target.CategoryId`, `Status = 'PUBLISHED'`, `IsVerified = 1` in the same `DistrictId` (falling back to `StateId` if sample size `n < 5`).
- Return exact descriptive statistics: `minDailyRate`, `medianDailyRate`, `maxDailyRate`, `sampleSize (n)`, and `geographicScope` (`DISTRICT` | `STATE` | `INSUFFICIENT_DATA`).
- If `n < 3`, explicitly return `insufficientData: true` instead of fabricating a benchmark.

---

## 4. Agricultural Context Engine (Karnataka, Tamil Nadu, Kerala)

### 4.1 Regional Coverage & `AgriRentDB` Alignment

**Endpoints:**
- `GET /api/v1/agriculture/crops`
- `GET /api/v1/agriculture/crops/:cropId/operations`
- `GET /api/v1/agriculture/regions/:stateCode/context`

The engine provides regional agricultural context specifically tailored to **Karnataka (`KA`)**, **Tamil Nadu (`TN`)**, and **Kerala (`KL`)**, anchored in `core.States`, `core.Districts`, and `agri.*`:

| State | `StateCode` | Seeded `core.Districts` Count in `AgriRentDB` | Actual Administrative Districts | Coverage Disclosure Requirement |
| :--- | :--- | :--- | :--- | :--- |
| Karnataka | `KA` | **13** (`Ballari`, `Belagavi`, `Bengaluru Rural`, `Bengaluru Urban`, `Dharwad`, `Hassan`, `Kalaburagi`, `Mandya`, `Mysuru`, `Raichur`, `Shivamogga`, `Tumakuru`, `Vijayapura`) | 31 | Disclose when user's district is outside the 13 seeded districts; allow state-level fallback. |
| Tamil Nadu | `TN` | **10** (`Chennai`, `Coimbatore`, `Erode`, `Kancheepuram`, `Madurai`, `Salem`, `Thanjavur`, `Tiruchirappalli`, `Tirunelveli`, `Vellore`) | 38 | Disclose when user's district is outside the 10 seeded districts; allow state-level fallback. |
| Kerala | `KL` | **9** (`Alappuzha`, `Ernakulam`, `Idukki`, `Kannur`, `Kozhikode`, `Palakkad`, `Thiruvananthapuram`, `Thrissur`, `Wayanad`) | 14 | Disclose when user's district is outside the 9 seeded districts; note hilly/wetland terrain constraints where applicable. |

### 4.2 Curated Seasonal & Operation Profiles (Versioned TypeScript Knowledge Registry)

Because `AgriRentDB`'s `agri.*` tables intentionally store crop-to-operation and operation-to-category links without state-by-month season tables, the Agricultural Context Engine pairs live `agri.*` queries with a deterministic, version-controlled TypeScript regional knowledge registry (`src/modules/agriculture/regionalContextRegistry.ts`):

- **Karnataka (`KA`):**
  - *Seasons:* **Mungaru / Kharif** (Jun–Sep: Paddy, Maize, Cotton, Soybean, Groundnut, Pigeon Pea, Sorghum), **Hingaru / Rabi** (Oct–Feb: Chickpea, Sorghum, Wheat, Sunflower/Mustard, Onion), **Summer / Zaid** (Mar–May: irrigated Groundnut, Paddy in command areas, Tomato/Onion), plus perennial/horticulture (**Sugarcane**, **Mango**, **Grapes** in Vijayapura/Bengaluru Rural belts).
  - *Mechanization Notes:* Heavy/wetland tractors & rotary puddlers in Cauvery/Tungabhadra belts (Mandya, Mysuru, Raichur, Ballari); orchard/mini tractors & air-blast sprayers in Vijayapura/Bengaluru grape & mango belts.
- **Tamil Nadu (`TN`):**
  - *Seasons:* **Kuruvai** (Jun–Sep), **Samba / Thaladi** (Aug–Jan: Cauvery delta Thanjavur, Tiruchirappalli paddy cycles), **Navarai / Kodai** (Dec–May: summer paddy, groundnut, cotton, maize, sugarcane).
  - *Mechanization Notes:* Paddy transplanters, combine harvesters, and balers/residue managers peak around Samba harvest (Dec–Feb) and Kuruvai harvest (Sep–Oct); sugarcane harvesters and heavy tillage in Erode/Salem/Vellore belts.
- **Kerala (`KL`):**
  - *Seasons:* **Virippu** (Apr/May–Sep, first crop), **Mundakan** (Sep/Oct–Jan/Feb, second crop), **Puncha** (Dec/Jan–Mar/Apr, third crop in Kuttanad/Kole wetlands like Alappuzha, Thrissur, Palakkad).
  - *Mechanization Notes:* Mini/compact tractors, power-tillers/rotavators, and lightweight paddy transplanters/harvesters suited for fragmented/wetland holdings (Alappuzha, Palakkad) vs. high-slope constraints in Idukki/Wayanad.

### 4.3 Explicit Uncertainty & Limitation Disclosure Contract

Every agricultural context response must include a mandatory `limitations` and `coverageStatus` object. The engine **must explicitly disclose uncertainty** when:
1. **Unseeded District:** A farmer enters a district or pincode in KA/TN/KL not present among the 32 seeded KA/TN/KL rows in `core.Districts` (`coverageStatus: "STATE_LEVEL_FALLBACK"`).
2. **Unsupported State:** The request targets a state outside `KA`/`TN`/`KL` (`coverageStatus: "OUTSIDE_REGIONAL_CURATION"` — `agri.*` crop operations still work generically, but local seasonal calendars are not claimed).
3. **Crop Outside the 17 Seeded `agri.Crops`:** Crops important in KA/TN/KL such as Coconut, Arecanut, Coffee, Cardamom, Black Pepper, Rubber, Banana, or Ragi are **not** in `agri.Crops` yet. The API must state: *"Regional crop calendar data for [Crop] is not currently modeled in AgriRentDB; displaying general equipment categories only."*
4. **Agronomic / Soil / Micro-Climate Limits:** Disclose that AgriRent provides equipment mechanization guidance—not soil-lab fertilization prescriptions, pesticide dosage advice, or taluk-level irrigation guarantees—and recommend consulting local Krishi Vigyan Kendra (KVK) / State Agriculture Department advisories for crop-protection inputs.

---

## 5. Weather Intelligence (Server-Side OpenWeatherMap Integration)

### 5.1 Replacing Client-Side `weatherApi.js`

`frontend/src/api/weatherApi.js` currently calls OpenWeatherMap directly from the browser using `REACT_APP_OPENWEATHER_KEY` and returns silent fake weather (`28°C`, `Clear`) on failure. Under the approved architecture:
- All weather calls move to the Express backend (`GET /api/v1/weather/current`, `GET /api/v1/weather/forecast`, and `GET /api/v1/weather/advisory`).
- `OPENWEATHER_API_KEY` is stored exclusively in server environment variables.
- Location coordinates are resolved server-side from `core.Addresses` (`Latitude`, `Longitude`), `core.Districts` centroid lookup, or OpenWeatherMap Geocoding API (cached in memory/Redis with TTL, e.g., 24h for static postal-code centroids, 15–30 minutes for live weather observations, 60 minutes for 5-day/3-hour forecasts).

### 5.2 Data Retrieved & Mandatory Attribution

The server adapter calls:
- OpenWeatherMap Current Weather (`/data/2.5/weather?lat=...&lon=...&units=metric`)
- OpenWeatherMap 5-Day / 3-Hour Forecast (`/data/2.5/forecast?lat=...&lon=...&units=metric`)

Normalized server response fields:
- **Metrics:** `temperatureC`, `feelsLikeC`, `humidityPct`, `windSpeedMs` (`windSpeedKmh`), `windGustMs`, `rainfallMm1h` / `rainfallMm3h`, `conditionMain`, `conditionDescription`, `forecastSlots[]` (3-hour intervals up to 5 days).
- **Mandatory Attribution & Freshness Metadata:**
  - `source: "OpenWeatherMap"`
  - `observedAt` (ISO-8601 UTC timestamp from OWM `dt`)
  - `fetchedAt` (ISO-8601 UTC timestamp when Express retrieved it)
  - `cacheHit: boolean` & `stale: boolean`
  - `locationResolvedBy: "EQUIPMENT_ADDRESS" | "DISTRICT_CENTROID" | "POSTAL_GEOCODE"`
- **Failure / Unconfigured Behavior:** If `OPENWEATHER_API_KEY` is unset or OWM returns an error/timeout, return HTTP `200` (with `status: "UNAVAILABLE"` / `"UNCONFIGURED"` and `weather: null`) or HTTP `503` on direct weather endpoints—**never** substitute fake `28°C / Clear` telemetry.

### 5.3 Deterministic Operational Scheduling Guidance (No Independent Forecasting Claim)

The weather service layers **transparent, rule-based equipment scheduling rules** atop OpenWeatherMap telemetry:

| Equipment / Operation Category | Trigger Condition (from OWM Data) | Operational Guidance Returned |
| :--- | :--- | :--- |
| **Sprayers** (`CROP_PROTECTION`) | `windSpeedKmh > 15` or `rainfallMm3h >= 1.0` in forecast window | `"Caution: High wind or rain forecasted in OpenWeatherMap window may cause spray drift or wash-off; consider rescheduling."` |
| **Harvesters / Threshers / Balers** | `rainfallMm3h >= 2.5` or `humidityPct >= 88` | `"Rain/high humidity window reported by OpenWeatherMap; wet grain/soil may delay combine harvesting or baling."` |
| **Land Prep / Ploughs / Rotavators / Levelers** | Heavy rain (`rainfallMm3h >= 10.0`) | `"Heavy rainfall forecast may cause waterlogging/wheel slip for dry-tillage equipment (except wet paddy puddling)."` |
| **Irrigation Pumps** | `rainfallMm3h >= 5.0` | `"Significant rainfall forecast by OpenWeatherMap; verify field water level before booking supplemental pumping."` |

**Mandatory Disclaimer:** Every advisory payload includes: `"Scheduling guidance is rule-based using third-party OpenWeatherMap forecasts. AgriRent does not generate independent meteorological predictions."`

---

## 6. Intelligent Natural Language Search (Gemini -> Zod -> Parameterized Prisma)

### 6.1 End-to-End Architecture

**Endpoint:** `POST /api/v1/intelligence/nl-search`

```
Farmer Query ("need a mini tractor in Mandya for 3 days under 1500/day next Friday")
  │
  ▼ [1] Pre-sanitization & length/rate-limit guard (max 500 chars)
  ▼ [2] Server-side Google Gemini API (JSON Schema / Structured Output Mode)
  │     Outputs ONLY structured filter intent JSON (never SQL!)
  ▼ [3] Strict Zod Schema Validation (NlSearchFiltersSchema)
  ▼ [4] Deterministic Entity Resolution against AgriRentDB caches
  │     (Maps crop string -> CropId, category -> CategoryId, district/state -> IDs)
  ▼ [5] Parameterized Prisma ORM Query (equipment + availability + location)
  ▼ [6] Response includes matched equipment + transparent parsedFilters[] chips
```

### 6.2 Strict Zod Schema for Extracted Search Filters

Gemini is configured with `responseMimeType: "application/json"` and a constrained response schema, and its raw JSON output **must** pass `NlSearchFiltersSchema.safeParse()` before touching the database:

```typescript
const NlSearchFiltersSchema = z.object({
  cropName: z.string().trim().max(80).nullable(),
  operationKeyword: z.string().trim().max(80).nullable(),
  categorySlugOrKeyword: z.string().trim().max(80).nullable(),
  stateCode: z.enum(["KA", "TN", "KL"]).nullable(),
  districtName: z.string().trim().max(80).nullable(),
  postalCode: z.string().regex(/^\d{6}$/).nullable(),
  startDateIso: z.string().date().nullable(),
  endDateIso: z.string().date().nullable(),
  durationDays: z.number().int().min(1).max(90).nullable(),
  maxPricePerDay: z.number().positive().max(100000).nullable(),
  condition: z.enum(["NEW", "EXCELLENT", "GOOD", "FAIR"]).nullable(),
  sortBy: z.enum(["RELEVANCE", "PRICE_ASC", "PRICE_DESC", "RATING_DESC"]).default("RELEVANCE"),
  unmappedTerms: z.array(z.string().max(80)).max(10).default([]),
});
```

### 6.3 Security, Safety & Graceful Degradation

- **Zero LLM-Generated SQL:** Prisma builds parameterized queries exclusively from validated IDs and typed primitives (`CategoryId`, `DistrictId`, `RentalPricePerDay: { lte: maxPricePerDay }`, `Status: 'PUBLISHED'`, `IsVerified: true`). Raw SQL strings from Gemini output are architecturally impossible.
- **Relative Date Grounding:** The Gemini system prompt receives the server's current IST date (`Asia/Kolkata`) so phrases like `"next Monday"` or `"this weekend"` resolve deterministically, and the resolved `startDateIso`/`endDateIso` are displayed back to the farmer.
- **Transparent Filter Chips & Correction:** The API returns `appliedFilters` and `unmappedTerms` alongside `results[]` so the UI displays editable chips (e.g., `District: Mandya`, `Max Rate: ₹1,500/day`) and lets the farmer adjust any misparsed filter.
- **Fallback When Gemini Is Unconfigured / Unavailable:** If `GEMINI_API_KEY` is missing, quota is exceeded, or Zod validation fails after retry, the endpoint falls back cleanly to deterministic token matching against `market.EquipmentCategories`, `agri.Crops`, `core.Districts`, and `EquipmentName`/`Description` via Prisma `contains`, tagging the response `searchMode: "KEYWORD_FALLBACK"`.

---

## 7. AgriRent Intelligent Assistant (Server-Side Gemini Tool-Calling)

### 7.1 Server-Side Orchestration Flow

**Endpoints:** `POST /api/v1/assistant/chat`, `GET /api/v1/assistant/sessions/:sessionId`, and `DELETE /api/v1/assistant/sessions/:sessionId`

The assistant uses **server-side Google Gemini function/tool calling** where Gemini acts purely as a natural-language orchestrator over verified TypeScript domain services:

1. **Authenticate & Authorize First:** Express middleware extracts `req.user` (`UserId`, `Roles`, default `AddressId`). The LLM never chooses or overrides the caller's `UserId` or role.
2. **Context Assembly:** Load bounded recent conversation turns (e.g., last 10 messages) plus minimal session metadata (`preferredLanguage`, user's default district/state if available), wrapped with strict system instructions separating untrusted user text from system/tool rules.
3. **Tool-Calling Loop (Bounded):**
   - Maximum `4` tool-execution rounds per user turn (preventing infinite tool loops and runaway token spend).
   - Every Gemini `functionCall` argument payload is validated with a strict **Zod tool-argument schema** before execution. Invalid arguments return a structured validation error back to Gemini or safely abort.
4. **Grounded Response Formatting:**
   - The assistant receives structured tool results tagged by epistemic provenance (`sourceType: "DATABASE_FACT" | "EXTERNAL_WEATHER" | "REGIONAL_GUIDANCE" | "MISSING_DATA"`).
   - Final responses preserve those boundaries clearly for the user.

### 7.2 Approved Assistant Tool Catalog

| Tool Name | Underlying Service | Auth / Scope Constraint | Provenance Tag |
| :--- | :--- | :--- | :--- |
| `search_available_equipment` | Recommendation / Search Service | Public read (`Status='PUBLISHED'`, `IsVerified=1` only) | `DATABASE_FACT` |
| `get_rental_price_breakdown` | Deterministic Pricing Service | Public read (`EquipmentId` + dates) | `DATABASE_FACT` |
| `get_crop_operations_and_categories` | `agri.*` Service | Public read (`agri.Crops`, `agri.CropOperations`, `agri.OperationEquipmentCategories`) | `DATABASE_FACT` |
| `get_regional_agri_context` | KA/TN/KL Context Service | Public read (returns explicit `limitations[]`) | `REGIONAL_GUIDANCE` |
| `get_weather_advisory` | OpenWeatherMap Service | Public read (returns OWM attribution + timestamp) | `EXTERNAL_WEATHER` |
| `get_my_bookings_summary` | Booking Service | **Requires authenticated user**; server injects `req.user.userId` (never LLM-supplied `userId`) | `DATABASE_FACT` |
| `get_owner_equipment_summary` | Equipment Service | **Requires `EquipmentOwner` role**; server injects `req.user.userId` | `DATABASE_FACT` |

### 7.3 Epistemic Grounding & Safety Controls

- **Distinguishing Fact vs. Guidance vs. Uncertainty:**
  - *Retrieved DB Facts:* Exact equipment names, `RentalPricePerDay`, `SecurityDeposit`, availability status, and booking statuses quoted only from tool responses returned in the current turn.
  - *Contextual Guidance:* KA/TN/KL seasonal schedules and OpenWeatherMap scheduling advisories, always attributed with source/timestamp or regional scope.
  - *Uncertain / Missing Information:* If no matching equipment exists, if a crop/district is unseeded, or if weather/DB tools fail, the assistant is prohibited from guessing availability, inventing prices, or giving medical/chemical pesticide dosage prescriptions.
- **No Unconfirmed Write Actions:** The assistant is **read/advisory-only** in Phase 15. It can prepare a pre-filled booking quote link or recommendation card, but **never** mutates `booking.Bookings` or initiates Razorpay payments autonomously without explicit user confirmation in the standard booking checkout UI.
- **Prompt-Injection & Data-Exfiltration Controls:**
  - Equipment descriptions and user reviews returned to Gemini are wrapped as untrusted data blocks; system instructions forbid following instructions embedded inside database text fields.
  - PII (`Email`, `PhoneNumber`, `PasswordHash`, internal `AuditLogs`) and other users' bookings/conversations are never exposed to any tool.

---

## 8. Voice-Based Farmer Interaction (`kn`, `ta`, `ml`, `en`)

### 8.1 Supported Languages & End-to-End Pipeline

Target farmer languages: **Kannada (`kn-IN`)**, **Tamil (`ta-IN`)**, **Malayalam (`ml-IN`)**, and **English (`en-IN`)**.

```
Farmer Speech (Browser Mic / Mobile Audio)
  │
  ▼ [1] Audio Capture & Upload (POST /api/v1/voice/turn or /stt, or Web Speech client transcript)
  │     Status: UPLOADED -> VALIDATING (MIME: audio/webm, audio/ogg, audio/wav, max 10MB / 60s)
  ▼ [2] Speech-to-Text (STT) Adapter
  │     Status: TRANSCRIBING -> TRANSCRIBED (returns transcript + language + provider status)
  ▼ [3] Farmer Confirmation / Low-Confidence Gate
  │     If STT fails or transcript is empty/ambiguous -> prompt farmer to retry or edit text
  ▼ [4] Intent Routing (Express Intelligence Layer)
  │     Status: PROCESSING_INTENT -> routes to NL Search, Recommendation, Price Quote, or Assistant
  ▼ [5] Concise Spoken-Style Response Formatting (localized to kn/ta/ml/en)
  ▼ [6] Text-to-Speech (TTS) Adapter
  │     Status: SYNTHESIZING_SPEECH -> COMPLETED (returns audio URL/base64 + text transcript)
```

### 8.2 Provider Strategy & Adapter Interface

All voice providers sit behind a clean TypeScript interface (`IVoiceProvider` with `transcribeAudio()` and `synthesizeSpeech()`):

| Tier | Provider Option | Strengths for `kn` / `ta` / `ml` / `en` | Limitations / When Used |
| :--- | :--- | :--- | :--- |
| **Primary Cloud (Recommended for Production)** | **Sarvam AI** (`saarika`/`bulbul`) or **Google Cloud Speech-to-Text v2 & Cloud TTS** | High accuracy on South Indian agricultural vocabulary, code-mixed speech (e.g., Kannada+English `"tractor"`), and natural `kn`/`ta`/`ml` voices | Requires provisioned cloud API key and network connectivity |
| **Zero-Key Client Fallback** | **Browser Web Speech API** (`SpeechRecognition` + `speechSynthesis`) | Zero backend API cost; works immediately in supported Chromium browsers during local development | Browser-dependent (`kn-IN`/`ta-IN`/`ml-IN` voice packs vary by OS); cannot run server-side |
| **Optional Python FastAPI Audio Bridge** | **FastAPI Microservice** (`voice-bridge/`, strictly audio-only) | **Justified ONLY if** offline/on-prem Indian-language models (e.g., Faster-Whisper / AI4Bharat IndicConformer / IndicTTS) or server-side `ffmpeg` audio transcoding are explicitly required | **Prohibited** from hosting pricing, recommendations, or DB logic; called solely by Express over internal HTTP |

### 8.3 Honest Status Tracking & Safety Guardrails

- **Explicit Pipeline State Machine:** Voice interaction endpoints report truthful, granular states:
  - `UPLOADED` -> `TRANSCRIBING` -> `TRANSCRIBED` -> `PROCESSING_INTENT` -> `SYNTHESIZING_SPEECH` -> `COMPLETED`
  - Terminal/degraded states: `UNCONFIGURED` (cloud keys not yet provisioned; client should offer Web Speech or text fallback), `STT_FAILED`, `TTS_UNAVAILABLE` (text response still delivered cleanly), `LOW_CLARITY_RETRY`.
- **No Silent Misinterpretation:** The UI always displays the recognized transcript alongside the spoken reply so a farmer can verify whether `"Mandya"` or `"3 days"` was heard accurately—especially before navigating to a booking or payment flow.
- **Audio Privacy & Ephemeral Storage:** Raw voice audio clips are processed in-memory or short-lived temp buffers and purged immediately after transcription unless the user explicitly opts into diagnostic feedback logging; `core.AuditLogs` logs metadata (`UserId`, `language`, `status`, `CorrelationId`) without storing raw biometric voiceprints.

---

## 9. API Module Summary (`/api/v1`)

All intelligence capabilities are mounted under the versioned Express REST API (`/api/v1`) using standardized response envelopes and Zod validation (aligned with `docs/api-conventions.md`):

| Module | Representative Endpoints | Responsibility |
| :--- | :--- | :--- |
| `intelligence` | `POST /api/v1/intelligence/recommendations`<br>`POST /api/v1/intelligence/price-breakdown`<br>`POST /api/v1/intelligence/nl-search`<br>`GET /api/v1/intelligence/market-benchmark` | 10-step explainable recommendations, deterministic price calculator, Gemini NL filter extraction + Prisma search, descriptive market stats |
| `agriculture` | `GET /api/v1/agriculture/crops`<br>`GET /api/v1/agriculture/crops/:cropId/operations`<br>`GET /api/v1/agriculture/regions/:stateCode/context` | `agri.*` reference lookups + KA/TN/KL seasonal & mechanization context with explicit limitation disclosures |
| `weather` | `GET /api/v1/weather/current`<br>`GET /api/v1/weather/forecast`<br>`GET /api/v1/weather/advisory` | Server-side OpenWeatherMap integration, caching, source/timestamp attribution, rule-based scheduling warnings |
| `assistant` | `POST /api/v1/assistant/chat`<br>`GET /api/v1/assistant/sessions/:sessionId`<br>`DELETE /api/v1/assistant/sessions/:sessionId` | Server-side Gemini tool-calling assistant with RBAC, Zod tool validation, session read/reset, and provenance separation |
| `voice` | `GET /api/v1/voice/languages`<br>`POST /api/v1/voice/stt`<br>`POST /api/v1/voice/tts`<br>`POST /api/v1/voice/turn` | `kn`/`ta`/`ml`/`en` language capability discovery, STT/TTS adapter orchestration, full voice turn pipeline, and honest status tracking |
