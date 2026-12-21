from __future__ import annotations

import base64
import binascii
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
import logging
import math
import re
import time as time_mod
from typing import Any
import uuid

from sqlalchemy import Float, and_, cast, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import AppException
from app.models.auth import User
from app.models.booking import Booking
from app.models.core import Address, District, State
from app.models.engagement import Review
from app.models.market import (
    Equipment,
    EquipmentAvailabilityBlock,
    EquipmentCategory,
    EquipmentImage,
)
from app.repositories.agriculture_repo import AgricultureRepository
from app.repositories.marketplace_repo import MarketplaceRepository
from app.schemas.agriculture import (
    CropItem,
    CropListData,
    CropOperationItem,
    CropOperationsData,
    OperationCategoryMapping,
)
from app.schemas.marketplace import (
    AvailabilityBlockCreateRequest,
    AvailabilityBlockItem,
    BookingRangeItem,
    CategoryItem,
    CategoryListData,
    EquipmentAvailabilityData,
    EquipmentCreateRequest,
    EquipmentDetail,
    EquipmentImageCreateRequest,
    EquipmentImageItem,
    EquipmentListData,
    EquipmentListItem,
    EquipmentSlotAvailabilityData,
    EquipmentUpdateRequest,
    FeaturedReviewItem,
    FeaturedReviewsData,
    OwnerEquipmentListData,
    PaginationMeta,
    ReviewCreateRequest,
    ReviewItem,
)

BLOCKING_BOOKING_STATUSES = ("PENDING", "CONFIRMED", "ONGOING", "DISPUTED")
ACTIVE_RENTAL_STATUSES = ("PENDING", "CONFIRMED", "ONGOING")
logger = logging.getLogger(__name__)


# Return naive UTC datetime rounded to whole seconds for SQL Server DATETIME2(0).
def _utcnow_naive() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)


# Normalize a datetime to naive UTC with zero microseconds.
def _to_utc_naive(dt: datetime) -> datetime:
    if dt.tzinfo is not None:
        dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt.replace(microsecond=0)


# Encode SQL Server rowversion bytes as base64 string.
def _encode_row_version(raw: bytes | None) -> str | None:
    if raw is None:
        return None
    return base64.b64encode(raw).decode("ascii")


# Decode base64 rowVersion header or body token into raw bytes.
def _decode_row_version(token: str) -> bytes:
    cleaned = token.strip().strip('"').strip("'")
    if not cleaned:
        raise AppException(
            code="VALIDATION_ERROR",
            message="rowVersion cannot be empty.",
            status_code=422,
        )
    try:
        decoded = base64.b64decode(cleaned, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise AppException(
            code="VALIDATION_ERROR",
            message="Invalid base64 rowVersion token.",
            status_code=422,
        ) from exc
    if not decoded:
        raise AppException(
            code="VALIDATION_ERROR",
            message="Invalid empty rowVersion token.",
            status_code=422,
        )
    return decoded


# Generate a unique URL-safe equipment slug.
def _generate_unique_slug(db: Session, equipment_name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", equipment_name.lower()).strip("-")[:150] or "equipment"
    for _ in range(5):
        candidate = f"{base}-{uuid.uuid4().hex[:8]}"
        exists_id = db.scalar(select(Equipment.equipment_id).where(Equipment.slug == candidate))
        if exists_id is None:
            return candidate
    return f"{base}-{uuid.uuid4().hex[:12]}"


# Parse ISO date or datetime strings into naive UTC datetimes for DATETIME2(0) comparison.
def _parse_filter_datetime(value: str | date | datetime | None, *, is_end: bool) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return _to_utc_naive(value)
    if isinstance(value, date):
        return datetime.combine(value, time(23, 59, 59) if is_end else time(0, 0, 0))

    raw = value.strip()
    if not raw:
        return None
    if len(raw) == 10 and "T" not in raw and " " not in raw:
        try:
            parsed_date = date.fromisoformat(raw)
        except ValueError as exc:
            raise AppException(
                code="VALIDATION_ERROR",
                message=f"Invalid date format: '{raw}'",
                status_code=422,
                details=[{"field": "query.endDate" if is_end else "query.startDate", "code": "date_parsing", "message": str(exc)}],
            ) from exc
        return datetime.combine(parsed_date, time(23, 59, 59) if is_end else time(0, 0, 0))

    try:
        normalized = raw[:-1] + "+00:00" if raw.endswith("Z") else raw
        dt = datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise AppException(
            code="VALIDATION_ERROR",
            message=f"Invalid datetime format: '{raw}'",
            status_code=422,
            details=[{"field": "query.endDate" if is_end else "query.startDate", "code": "datetime_parsing", "message": str(exc)}],
        ) from exc

    return _to_utc_naive(dt)


# Format human-readable location label from address parts.
def _format_location_label(district_name: str | None, state_name: str | None, locality: str | None = None) -> str:
    parts = [part.strip() for part in (locality, district_name, state_name) if part and part.strip()]
    return ", ".join(parts) if parts else "India"


# Convert joined equipment row dictionary into EquipmentListItem DTO.
def _build_equipment_list_item(row: dict[str, Any]) -> EquipmentListItem:
    eq = row["equipment"]
    cat = row["category"]
    owner = row["owner"]
    address = row["address"]
    district = row["district"]
    state = row["state"]

    owner_name = f"{owner.first_name} {owner.last_name}".strip() or "Equipment Owner"
    location_label = _format_location_label(
        district.district_name,
        state.state_name,
        address.locality or address.village,
    )
    return EquipmentListItem(
        EquipmentId=eq.equipment_id,
        EquipmentName=eq.equipment_name,
        Slug=eq.slug,
        Brand=eq.brand,
        Model=eq.model,
        Condition=eq.condition,
        CategoryId=cat.category_id,
        CategoryName=cat.category_name,
        CategorySlug=cat.category_slug,
        DistrictName=district.district_name,
        StateName=state.state_name,
        LocationLabel=location_label,
        OwnerId=owner.user_id,
        OwnerName=owner_name,
        OwnerVerified=bool(eq.is_verified or owner.is_email_verified),
        RentalPricePerDay=float(eq.rental_price_per_day),
        SecurityDeposit=float(eq.security_deposit),
        MinimumRentalDays=eq.minimum_rental_days,
        MaximumRentalDays=eq.maximum_rental_days,
        RentalModel=(eq.rental_model or "DAILY"),  # type: ignore[arg-type]
        RentalPricePerHour=float(eq.rental_price_per_hour) if eq.rental_price_per_hour is not None else None,
        MinimumRentalHours=int(eq.minimum_rental_hours or 1),
        MaximumRentalHours=eq.maximum_rental_hours,
        DriverIncluded=bool(eq.driver_included),
        FuelIncluded=bool(eq.fuel_included),
        TransportationIncluded=bool(eq.transportation_included),
        AdditionalHourlyCharge=float(eq.additional_hourly_charge or 0),
        TransportationCharge=float(eq.transportation_charge or 0),
        FuelCharge=float(eq.fuel_charge or 0),
        ServiceArea=eq.service_area,
        OperatingHoursStart=eq.operating_hours_start,
        OperatingHoursEnd=eq.operating_hours_end,
        AvailableWeekdays=eq.available_weekdays,
        BookingNoticeHours=int(eq.booking_notice_hours or 0),
        Status=eq.status,
        IsAvailable=eq.status == "PUBLISHED",
        ImageUrl=row.get("image_url"),
        AverageRating=row.get("average_rating"),
        ReviewCount=row.get("review_count", 0),
    )


# Convert joined equipment row dictionary into full EquipmentDetail DTO.
def _build_equipment_detail(row: dict[str, Any]) -> EquipmentDetail:
    base = _build_equipment_list_item(row)
    eq = row["equipment"]
    address = row["address"]
    district = row["district"]
    images = [
        EquipmentImageItem(
            EquipmentImageId=img.equipment_image_id,
            ImageUrl=img.image_url,
            AltText=img.alt_text,
            DisplayOrder=img.display_order,
            IsPrimary=bool(img.is_primary),
        )
        for img in row.get("images", [])
    ]
    return EquipmentDetail(
        **base.model_dump(),
        Description=eq.description,
        ManufacturingYear=eq.manufacturing_year,
        Images=images,
        AddressId=address.address_id,
        AddressLine1=address.address_line1,
        Locality=address.locality,
        Village=address.village,
        PostalCode=address.postal_code,
        DistrictId=district.district_id,
        StateId=district.state_id,
        RowVersion=_encode_row_version(eq.row_version),
        CreatedAt=eq.created_at.isoformat() if eq.created_at else None,
        PublishedAt=eq.published_at.isoformat() if eq.published_at else None,
    )


# Load full equipment row with joins, images, and review stats regardless of status.
def _fetch_equipment_row_any_status(db: Session, equipment_id: int) -> dict[str, Any] | None:
    stmt = (
        select(Equipment, EquipmentCategory, User, Address, District, State)
        .join(EquipmentCategory, Equipment.category_id == EquipmentCategory.category_id)
        .join(User, Equipment.owner_id == User.user_id)
        .join(Address, Equipment.address_id == Address.address_id)
        .join(District, Address.district_id == District.district_id)
        .join(State, District.state_id == State.state_id)
        .where(Equipment.equipment_id == equipment_id)
    )
    row = db.execute(stmt).first()
    if row is None:
        return None
    eq, cat, owner, address, district, state = row
    images = list(
        db.scalars(
            select(EquipmentImage)
            .where(EquipmentImage.equipment_id == eq.equipment_id)
            .order_by(
                EquipmentImage.is_primary.desc(),
                EquipmentImage.display_order.asc(),
                EquipmentImage.equipment_image_id.asc(),
            )
        ).all()
    )
    stats_stmt = (
        select(
            func.avg(cast(Review.rating, Float)).label("avg_rating"),
            func.count(Review.review_id).label("review_count"),
        )
        .where(Review.equipment_id == eq.equipment_id, Review.is_visible == True)  # noqa: E712
    )
    stat_row = db.execute(stats_stmt).first()
    avg_rating = round(float(stat_row[0]), 2) if stat_row and stat_row[0] is not None else None
    review_count = int(stat_row[1] or 0) if stat_row else 0
    return {
        "equipment": eq,
        "category": cat,
        "owner": owner,
        "address": address,
        "district": district,
        "state": state,
        "images": images,
        "image_url": images[0].image_url if images else None,
        "average_rating": avg_rating,
        "review_count": review_count,
    }


class MarketplaceService:
    """Business logic for marketplace catalog, owner listings, availability, reviews, and agriculture."""

    @staticmethod
    # Fetch all active equipment categories with published listing counts.
    def get_categories(db: Session) -> CategoryListData:
        rows = MarketplaceRepository.list_active_categories_with_counts(db)
        items = [
            CategoryItem(
                CategoryId=category.category_id,
                CategoryName=category.category_name,
                CategorySlug=category.category_slug,
                Description=category.description,
                ParentCategoryId=category.parent_category_id,
                equipmentCount=count,
            )
            for category, count in rows
        ]
        return CategoryListData(items=items)

    @staticmethod
    # Search published equipment listings with availability and pagination filters.
    def list_equipment(
        db: Session,
        *,
        q: str | None = None,
        category: str | None = None,
        location: str | None = None,
        start_date: str | date | datetime | None = None,
        end_date: str | date | datetime | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> EquipmentListData:
        start_at = _parse_filter_datetime(start_date, is_end=False)
        end_at = _parse_filter_datetime(end_date, is_end=True)

        if start_at is not None and end_at is not None and end_at < start_at:
            raise AppException(
                code="VALIDATION_ERROR",
                message="endDate must be greater than or equal to startDate",
                status_code=422,
                details=[
                    {
                        "field": "query.endDate",
                        "code": "value_error",
                        "message": "endDate must be greater than or equal to startDate",
                    }
                ],
            )

        rows, total_items = MarketplaceRepository.search_equipment(
            db,
            q=q,
            category=category,
            location=location,
            start_at=start_at,
            end_at=end_at,
            page=page,
            page_size=page_size,
        )
        items = [_build_equipment_list_item(row) for row in rows]
        total_pages = math.ceil(total_items / page_size) if total_items > 0 else 0
        pagination = PaginationMeta(
            page=page,
            pageSize=page_size,
            totalItems=total_items,
            totalPages=total_pages,
            hasNextPage=page < total_pages,
            hasPrevPage=page > 1 and total_pages > 0,
        )
        return EquipmentListData(items=items, pagination=pagination)

    @staticmethod
    # Fetch published equipment detail by ID.
    def get_equipment_detail(db: Session, equipment_id: int) -> EquipmentDetail:
        row = MarketplaceRepository.get_published_equipment_by_id(db, equipment_id)
        if row is None:
            raise AppException(
                code="EQUIPMENT_NOT_FOUND",
                message=f"Equipment {equipment_id} was not found.",
                status_code=404,
            )
        return _build_equipment_detail(row)

    @staticmethod
    # List equipment owned by the authenticated owner with pagination and duration logging.
    def list_owner_equipment(
        db: Session,
        owner_id: int,
        *,
        status: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> OwnerEquipmentListData:
        started_at = time_mod.perf_counter()
        logger.info(
            "list_owner_equipment start owner_id=%s status=%s page=%s page_size=%s",
            owner_id,
            status,
            page,
            page_size,
        )
        rows, total_items = MarketplaceRepository.list_owner_equipment_paginated(
            db,
            owner_id,
            status=status,
            page=page,
            page_size=page_size,
        )
        items = [_build_equipment_detail(row) for row in rows]
        total_pages = math.ceil(total_items / page_size) if total_items > 0 else 0
        pagination = PaginationMeta(
            page=page,
            pageSize=page_size,
            totalItems=total_items,
            totalPages=total_pages,
            hasNextPage=page < total_pages,
            hasPrevPage=page > 1 and total_pages > 0,
        )
        elapsed_ms = (time_mod.perf_counter() - started_at) * 1000.0
        logger.info(
            "list_owner_equipment done owner_id=%s total_items=%s returned=%s duration_ms=%.2f",
            owner_id,
            total_items,
            len(items),
            elapsed_ms,
        )
        return OwnerEquipmentListData(items=items, pagination=pagination)

    @staticmethod
    # Resolve or create a core.Address record for a newly listed equipment item.
    def _resolve_equipment_address(
        db: Session,
        owner_id: int,
        payload: EquipmentCreateRequest,
    ) -> Address:
        if payload.address_id is not None:
            addr = db.scalar(
                select(Address).where(
                    Address.address_id == payload.address_id,
                    Address.is_active == True,  # noqa: E712
                )
            )
            if addr is None:
                raise AppException(
                    code="ADDRESS_NOT_FOUND",
                    message=f"Address {payload.address_id} was not found.",
                    status_code=404,
                )
            if addr.user_id != owner_id:
                raise AppException(
                    code="FORBIDDEN",
                    message="You can only attach your own address to equipment.",
                    status_code=403,
                )
            return addr

        has_inline_parts = any(
            v is not None
            for v in (payload.district_id, payload.address_line1, payload.postal_code, payload.locality)
        )
        if has_inline_parts:
            if not payload.district_id or not payload.address_line1 or not payload.postal_code:
                raise AppException(
                    code="VALIDATION_ERROR",
                    message="districtId, addressLine1, and postalCode are required when addressId is omitted.",
                    status_code=422,
                )
            district = db.scalar(
                select(District).where(
                    District.district_id == payload.district_id,
                    District.is_active == True,  # noqa: E712
                )
            )
            if district is None:
                raise AppException(
                    code="DISTRICT_NOT_FOUND",
                    message=f"District {payload.district_id} was not found.",
                    status_code=404,
                )
            lookup_stmt = select(Address).where(
                Address.user_id == owner_id,
                Address.district_id == payload.district_id,
                Address.address_line1 == payload.address_line1,
                Address.postal_code == payload.postal_code,
                Address.is_active == True,  # noqa: E712
            )
            if payload.locality is not None:
                lookup_stmt = lookup_stmt.where(Address.locality == payload.locality)
            existing = db.scalar(lookup_stmt)
            if existing is not None:
                return existing

            new_addr = Address(
                user_id=owner_id,
                address_type=payload.address_type,
                address_line1=payload.address_line1,
                address_line2=payload.address_line2,
                village=payload.village,
                locality=payload.locality,
                district_id=payload.district_id,
                postal_code=payload.postal_code,
                is_default=False,
                is_active=True,
            )
            db.add(new_addr)
            db.flush()
            return new_addr

        default_addr = db.scalar(
            select(Address)
            .where(Address.user_id == owner_id, Address.is_active == True)  # noqa: E712
            .order_by(Address.is_default.desc(), Address.address_id.desc())
        )
        if default_addr is None:
            raise AppException(
                code="ADDRESS_REQUIRED",
                message="Provide addressId or districtId, addressLine1, and postalCode.",
                status_code=422,
            )
        return default_addr

    @staticmethod
    # Create a new equipment listing and optionally create its location address.
    def create_equipment(
        db: Session,
        owner_id: int,
        payload: EquipmentCreateRequest,
    ) -> EquipmentDetail:
        category = db.scalar(
            select(EquipmentCategory).where(
                EquipmentCategory.category_id == payload.category_id,
                EquipmentCategory.is_active == True,  # noqa: E712
            )
        )
        if category is None:
            raise AppException(
                code="CATEGORY_NOT_FOUND",
                message=f"Category {payload.category_id} was not found.",
                status_code=404,
            )

        address = MarketplaceService._resolve_equipment_address(db, owner_id, payload)
        slug = _generate_unique_slug(db, payload.equipment_name)
        now = _utcnow_naive()

        eq = Equipment(
            owner_id=owner_id,
            category_id=category.category_id,
            address_id=address.address_id,
            equipment_name=payload.equipment_name,
            slug=slug,
            description=payload.description,
            brand=payload.brand,
            model=payload.model,
            manufacturing_year=payload.manufacturing_year,
            condition=payload.condition,
            rental_price_per_day=payload.rental_price_per_day if payload.rental_price_per_day is not None else Decimal("0.00"),
            security_deposit=payload.security_deposit,
            minimum_rental_days=payload.minimum_rental_days,
            maximum_rental_days=payload.maximum_rental_days,
            rental_model=payload.rental_model,
            rental_price_per_hour=payload.rental_price_per_hour,
            minimum_rental_hours=payload.minimum_rental_hours,
            maximum_rental_hours=payload.maximum_rental_hours,
            driver_included=payload.driver_included,
            fuel_included=payload.fuel_included,
            transportation_included=payload.transportation_included,
            additional_hourly_charge=payload.additional_hourly_charge,
            transportation_charge=payload.transportation_charge,
            fuel_charge=payload.fuel_charge,
            service_area=payload.service_area,
            operating_hours_start=payload.operating_hours_start,
            operating_hours_end=payload.operating_hours_end,
            available_weekdays=payload.available_weekdays,
            booking_notice_hours=payload.booking_notice_hours,
            status=payload.status,
            is_verified=False,
            published_at=now if payload.status == "PUBLISHED" else None,
        )
        db.add(eq)
        db.commit()

        row = _fetch_equipment_row_any_status(db, eq.equipment_id)
        if row is None:
            raise AppException(
                code="EQUIPMENT_NOT_FOUND",
                message="Created equipment could not be loaded.",
                status_code=500,
            )
        return _build_equipment_detail(row)

    @staticmethod
    # Update an owner's equipment listing with optional optimistic RowVersion check.
    def update_equipment(
        db: Session,
        equipment_id: int,
        owner_id: int,
        payload: EquipmentUpdateRequest,
        *,
        if_match: str | None = None,
    ) -> EquipmentDetail:
        eq = db.scalar(select(Equipment).where(Equipment.equipment_id == equipment_id))
        if eq is None:
            raise AppException(
                code="EQUIPMENT_NOT_FOUND",
                message=f"Equipment {equipment_id} was not found.",
                status_code=404,
            )
        if eq.owner_id != owner_id:
            raise AppException(
                code="FORBIDDEN",
                message="You do not have permission to modify this equipment.",
                status_code=403,
            )

        version_token = payload.row_version or if_match
        expected_bytes: bytes | None = None
        if version_token is not None:
            expected_bytes = _decode_row_version(version_token)
            if eq.row_version != expected_bytes:
                raise AppException(
                    code="CONCURRENCY_CONFLICT",
                    message="Equipment was modified by another request. Refresh and retry.",
                    status_code=409,
                )

        if payload.category_id is not None:
            cat = db.scalar(
                select(EquipmentCategory).where(
                    EquipmentCategory.category_id == payload.category_id,
                    EquipmentCategory.is_active == True,  # noqa: E712
                )
            )
            if cat is None:
                raise AppException(
                    code="CATEGORY_NOT_FOUND",
                    message=f"Category {payload.category_id} was not found.",
                    status_code=404,
                )

        if payload.address_id is not None:
            addr = db.scalar(
                select(Address).where(
                    Address.address_id == payload.address_id,
                    Address.is_active == True,  # noqa: E712
                )
            )
            if addr is None:
                raise AppException(
                    code="ADDRESS_NOT_FOUND",
                    message=f"Address {payload.address_id} was not found.",
                    status_code=404,
                )
            if addr.user_id != owner_id:
                raise AppException(
                    code="FORBIDDEN",
                    message="You can only assign your own address to equipment.",
                    status_code=403,
                )

        new_min = payload.minimum_rental_days if payload.minimum_rental_days is not None else eq.minimum_rental_days
        new_max = payload.maximum_rental_days if payload.maximum_rental_days is not None else eq.maximum_rental_days
        if new_max is not None and new_max < new_min:
            raise AppException(
                code="VALIDATION_ERROR",
                message="maximumRentalDays must be greater than or equal to minimumRentalDays.",
                status_code=422,
            )

        new_min_hours = (
            payload.minimum_rental_hours if payload.minimum_rental_hours is not None else eq.minimum_rental_hours
        )
        new_max_hours = (
            payload.maximum_rental_hours if payload.maximum_rental_hours is not None else eq.maximum_rental_hours
        )
        if new_max_hours is not None and new_max_hours < new_min_hours:
            raise AppException(
                code="VALIDATION_ERROR",
                message="maximumRentalHours must be greater than or equal to minimumRentalHours.",
                status_code=422,
            )

        effective_model = payload.rental_model if payload.rental_model is not None else (eq.rental_model or "DAILY")
        effective_day_rate = (
            payload.rental_price_per_day if payload.rental_price_per_day is not None else eq.rental_price_per_day
        )
        effective_hour_rate = (
            payload.rental_price_per_hour if payload.rental_price_per_hour is not None else eq.rental_price_per_hour
        )
        if effective_model in ("HOURLY", "BOTH") and (effective_hour_rate is None or effective_hour_rate <= 0):
            raise AppException(
                code="VALIDATION_ERROR",
                message="rentalPricePerHour must be greater than 0 when rentalModel is HOURLY or BOTH.",
                status_code=422,
            )
        if effective_model in ("DAILY", "BOTH") and (effective_day_rate is None or effective_day_rate <= 0):
            raise AppException(
                code="VALIDATION_ERROR",
                message="rentalPricePerDay must be greater than 0 when rentalModel is DAILY or BOTH.",
                status_code=422,
            )

        effective_op_start = (
            payload.operating_hours_start if payload.operating_hours_start is not None else eq.operating_hours_start
        )
        effective_op_end = (
            payload.operating_hours_end if payload.operating_hours_end is not None else eq.operating_hours_end
        )
        if (effective_op_start is None) != (effective_op_end is None):
            raise AppException(
                code="VALIDATION_ERROR",
                message="Both operatingHoursStart and operatingHoursEnd must be set together.",
                status_code=422,
            )
        if effective_op_start is not None and effective_op_end is not None and effective_op_start >= effective_op_end:
            raise AppException(
                code="VALIDATION_ERROR",
                message="operatingHoursStart must be strictly earlier than operatingHoursEnd.",
                status_code=422,
            )

        updates: dict[str, Any] = {}
        field_map = {
            "category_id": "category_id",
            "address_id": "address_id",
            "equipment_name": "equipment_name",
            "description": "description",
            "brand": "brand",
            "model": "model",
            "manufacturing_year": "manufacturing_year",
            "condition": "condition",
            "rental_model": "rental_model",
            "rental_price_per_day": "rental_price_per_day",
            "rental_price_per_hour": "rental_price_per_hour",
            "security_deposit": "security_deposit",
            "minimum_rental_days": "minimum_rental_days",
            "maximum_rental_days": "maximum_rental_days",
            "minimum_rental_hours": "minimum_rental_hours",
            "maximum_rental_hours": "maximum_rental_hours",
            "driver_included": "driver_included",
            "fuel_included": "fuel_included",
            "transportation_included": "transportation_included",
            "additional_hourly_charge": "additional_hourly_charge",
            "transportation_charge": "transportation_charge",
            "fuel_charge": "fuel_charge",
            "service_area": "service_area",
            "operating_hours_start": "operating_hours_start",
            "operating_hours_end": "operating_hours_end",
            "available_weekdays": "available_weekdays",
            "booking_notice_hours": "booking_notice_hours",
            "status": "status",
        }
        for attr, col in field_map.items():
            val = getattr(payload, attr)
            if val is not None:
                updates[col] = val

        now = _utcnow_naive()
        if updates:
            updates["updated_at"] = now
            if updates.get("status") == "PUBLISHED" and eq.published_at is None:
                updates["published_at"] = now

            if expected_bytes is not None:
                stmt = (
                    update(Equipment)
                    .where(
                        Equipment.equipment_id == equipment_id,
                        Equipment.row_version == expected_bytes,
                    )
                    .values(**updates)
                )
                result = db.execute(stmt)
                if result.rowcount == 0:
                    db.rollback()
                    raise AppException(
                        code="CONCURRENCY_CONFLICT",
                        message="Equipment was modified by another request. Refresh and retry.",
                        status_code=409,
                    )
            else:
                for col, val in updates.items():
                    setattr(eq, col, val)

            db.commit()
            db.expire_all()

        row = _fetch_equipment_row_any_status(db, equipment_id)
        if row is None:
            raise AppException(
                code="EQUIPMENT_NOT_FOUND",
                message=f"Equipment {equipment_id} was not found.",
                status_code=404,
            )
        return _build_equipment_detail(row)

    @staticmethod
    # Archive an owner's equipment listing if no active bookings exist.
    def archive_equipment(db: Session, equipment_id: int, owner_id: int) -> dict[str, Any]:
        eq = db.scalar(select(Equipment).where(Equipment.equipment_id == equipment_id))
        if eq is None:
            raise AppException(
                code="EQUIPMENT_NOT_FOUND",
                message=f"Equipment {equipment_id} was not found.",
                status_code=404,
            )
        if eq.owner_id != owner_id:
            raise AppException(
                code="FORBIDDEN",
                message="You do not have permission to archive this equipment.",
                status_code=403,
            )

        active_booking_id = db.scalar(
            select(Booking.booking_id).where(
                Booking.equipment_id == equipment_id,
                Booking.status.in_(ACTIVE_RENTAL_STATUSES),
            )
        )
        if active_booking_id is not None:
            raise AppException(
                code="EQUIPMENT_HAS_ACTIVE_BOOKINGS",
                message="Cannot archive equipment with pending, confirmed, or ongoing bookings.",
                status_code=409,
            )

        eq.status = "ARCHIVED"
        eq.updated_at = _utcnow_naive()
        db.commit()
        return {
            "EquipmentId": eq.equipment_id,
            "Status": eq.status,
            "RowVersion": _encode_row_version(eq.row_version),
        }

    @staticmethod
    # Attach an uploaded image URL and storage key to an owner's equipment listing.
    def attach_equipment_image(
        db: Session,
        equipment_id: int,
        owner_id: int,
        payload: EquipmentImageCreateRequest,
    ) -> EquipmentImageItem:
        eq = db.scalar(select(Equipment).where(Equipment.equipment_id == equipment_id))
        if eq is None:
            raise AppException(
                code="EQUIPMENT_NOT_FOUND",
                message=f"Equipment {equipment_id} was not found.",
                status_code=404,
            )
        if eq.owner_id != owner_id:
            raise AppException(
                code="FORBIDDEN",
                message="You do not have permission to add images to this equipment.",
                status_code=403,
            )

        duplicate_key = db.scalar(
            select(EquipmentImage.equipment_image_id).where(
                EquipmentImage.storage_key == payload.storage_key
            )
        )
        if duplicate_key is not None:
            raise AppException(
                code="DUPLICATE_STORAGE_KEY",
                message="An image with this storageKey already exists.",
                status_code=409,
            )

        if payload.is_primary:
            db.execute(
                update(EquipmentImage)
                .where(
                    EquipmentImage.equipment_id == equipment_id,
                    EquipmentImage.is_primary == True,  # noqa: E712
                )
                .values(is_primary=False)
            )
            db.flush()

        image = EquipmentImage(
            equipment_id=equipment_id,
            image_url=payload.image_url,
            storage_key=payload.storage_key,
            alt_text=payload.alt_text,
            display_order=payload.display_order,
            is_primary=payload.is_primary,
        )
        db.add(image)
        try:
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            raise AppException(
                code="CONFLICT",
                message="Could not attach image due to a uniqueness conflict.",
                status_code=409,
            ) from exc
        db.refresh(image)
        return EquipmentImageItem(
            EquipmentImageId=image.equipment_image_id,
            ImageUrl=image.image_url,
            AltText=image.alt_text,
            DisplayOrder=image.display_order,
            IsPrimary=bool(image.is_primary),
        )

    @staticmethod
    # Return availability blocks and active booked date ranges for an equipment listing.
    def get_equipment_availability(
        db: Session,
        equipment_id: int,
        *,
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> EquipmentAvailabilityData:
        eq_exists = db.scalar(select(Equipment.equipment_id).where(Equipment.equipment_id == equipment_id))
        if eq_exists is None:
            raise AppException(
                code="EQUIPMENT_NOT_FOUND",
                message=f"Equipment {equipment_id} was not found.",
                status_code=404,
            )

        start_at = _parse_filter_datetime(start_date, is_end=False)
        end_at = _parse_filter_datetime(end_date, is_end=True)
        if start_at is not None and end_at is not None and end_at < start_at:
            raise AppException(
                code="VALIDATION_ERROR",
                message="endDate must be greater than or equal to startDate",
                status_code=422,
            )

        now = _utcnow_naive()
        block_filters = [EquipmentAvailabilityBlock.equipment_id == equipment_id]
        booking_filters = [
            Booking.equipment_id == equipment_id,
            or_(
                Booking.status.in_(("CONFIRMED", "ONGOING", "DISPUTED")),
                and_(
                    Booking.status == "PENDING",
                    or_(
                        Booking.hold_expires_at.is_(None),
                        Booking.hold_expires_at > now,
                    ),
                ),
            ),
        ]
        if start_at is not None:
            block_filters.append(EquipmentAvailabilityBlock.end_at > start_at)
            booking_filters.append(Booking.end_at > start_at)
        if end_at is not None:
            block_filters.append(EquipmentAvailabilityBlock.start_at < end_at)
            booking_filters.append(Booking.start_at < end_at)

        blocks = list(
            db.scalars(
                select(EquipmentAvailabilityBlock)
                .where(*block_filters)
                .order_by(EquipmentAvailabilityBlock.start_at.asc())
            ).all()
        )
        bookings = list(
            db.scalars(
                select(Booking)
                .where(*booking_filters)
                .order_by(Booking.start_at.asc())
            ).all()
        )

        return EquipmentAvailabilityData(
            EquipmentId=equipment_id,
            blocks=[
                AvailabilityBlockItem(
                    AvailabilityBlockId=b.availability_block_id,
                    EquipmentId=b.equipment_id,
                    StartAt=b.start_at.isoformat(),
                    EndAt=b.end_at.isoformat(),
                    BlockType=b.block_type,
                    Reason=b.reason,
                    CreatedAt=b.created_at.isoformat() if b.created_at else None,
                )
                for b in blocks
            ],
            bookedRanges=[
                BookingRangeItem(
                    BookingId=bk.booking_id,
                    StartAt=bk.start_at.isoformat(),
                    EndAt=bk.end_at.isoformat(),
                    Status=bk.status,
                )
                for bk in bookings
            ],
        )

    @staticmethod
    # Return date/slot availability for an equipment listing (hourly or daily).
    def get_equipment_slot_availability(
        db: Session,
        equipment_id: int,
        target_date: date | str,
        rental_type: str = "daily",
        duration_hours: int | None = None,
    ) -> EquipmentSlotAvailabilityData:
        try:
            from app.services.booking_service import BookingService

            if hasattr(BookingService, "get_equipment_availability"):
                result = BookingService.get_equipment_availability(
                    db,
                    equipment_id,
                    target_date,
                    rental_type,
                    duration_hours,
                )
                if isinstance(result, EquipmentSlotAvailabilityData):
                    return result
                return EquipmentSlotAvailabilityData.model_validate(result)
        except ImportError:
            pass

        eq = db.scalar(select(Equipment).where(Equipment.equipment_id == equipment_id))
        if eq is None:
            raise AppException(
                code="EQUIPMENT_NOT_FOUND",
                message=f"Equipment {equipment_id} was not found.",
                status_code=404,
            )

        if isinstance(target_date, str):
            try:
                parsed_date = date.fromisoformat(target_date.strip())
            except ValueError as exc:
                raise AppException(
                    code="VALIDATION_ERROR",
                    message=f"Invalid date format: '{target_date}'",
                    status_code=422,
                ) from exc
        else:
            parsed_date = target_date

        norm_type = rental_type.strip().lower() if isinstance(rental_type, str) else "daily"
        if norm_type not in ("hourly", "daily"):
            raise AppException(
                code="VALIDATION_ERROR",
                message="rentalType must be 'hourly' or 'daily'.",
                status_code=422,
            )

        day_start = datetime.combine(parsed_date, time(0, 0, 0))
        day_end = day_start + timedelta(days=1)
        now = _utcnow_naive()

        blocks = list(
            db.scalars(
                select(EquipmentAvailabilityBlock)
                .where(
                    EquipmentAvailabilityBlock.equipment_id == equipment_id,
                    EquipmentAvailabilityBlock.end_at > day_start,
                    EquipmentAvailabilityBlock.start_at < day_end,
                )
                .order_by(EquipmentAvailabilityBlock.start_at.asc())
            ).all()
        )
        bookings = list(
            db.scalars(
                select(Booking)
                .where(
                    Booking.equipment_id == equipment_id,
                    or_(
                        Booking.status.in_(("CONFIRMED", "ONGOING", "DISPUTED")),
                        and_(
                            Booking.status == "PENDING",
                            or_(
                                Booking.hold_expires_at.is_(None),
                                Booking.hold_expires_at > now,
                            ),
                        ),
                    ),
                    Booking.end_at > day_start,
                    Booking.start_at < day_end,
                )
                .order_by(Booking.start_at.asc())
            ).all()
        )

        maintenance_blocks = [
            {
                "startAt": b.start_at.isoformat(),
                "endAt": b.end_at.isoformat(),
                "blockType": b.block_type,
                "reason": b.reason,
            }
            for b in blocks
        ]
        booking_conflicts = [
            {
                "startAt": bk.start_at.isoformat(),
                "endAt": bk.end_at.isoformat(),
                "status": bk.status,
            }
            for bk in bookings
        ]

        op_start_str = eq.operating_hours_start or "06:00"
        op_end_str = eq.operating_hours_end or "20:00"
        op_start_h, op_start_m = (int(x) for x in op_start_str.split(":"))
        op_end_h, op_end_m = (int(x) for x in op_end_str.split(":"))

        available_slots: list[dict[str, Any]] = []
        unavailable_slots: list[dict[str, Any]] = []

        weekday_ok = True
        if eq.available_weekdays:
            allowed = {w.strip().upper()[:3] for w in eq.available_weekdays.split(",") if w.strip()}
            day_abbr = parsed_date.strftime("%a").upper()[:3]
            if allowed and day_abbr not in allowed:
                weekday_ok = False

        if norm_type == "hourly":
            step_hours = max(1, int(duration_hours or eq.minimum_rental_hours or 1))
            cursor = datetime.combine(parsed_date, time(op_start_h, op_start_m))
            op_end_dt = datetime.combine(parsed_date, time(op_end_h, op_end_m))
            notice_cutoff = now + timedelta(hours=int(eq.booking_notice_hours or 0))
            while cursor + timedelta(hours=step_hours) <= op_end_dt:
                slot_end = cursor + timedelta(hours=step_hours)
                has_block = any(b.start_at < slot_end and b.end_at > cursor for b in blocks)
                has_booking = any(bk.start_at < slot_end and bk.end_at > cursor for bk in bookings)
                is_past_or_notice = cursor < notice_cutoff
                slot_info = {
                    "startAt": cursor.isoformat(),
                    "endAt": slot_end.isoformat(),
                    "label": f"{cursor.strftime('%H:%M')} - {slot_end.strftime('%H:%M')}",
                }
                if not weekday_ok or is_past_or_notice or has_block or has_booking:
                    slot_info["reason"] = (
                        "UNAVAILABLE_WEEKDAY"
                        if not weekday_ok
                        else "PAST_OR_NOTICE"
                        if is_past_or_notice
                        else "MAINTENANCE_BLOCK"
                        if has_block
                        else "BOOKED"
                    )
                    unavailable_slots.append(slot_info)
                else:
                    available_slots.append(slot_info)
                cursor += timedelta(hours=1)
            min_dur = int(eq.minimum_rental_hours or 1)
            max_dur = eq.maximum_rental_hours
        else:
            has_block = len(blocks) > 0
            has_booking = len(bookings) > 0
            notice_cutoff = now + timedelta(hours=int(eq.booking_notice_hours or 0))
            is_past_or_notice = day_start < notice_cutoff
            day_slot = {
                "startAt": day_start.isoformat(),
                "endAt": day_end.isoformat(),
                "label": parsed_date.isoformat(),
            }
            if not weekday_ok or is_past_or_notice or has_block or has_booking:
                day_slot["reason"] = (
                    "UNAVAILABLE_WEEKDAY"
                    if not weekday_ok
                    else "PAST_OR_NOTICE"
                    if is_past_or_notice
                    else "MAINTENANCE_BLOCK"
                    if has_block
                    else "BOOKED"
                )
                unavailable_slots.append(day_slot)
            else:
                available_slots.append(day_slot)
            min_dur = int(eq.minimum_rental_days or 1)
            max_dur = eq.maximum_rental_days

        return EquipmentSlotAvailabilityData(
            equipmentId=equipment_id,
            date=parsed_date.isoformat(),
            rentalType=norm_type,  # type: ignore[arg-type]
            durationHours=duration_hours if norm_type == "hourly" else None,
            operatingHours={"start": op_start_str, "end": op_end_str},
            availableSlots=available_slots,
            unavailableSlots=unavailable_slots,
            maintenanceBlocks=maintenance_blocks,
            bookingConflicts=booking_conflicts,
            minimumDuration=min_dur,
            maximumDuration=max_dur,
        )

    @staticmethod
    # Add a maintenance or owner availability block for an equipment listing.
    def create_availability_block(
        db: Session,
        equipment_id: int,
        owner_id: int,
        payload: AvailabilityBlockCreateRequest,
    ) -> AvailabilityBlockItem:
        eq = db.scalar(select(Equipment).where(Equipment.equipment_id == equipment_id))
        if eq is None:
            raise AppException(
                code="EQUIPMENT_NOT_FOUND",
                message=f"Equipment {equipment_id} was not found.",
                status_code=404,
            )
        if eq.owner_id != owner_id:
            raise AppException(
                code="FORBIDDEN",
                message="You do not have permission to block availability for this equipment.",
                status_code=403,
            )

        start_at = _to_utc_naive(payload.start_at)
        end_at = _to_utc_naive(payload.end_at)
        if end_at <= start_at:
            raise AppException(
                code="VALIDATION_ERROR",
                message="endAt must be strictly after startAt.",
                status_code=422,
            )

        overlapping_booking = db.scalar(
            select(Booking.booking_id).where(
                Booking.equipment_id == equipment_id,
                Booking.status.in_(BLOCKING_BOOKING_STATUSES),
                Booking.start_at < end_at,
                Booking.end_at > start_at,
            )
        )
        if overlapping_booking is not None:
            raise AppException(
                code="BOOKING_CONFLICT",
                message="Cannot block dates that overlap with an active booking.",
                status_code=409,
            )

        block = EquipmentAvailabilityBlock(
            equipment_id=equipment_id,
            start_at=start_at,
            end_at=end_at,
            block_type=payload.block_type,
            reason=payload.reason,
            created_by=owner_id,
        )
        db.add(block)
        db.commit()
        db.refresh(block)
        return AvailabilityBlockItem(
            AvailabilityBlockId=block.availability_block_id,
            EquipmentId=block.equipment_id,
            StartAt=block.start_at.isoformat(),
            EndAt=block.end_at.isoformat(),
            BlockType=block.block_type,
            Reason=block.reason,
            CreatedAt=block.created_at.isoformat() if block.created_at else None,
        )

    @staticmethod
    # Delete an owner-created availability block for an equipment listing.
    def delete_availability_block(
        db: Session,
        equipment_id: int,
        block_id: int,
        owner_id: int,
    ) -> dict[str, Any]:
        eq = db.scalar(select(Equipment).where(Equipment.equipment_id == equipment_id))
        if eq is None:
            raise AppException(
                code="EQUIPMENT_NOT_FOUND",
                message=f"Equipment {equipment_id} was not found.",
                status_code=404,
            )
        if eq.owner_id != owner_id:
            raise AppException(
                code="FORBIDDEN",
                message="You do not have permission to modify availability for this equipment.",
                status_code=403,
            )

        block = db.scalar(
            select(EquipmentAvailabilityBlock).where(
                EquipmentAvailabilityBlock.availability_block_id == block_id,
                EquipmentAvailabilityBlock.equipment_id == equipment_id,
            )
        )
        if block is None:
            raise AppException(
                code="AVAILABILITY_BLOCK_NOT_FOUND",
                message=f"Availability block {block_id} was not found.",
                status_code=404,
            )
        if block.block_type == "BOOKING":
            raise AppException(
                code="FORBIDDEN",
                message="Cannot manually remove a booking availability block.",
                status_code=409,
            )

        db.delete(block)
        db.commit()
        return {"AvailabilityBlockId": block_id, "EquipmentId": equipment_id, "deleted": True}

    @staticmethod
    # List featured visible reviews with reviewer and equipment details.
    def get_featured_reviews(db: Session, limit: int = 6) -> FeaturedReviewsData:
        rows = MarketplaceRepository.list_featured_reviews(db, limit=limit)
        items: list[FeaturedReviewItem] = []
        for row in rows:
            review = row["review"]
            reviewer = row["reviewer"]
            equipment = row["equipment"]
            district = row["district"]
            state = row["state"]

            reviewer_name = f"{reviewer.first_name} {reviewer.last_name}".strip() or "Farmer"
            location_label = _format_location_label(district.district_name, state.state_name)
            items.append(
                FeaturedReviewItem(
                    reviewId=str(review.review_id),
                    reviewerName=reviewer_name,
                    locationLabel=location_label,
                    equipmentName=equipment.equipment_name,
                    rating=int(review.rating),
                    title=review.review_title,
                    comment=review.review_comment or "",
                    createdAt=review.created_at.isoformat() if review.created_at else None,
                )
            )
        return FeaturedReviewsData(items=items)

    @staticmethod
    # Create a verified review by the renter of a completed booking without duplicates.
    def create_review(
        db: Session,
        reviewer_id: int,
        payload: ReviewCreateRequest,
    ) -> ReviewItem:
        booking: Booking | None = None

        if payload.booking_id is not None:
            booking = db.scalar(select(Booking).where(Booking.booking_id == payload.booking_id))
            if booking is None:
                raise AppException(
                    code="BOOKING_NOT_FOUND",
                    message=f"Booking {payload.booking_id} was not found.",
                    status_code=404,
                )
            if booking.renter_id != reviewer_id:
                raise AppException(
                    code="FORBIDDEN",
                    message="Only the booking renter can submit a review for this booking.",
                    status_code=403,
                )
            if payload.equipment_id is not None and booking.equipment_id != payload.equipment_id:
                raise AppException(
                    code="VALIDATION_ERROR",
                    message="equipmentId does not match the specified booking.",
                    status_code=422,
                )
            if booking.status != "COMPLETED":
                raise AppException(
                    code="BOOKING_NOT_COMPLETED",
                    message="You can only review a completed booking.",
                    status_code=409,
                )
        else:
            assert payload.equipment_id is not None
            completed_bookings = list(
                db.scalars(
                    select(Booking)
                    .where(
                        Booking.equipment_id == payload.equipment_id,
                        Booking.renter_id == reviewer_id,
                        Booking.status == "COMPLETED",
                    )
                    .order_by(Booking.created_at.desc(), Booking.booking_id.desc())
                ).all()
            )
            if not completed_bookings:
                raise AppException(
                    code="COMPLETED_BOOKING_REQUIRED",
                    message="A completed booking for this equipment is required before reviewing.",
                    status_code=403,
                )
            reviewed_booking_ids = set(
                db.scalars(
                    select(Review.booking_id).where(
                        Review.reviewer_id == reviewer_id,
                        Review.booking_id.in_([b.booking_id for b in completed_bookings]),
                    )
                ).all()
            )
            booking = next((b for b in completed_bookings if b.booking_id not in reviewed_booking_ids), None)
            if booking is None:
                raise AppException(
                    code="DUPLICATE_REVIEW",
                    message="You have already reviewed your completed booking(s) for this equipment.",
                    status_code=409,
                )

        existing_review = db.scalar(
            select(Review.review_id).where(
                Review.booking_id == booking.booking_id,
                Review.reviewer_id == reviewer_id,
            )
        )
        if existing_review is not None:
            raise AppException(
                code="DUPLICATE_REVIEW",
                message="You have already submitted a review for this booking.",
                status_code=409,
            )

        equipment = db.scalar(select(Equipment).where(Equipment.equipment_id == booking.equipment_id))
        if equipment is None:
            raise AppException(
                code="EQUIPMENT_NOT_FOUND",
                message=f"Equipment {booking.equipment_id} was not found.",
                status_code=404,
            )
        if equipment.owner_id == reviewer_id:
            raise AppException(
                code="FORBIDDEN",
                message="Owners cannot review their own equipment.",
                status_code=403,
            )

        review = Review(
            booking_id=booking.booking_id,
            reviewer_id=reviewer_id,
            reviewee_id=equipment.owner_id,
            equipment_id=equipment.equipment_id,
            rating=payload.rating,
            review_title=payload.review_title,
            review_comment=payload.review_comment,
            is_verified=True,
            is_visible=True,
        )
        db.add(review)
        try:
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            raise AppException(
                code="DUPLICATE_REVIEW",
                message="A review already exists for this booking and reviewer.",
                status_code=409,
            ) from exc
        db.refresh(review)
        return ReviewItem(
            reviewId=review.review_id,
            bookingId=review.booking_id,
            equipmentId=review.equipment_id,
            reviewerId=review.reviewer_id,
            revieweeId=review.reviewee_id,
            rating=int(review.rating),
            title=review.review_title,
            comment=review.review_comment,
            isVerified=bool(review.is_verified),
            isVisible=bool(review.is_visible),
            createdAt=review.created_at.isoformat() if review.created_at else None,
        )

    @staticmethod
    # Convert Crop ORM model to CropItem DTO.
    def _to_crop_item(crop: Any) -> CropItem:
        return CropItem(
            CropId=crop.crop_id,
            CropName=crop.crop_name,
            ScientificName=crop.scientific_name,
            CropType=crop.crop_type,
            Description=crop.description,
        )

    @staticmethod
    # List active agricultural crops optionally filtered by crop type.
    def list_crops(db: Session, crop_type: str | None = None) -> CropListData:
        crops = AgricultureRepository.list_active_crops(db, crop_type=crop_type)
        items = [MarketplaceService._to_crop_item(crop) for crop in crops]
        return CropListData(items=items)

    @staticmethod
    # List ordered crop operations and mapped equipment categories for a crop.
    def get_crop_operations(db: Session, crop_id: int) -> CropOperationsData:
        crop = AgricultureRepository.get_active_crop(db, crop_id)
        if crop is None:
            raise AppException(
                code="CROP_NOT_FOUND",
                message=f"Crop {crop_id} was not found.",
                status_code=404,
            )

        operations = AgricultureRepository.list_crop_operations_with_categories(db, crop_id)
        operation_items: list[CropOperationItem] = []
        for op in operations:
            active_mappings = sorted(
                (m for m in op.equipment_categories if m.category and m.category.is_active),
                key=lambda m: (m.priority, m.operation_equipment_category_id),
            )
            cat_mappings = [
                OperationCategoryMapping(
                    OperationEquipmentCategoryId=m.operation_equipment_category_id,
                    CategoryId=m.category.category_id,
                    CategoryName=m.category.category_name,
                    CategorySlug=m.category.category_slug,
                    IsRecommended=bool(m.is_recommended),
                    Priority=int(m.priority),
                )
                for m in active_mappings
            ]
            operation_items.append(
                CropOperationItem(
                    CropOperationId=op.crop_operation_id,
                    CropId=op.crop_id,
                    OperationName=op.operation_name,
                    OperationCode=op.operation_code,
                    Description=op.description,
                    SequenceOrder=int(op.sequence_order),
                    equipmentCategories=cat_mappings,
                )
            )

        return CropOperationsData(
            crop=MarketplaceService._to_crop_item(crop),
            items=operation_items,
        )
