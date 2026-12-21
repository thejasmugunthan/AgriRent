from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
import math
from typing import Literal

from pydantic import Field, field_validator, model_validator
from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.engines.pricing import (
    PricingBreakdown,
    calculate_rental_cost,
    derive_rental_days,
    derive_rental_hours,
)
from app.engines.tables import (
    Address,
    Booking,
    Crop,
    CropOperation,
    District,
    Equipment,
    EquipmentAvailabilityBlock,
    EquipmentCategory,
    OperationEquipmentCategory,
    Review,
    State,
)
from app.schemas.intelligence_common import CamelModel, StrictCamelModel

DEFAULT_SEARCH_RADIUS_KM = 100.0

BLOCKING_BOOKING_STATUSES: tuple[str, ...] = (
    "PENDING",
    "CONFIRMED",
    "ONGOING",
    "DISPUTED",
)

_CONDITION_WEIGHTS: dict[str, int] = {
    "NEW": 8,
    "EXCELLENT": 7,
    "GOOD": 5,
    "FAIR": 3,
}


# Convert an optional datetime into naive UTC for consistent comparisons.
def _to_naive_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is not None:
        return dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


# Compute great-circle Haversine distance in kilometers between two coordinates.
def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    earth_radius_km = 6371.0
    d_lat = math.radians(lat2 - lat1)
    d_lon = math.radians(lon2 - lon1)
    a = (
        math.sin(d_lat / 2) ** 2
        + math.cos(math.radians(lat1))
        * math.cos(math.radians(lat2))
        * math.sin(d_lon / 2) ** 2
    )
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return round(earth_radius_km * c, 2)


class RecommendationRequest(StrictCamelModel):
    """Input criteria for the 10-step explainable recommendation pipeline."""

    crop: str | None = Field(default=None, max_length=120)
    operation_keyword: str | None = Field(default=None, max_length=120)
    category_slug: str | None = Field(default=None, max_length=120)
    location: str | None = Field(default=None, max_length=120)
    state_code: str | None = Field(default=None, max_length=10)
    district: str | None = Field(default=None, max_length=100)
    postal_code: str | None = Field(default=None, pattern=r"^\d{6}$")
    latitude: float | None = Field(default=None, ge=-90.0, le=90.0)
    longitude: float | None = Field(default=None, ge=-180.0, le=180.0)
    start_at: datetime | None = None
    end_at: datetime | None = None
    rental_days: int | None = Field(default=None, ge=1, le=365)
    rental_hours: int | None = Field(default=None, ge=1, le=240)
    rental_model: Literal["HOURLY", "DAILY", "BOTH"] | None = None
    driver_required: bool | None = None
    max_price_per_day: Decimal | None = Field(default=None, gt=Decimal("0.00"))
    max_price_per_hour: Decimal | None = Field(default=None, gt=Decimal("0.00"))
    include_unavailable_alternatives: bool = True
    allow_out_of_state: bool = False
    limit: int = Field(default=20, ge=1, le=50)

    @field_validator("rental_model", mode="before")
    @classmethod
    def _normalize_rental_model(cls, v: object) -> object:
        if isinstance(v, str):
            return v.strip().upper()
        return v

    @model_validator(mode="after")
    # Validate paired date range and coordinate fields on recommendation requests.
    def validate_dates_and_coords(self) -> RecommendationRequest:
        if self.start_at is not None or self.end_at is not None:
            if self.start_at is None or self.end_at is None:
                raise ValueError("Both startAt and endAt must be supplied together.")
            if _to_naive_utc(self.end_at) <= _to_naive_utc(self.start_at):  # type: ignore[operator]
                raise ValueError("endAt must be strictly after startAt.")
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("Both latitude and longitude must be supplied together.")
        return self


class RecommendedCategoryItem(CamelModel):
    category_id: int
    category_name: str
    category_slug: str
    is_recommended: bool
    priority: int
    is_direct_match: bool
    matched_operations: list[str] = Field(default_factory=list)


class ScoreBreakdown(CamelModel):
    """Explicit deterministic 100-point ranking rubric (not a confidence score)."""

    agronomic_fit_score: int
    proximity_score: int
    budget_fit_score: int
    quality_score: int
    total_score: int
    score_type: Literal["DETERMINISTIC_RANKING_RUBRIC"] = "DETERMINISTIC_RANKING_RUBRIC"


class RecommendedEquipmentItem(CamelModel):
    equipment_id: int
    equipment_name: str
    slug: str
    category_id: int
    category_name: str
    category_slug: str
    brand: str | None = None
    model: str | None = None
    condition: str
    rental_model: str = "DAILY"
    rental_price_per_day: Decimal
    rental_price_per_hour: Decimal | None = None
    security_deposit: Decimal
    minimum_rental_days: int
    maximum_rental_days: int | None = None
    minimum_rental_hours: int = 1
    maximum_rental_hours: int | None = None
    driver_included: bool = False
    fuel_included: bool = False
    transportation_included: bool = False
    service_area: str | None = None
    operating_hours_start: str | None = None
    operating_hours_end: str | None = None
    district_name: str
    state_code: str
    state_name: str
    postal_code: str
    location_match_tier: str
    distance_km: float | None = None
    availability_status: Literal[
        "AVAILABLE",
        "UNAVAILABLE_FOR_DATES",
        "CURRENTLY_BLOCKED_OR_ONGOING",
        "DATES_NOT_SPECIFIED",
    ]
    immediately_bookable: bool
    conflict_reason: str | None = None
    pricing_summary: PricingBreakdown
    score_breakdown: ScoreBreakdown
    average_rating: float | None = None
    review_count: int = 0
    reasons: list[str] = Field(default_factory=list)


class RecommendationResponse(CamelModel):
    crop_resolved: str | None = None
    operations_matched: list[str] = Field(default_factory=list)
    recommended_categories: list[RecommendedCategoryItem] = Field(default_factory=list)
    recommendations: list[RecommendedEquipmentItem] = Field(default_factory=list)
    unavailable_alternatives: list[RecommendedEquipmentItem] = Field(default_factory=list)
    total_candidates_evaluated: int = 0
    limitations: list[str] = Field(default_factory=list)
    pipeline_steps_executed: list[str] = Field(default_factory=list)


@dataclass
class _CategoryMeta:
    category_id: int
    category_name: str
    category_slug: str
    is_recommended: bool
    priority: int
    is_direct_match: bool
    matched_operations: list[str]


# Run the 10-step explainable equipment recommendation pipeline over AgriRentDB.
def recommend_equipment(
    db: Session,
    req: RecommendationRequest,
    settings: Settings | None = None,
) -> RecommendationResponse:
    """Execute the 10-step explainable equipment recommendation pipeline over AgriRentDB."""
    cfg = settings or get_settings()
    search_radius_km = float(getattr(cfg, "DEFAULT_SEARCH_RADIUS_KM", DEFAULT_SEARCH_RADIUS_KM))
    limitations: list[str] = []
    pipeline_steps: list[str] = []

    # ── Step 1: Input Validation & Date/Duration Normalization ────────────────
    start_utc = _to_naive_utc(req.start_at)
    end_utc = _to_naive_utc(req.end_at)
    dates_specified = start_utc is not None and end_utc is not None
    effective_rental_days = (
        derive_rental_days(rental_days=req.rental_days, start_at=start_utc, end_at=end_utc)
        if (dates_specified or req.rental_days is not None)
        else 1
    )
    effective_rental_hours = (
        derive_rental_hours(rental_hours=req.rental_hours, start_at=start_utc, end_at=end_utc)
        if (dates_specified or req.rental_hours is not None)
        else 1
    )
    if not dates_specified:
        limitations.append(
            "Rental start/end dates were not specified; listings cannot be marked "
            "immediately bookable until dates are checked for conflicts."
        )
    pipeline_steps.append("1. Validated request filters and normalized rental duration")

    # ── Step 2: Crop & Operation Resolution (agri.Crops, agri.CropOperations) ─
    crop_resolved: str | None = None
    matched_operations: list[CropOperation] = []
    operations_matched_names: list[str] = []

    if req.crop:
        crop_term = req.crop.strip().lower()
        crop_row = db.execute(
            select(Crop)
            .where(Crop.IsActive == True, func.lower(Crop.CropName).contains(crop_term))  # noqa: E712
            .order_by(Crop.CropId.asc())
        ).scalars().first()

        if crop_row is None:
            limitations.append(
                f"Crop '{req.crop}' is not among the seeded agri.Crops records; "
                "proceeding without crop-specific operation mappings."
            )
        else:
            crop_resolved = crop_row.CropName
            all_crop_ops = db.execute(
                select(CropOperation)
                .where(CropOperation.CropId == crop_row.CropId, CropOperation.IsActive == True)  # noqa: E712
                .order_by(CropOperation.SequenceOrder.asc())
            ).scalars().all()

            if req.operation_keyword:
                op_term = req.operation_keyword.strip().lower()
                filtered_ops = [
                    op
                    for op in all_crop_ops
                    if op_term in op.OperationCode.lower()
                    or op_term in op.OperationName.lower()
                    or (op.Description is not None and op_term in op.Description.lower())
                ]
                if filtered_ops:
                    matched_operations = list(filtered_ops)
                else:
                    matched_operations = list(all_crop_ops)
                    limitations.append(
                        f"No operation matching '{req.operation_keyword}' found for {crop_resolved}; "
                        "showing all active crop operations instead."
                    )
            else:
                matched_operations = list(all_crop_ops)

            operations_matched_names = [
                f"{op.OperationName} ({op.OperationCode})" for op in matched_operations
            ]
    elif req.operation_keyword:
        op_term = req.operation_keyword.strip().lower()
        matched_operations = list(
            db.execute(
                select(CropOperation)
                .where(
                    CropOperation.IsActive == True,  # noqa: E712
                    or_(
                        func.lower(CropOperation.OperationCode).contains(op_term),
                        func.lower(CropOperation.OperationName).contains(op_term),
                    ),
                )
                .order_by(CropOperation.SequenceOrder.asc())
            ).scalars()
        )
        operations_matched_names = list(
            dict.fromkeys(f"{op.OperationName} ({op.OperationCode})" for op in matched_operations)
        )
    pipeline_steps.append("2. Resolved crop and agronomic operation sequence from agri.*")

    # ── Step 3: Category Mapping & Hierarchy Expansion ────────────────────────
    category_meta_map: dict[int, _CategoryMeta] = {}

    if matched_operations:
        op_ids = [op.CropOperationId for op in matched_operations]
        op_name_by_id = {op.CropOperationId: op.OperationName for op in matched_operations}
        mappings = db.execute(
            select(
                OperationEquipmentCategory.CropOperationId,
                OperationEquipmentCategory.CategoryId,
                OperationEquipmentCategory.IsRecommended,
                OperationEquipmentCategory.Priority,
                EquipmentCategory.CategoryName,
                EquipmentCategory.CategorySlug,
            )
            .join(
                EquipmentCategory,
                EquipmentCategory.CategoryId == OperationEquipmentCategory.CategoryId,
            )
            .where(
                OperationEquipmentCategory.CropOperationId.in_(op_ids),
                EquipmentCategory.IsActive == True,  # noqa: E712
            )
            .order_by(OperationEquipmentCategory.Priority.asc())
        ).all()

        for row in mappings:
            op_label = op_name_by_id.get(row.CropOperationId, "Crop Operation")
            existing = category_meta_map.get(row.CategoryId)
            if existing is None:
                category_meta_map[row.CategoryId] = _CategoryMeta(
                    category_id=row.CategoryId,
                    category_name=row.CategoryName,
                    category_slug=row.CategorySlug,
                    is_recommended=bool(row.IsRecommended),
                    priority=int(row.Priority),
                    is_direct_match=True,
                    matched_operations=[op_label],
                )
            else:
                existing.is_recommended = existing.is_recommended or bool(row.IsRecommended)
                existing.priority = min(existing.priority, int(row.Priority))
                if op_label not in existing.matched_operations:
                    existing.matched_operations.append(op_label)

    # Direct category_slug filter or expansion
    requested_category_ids: set[int] = set()
    if req.category_slug:
        slug_lower = req.category_slug.strip().lower()
        direct_cat = db.execute(
            select(EquipmentCategory).where(
                EquipmentCategory.IsActive == True,  # noqa: E712
                or_(
                    func.lower(EquipmentCategory.CategorySlug) == slug_lower,
                    func.lower(EquipmentCategory.CategoryName).contains(slug_lower),
                ),
            )
        ).scalars().first()
        if direct_cat is None:
            limitations.append(
                f"Equipment category '{req.category_slug}' was not found among active categories."
            )
        else:
            requested_category_ids.add(direct_cat.CategoryId)
            if direct_cat.CategoryId not in category_meta_map:
                category_meta_map[direct_cat.CategoryId] = _CategoryMeta(
                    category_id=direct_cat.CategoryId,
                    category_name=direct_cat.CategoryName,
                    category_slug=direct_cat.CategorySlug,
                    is_recommended=True,
                    priority=1,
                    is_direct_match=True,
                    matched_operations=["Direct category filter"],
                )
            # Expand child subcategories under requested parent
            child_cats = db.execute(
                select(EquipmentCategory).where(
                    EquipmentCategory.ParentCategoryId == direct_cat.CategoryId,
                    EquipmentCategory.IsActive == True,  # noqa: E712
                )
            ).scalars().all()
            for child in child_cats:
                requested_category_ids.add(child.CategoryId)
                if child.CategoryId not in category_meta_map:
                    category_meta_map[child.CategoryId] = _CategoryMeta(
                        category_id=child.CategoryId,
                        category_name=child.CategoryName,
                        category_slug=child.CategorySlug,
                        is_recommended=True,
                        priority=2,
                        is_direct_match=False,
                        matched_operations=[f"Subcategory of {direct_cat.CategoryName}"],
                    )
    elif category_meta_map:
        # Expand parent categories in crop-operation mappings to include active child subcategories
        parent_ids = list(category_meta_map.keys())
        child_cats = db.execute(
            select(EquipmentCategory).where(
                EquipmentCategory.ParentCategoryId.in_(parent_ids),
                EquipmentCategory.IsActive == True,  # noqa: E712
            )
        ).scalars().all()
        for child in child_cats:
            if child.CategoryId not in category_meta_map and child.ParentCategoryId is not None:
                parent_meta = category_meta_map[child.ParentCategoryId]
                category_meta_map[child.CategoryId] = _CategoryMeta(
                    category_id=child.CategoryId,
                    category_name=child.CategoryName,
                    category_slug=child.CategorySlug,
                    is_recommended=parent_meta.is_recommended,
                    priority=parent_meta.priority + 1,
                    is_direct_match=False,
                    matched_operations=list(parent_meta.matched_operations),
                )

    recommended_categories = sorted(
        [
            RecommendedCategoryItem(
                category_id=m.category_id,
                category_name=m.category_name,
                category_slug=m.category_slug,
                is_recommended=m.is_recommended,
                priority=m.priority,
                is_direct_match=m.is_direct_match,
                matched_operations=m.matched_operations,
            )
            for m in category_meta_map.values()
        ],
        key=lambda c: (not c.is_direct_match, not c.is_recommended, c.priority, c.category_id),
    )
    pipeline_steps.append("3. Mapped operation-to-category priorities and expanded category hierarchy")

    # Determine target category filter for Equipment query
    if requested_category_ids:
        target_category_ids: list[int] | None = sorted(requested_category_ids)
    elif category_meta_map:
        target_category_ids = sorted(category_meta_map.keys())
    else:
        target_category_ids = None

    # If user explicitly supplied a category_slug that didn't exist, no listings can match it
    if req.category_slug and not requested_category_ids:
        pipeline_steps.extend(
            [
                "4. Skipped listing gate (requested category not found)",
                "5. Skipped duration filter",
                "6. Skipped availability conflict verification",
                "7. Skipped location scoring",
                "8. Skipped budget pricing alignment",
                "9. Skipped ranking",
                "10. Returned explainable empty result with limitations",
            ]
        )
        return RecommendationResponse(
            crop_resolved=crop_resolved,
            operations_matched=operations_matched_names,
            recommended_categories=recommended_categories,
            recommendations=[],
            unavailable_alternatives=[],
            total_candidates_evaluated=0,
            limitations=limitations,
            pipeline_steps_executed=pipeline_steps,
        )

    # ── Step 4: Listing Eligibility Gate (Status='PUBLISHED', IsVerified=1) ───
    stmt = (
        select(
            Equipment,
            EquipmentCategory.CategoryName,
            EquipmentCategory.CategorySlug,
            Address,
            District.DistrictName,
            State.StateCode,
            State.StateName,
        )
        .join(EquipmentCategory, EquipmentCategory.CategoryId == Equipment.CategoryId)
        .join(Address, Address.AddressId == Equipment.AddressId)
        .join(District, District.DistrictId == Address.DistrictId)
        .join(State, State.StateId == District.StateId)
        .where(
            Equipment.Status == "PUBLISHED",
            Equipment.IsVerified == True,  # noqa: E712
            EquipmentCategory.IsActive == True,  # noqa: E712
            Address.IsActive == True,  # noqa: E712
        )
    )
    if target_category_ids is not None:
        stmt = stmt.where(Equipment.CategoryId.in_(target_category_ids))

    candidate_rows = db.execute(stmt).all()
    pipeline_steps.append(
        f"4. Applied listing eligibility gate (PUBLISHED + IsVerified=1): {len(candidate_rows)} candidate(s)"
    )

    # ── Step 5: Rental Model, Driver & Duration Bounds Check ──────────────────
    duration_eligible_rows = []
    duration_excluded_count = 0
    rental_model_excluded_count = 0
    driver_excluded_count = 0
    for row in candidate_rows:
        equip: Equipment = row[0]
        eq_model = (getattr(equip, "RentalModel", None) or "DAILY").upper()
        eq_hourly_rate = getattr(equip, "RentalPricePerHour", None)
        eq_driver = bool(getattr(equip, "DriverIncluded", False))

        if req.rental_model == "HOURLY":
            if eq_model not in {"HOURLY", "BOTH"} or eq_hourly_rate is None or eq_hourly_rate <= 0:
                rental_model_excluded_count += 1
                continue
        elif req.rental_model == "DAILY":
            if eq_model not in {"DAILY", "BOTH"}:
                rental_model_excluded_count += 1
                continue

        if req.driver_required is True and not eq_driver:
            driver_excluded_count += 1
            continue
        if req.driver_required is False and eq_driver:
            driver_excluded_count += 1
            continue

        use_hourly_bounds = req.rental_model == "HOURLY" or (
            req.rental_hours is not None and req.rental_days is None and eq_model in {"HOURLY", "BOTH"}
        )
        if use_hourly_bounds:
            if req.rental_hours is not None or dates_specified:
                min_h = int(getattr(equip, "MinimumRentalHours", 1) or 1)
                max_h = getattr(equip, "MaximumRentalHours", None)
                if effective_rental_hours < min_h:
                    duration_excluded_count += 1
                    continue
                if max_h is not None and effective_rental_hours > int(max_h):
                    duration_excluded_count += 1
                    continue
        else:
            if req.rental_days is not None or dates_specified:
                if effective_rental_days < equip.MinimumRentalDays:
                    duration_excluded_count += 1
                    continue
                if equip.MaximumRentalDays is not None and effective_rental_days > equip.MaximumRentalDays:
                    duration_excluded_count += 1
                    continue
        duration_eligible_rows.append(row)

    if rental_model_excluded_count > 0:
        limitations.append(
            f"Excluded {rental_model_excluded_count} listing(s) not supporting rentalModel={req.rental_model}."
        )
    if driver_excluded_count > 0:
        limitations.append(
            f"Excluded {driver_excluded_count} listing(s) not matching driverRequired={req.driver_required}."
        )
    if duration_excluded_count > 0:
        limitations.append(
            f"Excluded {duration_excluded_count} listing(s) outside minimum/maximum rental duration bounds."
        )
    pipeline_steps.append("5. Verified rental model, driver availability, and duration bounds")

    candidate_ids = [row[0].EquipmentId for row in duration_eligible_rows]

    # ── Step 6: Availability Conflict Filter (Bookings + AvailabilityBlocks) ──
    conflict_reasons_by_eq: dict[int, str] = {}
    if candidate_ids:
        now_utc = datetime.now(timezone.utc).replace(tzinfo=None)
        window_start = start_utc or now_utc
        window_end = end_utc or window_start

        block_stmt = select(EquipmentAvailabilityBlock).where(
            EquipmentAvailabilityBlock.EquipmentId.in_(candidate_ids)
        )
        booking_stmt = select(Booking).where(
            Booking.EquipmentId.in_(candidate_ids),
            Booking.Status.in_(BLOCKING_BOOKING_STATUSES),
            or_(
                Booking.Status != "PENDING",
                Booking.HoldExpiresAt.is_(None),
                Booking.HoldExpiresAt > now_utc,
            ),
        )

        if dates_specified:
            block_stmt = block_stmt.where(
                and_(
                    EquipmentAvailabilityBlock.StartAt < window_end,
                    EquipmentAvailabilityBlock.EndAt > window_start,
                )
            )
            booking_stmt = booking_stmt.where(
                and_(
                    Booking.StartAt < window_end,
                    Booking.EndAt > window_start,
                )
            )
        else:
            block_stmt = block_stmt.where(
                and_(
                    EquipmentAvailabilityBlock.StartAt <= window_start,
                    EquipmentAvailabilityBlock.EndAt >= window_start,
                )
            )
            booking_stmt = booking_stmt.where(
                Booking.StartAt <= window_start,
                Booking.EndAt >= window_start,
            )

        for blk in db.execute(block_stmt).scalars().all():
            conflict_reasons_by_eq.setdefault(
                blk.EquipmentId,
                f"Blocked by {blk.BlockType} window ({blk.StartAt.isoformat()} to {blk.EndAt.isoformat()})",
            )

        for bkg in db.execute(booking_stmt).scalars().all():
            conflict_reasons_by_eq.setdefault(
                bkg.EquipmentId,
                f"Overlaps {bkg.Status} booking {bkg.BookingNumber} "
                f"({bkg.StartAt.isoformat()} to {bkg.EndAt.isoformat()})",
            )

    pipeline_steps.append(
        "6. Checked market.EquipmentAvailabilityBlocks and active booking.Bookings for conflicts"
    )

    # Fetch verified review aggregates for candidate equipment
    review_stats: dict[int, tuple[float, int]] = {}
    if candidate_ids:
        rev_rows = db.execute(
            select(
                Review.EquipmentId,
                func.avg(Review.Rating * 1.0).label("avg_rating"),
                func.count(Review.ReviewId).label("cnt"),
            )
            .where(Review.EquipmentId.in_(candidate_ids), Review.IsVisible == True)  # noqa: E712
            .group_by(Review.EquipmentId)
        ).all()
        for rev in rev_rows:
            review_stats[rev.EquipmentId] = (round(float(rev.avg_rating), 2), int(rev.cnt))

    # ── Steps 7, 8, 9, 10: Location, Pricing, Ranking, Explainable Assembly ───
    target_district_lower = (req.district or req.location or "").strip().lower()
    target_state_upper = (req.state_code or "").strip().upper()
    target_postal = (req.postal_code or "").strip()
    has_location_filter = bool(target_district_lower or target_state_upper or target_postal)

    recommendations: list[RecommendedEquipmentItem] = []
    unavailable_alternatives: list[RecommendedEquipmentItem] = []
    over_budget_count = 0

    for row in duration_eligible_rows:
        equip = row[0]
        cat_name: str = row[1]
        cat_slug: str = row[2]
        addr: Address = row[3]
        district_name: str = row[4]
        state_code: str = row[5]
        state_name: str = row[6]

        # Step 7: Geographic location & Haversine proximity
        if target_postal and addr.PostalCode == target_postal:
            loc_tier = "SAME_POSTAL_CODE"
        elif target_district_lower and (
            district_name.lower() == target_district_lower
            or target_district_lower in district_name.lower()
            or (addr.Locality and target_district_lower in addr.Locality.lower())
        ):
            loc_tier = "SAME_DISTRICT"
        elif target_state_upper and state_code.upper() == target_state_upper:
            loc_tier = "SAME_STATE"
        elif target_district_lower and target_district_lower == state_name.lower():
            loc_tier = "SAME_STATE"
        elif has_location_filter:
            loc_tier = "OTHER_STATE"
            if not req.allow_out_of_state:
                continue
        else:
            loc_tier = "UNSPECIFIED"

        distance_km: float | None = None
        if (
            req.latitude is not None
            and req.longitude is not None
            and addr.Latitude is not None
            and addr.Longitude is not None
        ):
            distance_km = _haversine_km(
                req.latitude,
                req.longitude,
                float(addr.Latitude),
                float(addr.Longitude),
            )

        # Step 8: Budget & Deterministic Cost Alignment
        eq_model = (getattr(equip, "RentalModel", None) or "DAILY").upper()
        eq_hourly_rate = getattr(equip, "RentalPricePerHour", None)
        eq_driver = bool(getattr(equip, "DriverIncluded", False))

        if req.max_price_per_hour is not None:
            if eq_hourly_rate is None or eq_hourly_rate > req.max_price_per_hour:
                over_budget_count += 1
                continue
        if req.max_price_per_day is not None and equip.RentalPricePerDay > req.max_price_per_day:
            over_budget_count += 1
            continue

        use_hourly_pricing = (
            (req.rental_model == "HOURLY" or (req.rental_hours is not None and req.rental_days is None))
            and eq_model in {"HOURLY", "BOTH"}
            and eq_hourly_rate is not None
            and eq_hourly_rate > 0
        )
        pricing_summary = calculate_rental_cost(
            rental_price_per_day=equip.RentalPricePerDay,
            rental_days=effective_rental_days,
            rental_type="hourly" if use_hourly_pricing else "daily",
            hourly_rate=eq_hourly_rate if use_hourly_pricing else None,
            rental_hours=effective_rental_hours if use_hourly_pricing else None,
            driver_included=eq_driver,
            transportation_charge=Decimal(str(getattr(equip, "TransportationCharge", Decimal("0.00")) or Decimal("0.00"))),
            fuel_charge=Decimal(str(getattr(equip, "FuelCharge", Decimal("0.00")) or Decimal("0.00"))),
            additional_charges=Decimal(str(getattr(equip, "AdditionalHourlyCharge", Decimal("0.00")) or Decimal("0.00"))) if use_hourly_pricing else Decimal("0.00"),
            security_deposit=equip.SecurityDeposit,
            price_source="DATABASE_LISTING",
            settings=cfg,
        )

        # Step 9: Deterministic 100-point ranking rubric
        cat_meta = category_meta_map.get(equip.CategoryId)
        if cat_meta is not None:
            base_agro = 30 if cat_meta.is_recommended else 18
            priority_bonus = max(0, 10 - (cat_meta.priority - 1) * 3)
            if not cat_meta.is_direct_match:
                priority_bonus = max(0, priority_bonus - 4)
            agronomic_fit_score = min(40, base_agro + priority_bonus)
        else:
            agronomic_fit_score = 20

        if loc_tier == "SAME_POSTAL_CODE":
            proximity_score = 30
        elif loc_tier == "SAME_DISTRICT":
            proximity_score = 26
        elif loc_tier == "SAME_STATE":
            proximity_score = 18
        elif loc_tier == "UNSPECIFIED":
            proximity_score = 15
        else:
            proximity_score = 6

        if distance_km is not None:
            decay = max(0.0, 1.0 - (distance_km / search_radius_km))
            proximity_score = min(30, int(round(proximity_score * 0.6 + decay * 12)))

        if req.max_price_per_hour is not None and eq_hourly_rate is not None and req.max_price_per_hour > 0:
            ratio = float(eq_hourly_rate / req.max_price_per_hour)
            budget_fit_score = max(3, min(15, int(round((1.2 - ratio) * 15))))
        elif req.max_price_per_day is not None and req.max_price_per_day > 0:
            ratio = float(equip.RentalPricePerDay / req.max_price_per_day)
            budget_fit_score = max(3, min(15, int(round((1.2 - ratio) * 15))))
        else:
            budget_fit_score = 10

        avg_rating, rev_count = review_stats.get(equip.EquipmentId, (None, 0))
        condition_pts = _CONDITION_WEIGHTS.get(equip.Condition, 4)
        if avg_rating is not None and rev_count >= 3:
            rating_pts = int(round((avg_rating / 5.0) * 7))
        else:
            # Neutral baseline when < 3 verified reviews; never fabricate high ratings
            rating_pts = 4
        quality_score = min(15, condition_pts + rating_pts)

        total_score = agronomic_fit_score + proximity_score + budget_fit_score + quality_score
        score_breakdown = ScoreBreakdown(
            agronomic_fit_score=agronomic_fit_score,
            proximity_score=proximity_score,
            budget_fit_score=budget_fit_score,
            quality_score=quality_score,
            total_score=total_score,
        )

        # Availability determination (Step 6 hard rule)
        conflict_reason = conflict_reasons_by_eq.get(equip.EquipmentId)
        if conflict_reason is not None:
            avail_status: Literal[
                "AVAILABLE",
                "UNAVAILABLE_FOR_DATES",
                "CURRENTLY_BLOCKED_OR_ONGOING",
                "DATES_NOT_SPECIFIED",
            ] = (
                "UNAVAILABLE_FOR_DATES"
                if dates_specified
                else "CURRENTLY_BLOCKED_OR_ONGOING"
            )
            immediately_bookable = False
        elif dates_specified:
            avail_status = "AVAILABLE"
            immediately_bookable = True
        else:
            avail_status = "DATES_NOT_SPECIFIED"
            immediately_bookable = False

        # Step 10: Explainable human-readable reasons
        reasons: list[str] = ["Published and verified listing in AgriRentDB."]
        if crop_resolved and cat_meta is not None:
            ops_str = ", ".join(cat_meta.matched_operations[:2])
            reasons.append(
                f"Category '{cat_name}' supports {crop_resolved} ({ops_str}; priority {cat_meta.priority})."
            )
        elif req.category_slug:
            reasons.append(f"Matches requested equipment category '{cat_name}'.")

        if loc_tier in {"SAME_POSTAL_CODE", "SAME_DISTRICT"}:
            reasons.append(f"Located in {district_name}, {state_code} ({loc_tier.replace('_', ' ').lower()}).")
        elif loc_tier == "SAME_STATE":
            reasons.append(f"Located in {district_name}, {state_code} (same state match).")
        else:
            reasons.append(f"Located in {district_name}, {state_code}.")

        if req.max_price_per_hour is not None and eq_hourly_rate is not None:
            reasons.append(
                f"Owner hourly rate INR {eq_hourly_rate}/hr is within budget of INR {req.max_price_per_hour}/hr."
            )
        elif req.max_price_per_day is not None:
            reasons.append(
                f"Owner daily rate INR {equip.RentalPricePerDay}/day is within budget of INR {req.max_price_per_day}/day."
            )
        elif use_hourly_pricing and eq_hourly_rate is not None:
            reasons.append(f"Owner-listed hourly rate is INR {eq_hourly_rate}/hr ({'with driver' if eq_driver else 'without driver'}).")
        else:
            reasons.append(f"Owner-listed daily rate is INR {equip.RentalPricePerDay}/day ({'with driver' if eq_driver else 'without driver'}).")

        if conflict_reason is not None:
            reasons.append(f"Not bookable: {conflict_reason}.")
        elif dates_specified:
            reasons.append(
                "No overlapping bookings or availability blocks found for requested dates."
            )
        else:
            reasons.append("Select rental start and end dates to verify real-time slot availability.")

        item = RecommendedEquipmentItem(
            equipment_id=equip.EquipmentId,
            equipment_name=equip.EquipmentName,
            slug=equip.Slug,
            category_id=equip.CategoryId,
            category_name=cat_name,
            category_slug=cat_slug,
            brand=equip.Brand,
            model=equip.Model,
            condition=equip.Condition,
            rental_model=eq_model,
            rental_price_per_day=equip.RentalPricePerDay,
            rental_price_per_hour=eq_hourly_rate,
            security_deposit=equip.SecurityDeposit,
            minimum_rental_days=equip.MinimumRentalDays,
            maximum_rental_days=equip.MaximumRentalDays,
            minimum_rental_hours=int(getattr(equip, "MinimumRentalHours", 1) or 1),
            maximum_rental_hours=getattr(equip, "MaximumRentalHours", None),
            driver_included=eq_driver,
            fuel_included=bool(getattr(equip, "FuelIncluded", False)),
            transportation_included=bool(getattr(equip, "TransportationIncluded", False)),
            service_area=getattr(equip, "ServiceArea", None),
            operating_hours_start=getattr(equip, "OperatingHoursStart", None),
            operating_hours_end=getattr(equip, "OperatingHoursEnd", None),
            district_name=district_name,
            state_code=state_code,
            state_name=state_name,
            postal_code=addr.PostalCode,
            location_match_tier=loc_tier,
            distance_km=distance_km,
            availability_status=avail_status,
            immediately_bookable=immediately_bookable,
            conflict_reason=conflict_reason,
            pricing_summary=pricing_summary,
            score_breakdown=score_breakdown,
            average_rating=avg_rating,
            review_count=rev_count,
            reasons=reasons,
        )

        if conflict_reason is not None:
            if req.include_unavailable_alternatives:
                unavailable_alternatives.append(item)
        else:
            recommendations.append(item)

    if over_budget_count > 0:
        if req.max_price_per_hour is not None and req.max_price_per_day is not None:
            budget_label = f"maxPricePerHour={req.max_price_per_hour} / maxPricePerDay={req.max_price_per_day}"
        elif req.max_price_per_hour is not None:
            budget_label = f"maxPricePerHour={req.max_price_per_hour}"
        else:
            budget_label = f"maxPricePerDay={req.max_price_per_day}"
        limitations.append(
            f"Filtered out {over_budget_count} listing(s) exceeding {budget_label}."
        )

    # Build deterministic sort tuple prioritizing score, category priority, distance, and price.
    def _sort_key(item: RecommendedEquipmentItem) -> tuple[object, ...]:
        meta = category_meta_map.get(item.category_id)
        prio = meta.priority if meta is not None else 99
        dist = item.distance_km if item.distance_km is not None else 1e9
        return (
            -item.score_breakdown.total_score,
            prio,
            dist,
            item.rental_price_per_day,
            item.equipment_id,
        )

    recommendations.sort(key=_sort_key)
    unavailable_alternatives.sort(key=_sort_key)
    recommendations = recommendations[: req.limit]

    if not recommendations:
        limitations.append(
            "No published, verified, conflict-free equipment listings matched all filters in AgriRentDB."
        )

    pipeline_steps.extend(
        [
            "7. Resolved geographic district/state tier and Haversine distance",
            "8. Computed deterministic pricing breakdown and budget filter",
            "9. Ranked candidates using 100-point deterministic rubric (zero fabricated confidence)",
            "10. Assembled explainable reasons, unavailable alternatives, and honest limitations",
        ]
    )

    return RecommendationResponse(
        crop_resolved=crop_resolved,
        operations_matched=operations_matched_names,
        recommended_categories=recommended_categories,
        recommendations=recommendations,
        unavailable_alternatives=unavailable_alternatives,
        total_candidates_evaluated=len(candidate_rows),
        limitations=limitations,
        pipeline_steps_executed=pipeline_steps,
    )
