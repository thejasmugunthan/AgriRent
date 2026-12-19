from __future__ import annotations

import base64
from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal
import math
from typing import Any
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session, aliased

from app.core.exceptions import AppException
from app.models.auth import User
from app.models.booking import Booking, BookingCharge, BookingStatusHistory
from app.models.core import Address, District, State
from app.models.market import Equipment, EquipmentAvailabilityBlock, EquipmentCategory, EquipmentImage
from app.schemas.bookings import (
    BookingActionRequest,
    BookingChargeItem,
    BookingCreateRequest,
    BookingDetail,
    BookingListData,
    BookingStatusHistoryItem,
    BookingSummaryItem,
    FarmerAnalyticsData,
    MonthlySeriesItem,
    OwnerAnalyticsData,
    TopCategoryItem,
    TopEquipmentItem,
)
from app.schemas.marketplace import PaginationMeta

BLOCKING_BOOKING_STATUSES = ("PENDING", "CONFIRMED", "ONGOING", "DISPUTED")
ACTIVE_BOOKING_STATUSES = ("PENDING", "CONFIRMED", "ONGOING")
VALID_BOOKING_STATUSES = (
    "PENDING",
    "CONFIRMED",
    "ONGOING",
    "COMPLETED",
    "CANCELLED",
    "REJECTED",
    "DISPUTED",
    "EXPIRED",
)
TWO_PLACES = Decimal("0.01")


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


# Apply dialect-appropriate pessimistic lock hint for concurrent booking safety.
def _apply_update_lock(stmt: Any, model: Any, db: Session) -> Any:
    bind = db.get_bind()
    if bind is not None and bind.dialect.name == "mssql":
        return stmt.with_hint(model, "WITH (UPDLOCK, HOLDLOCK)")
    return stmt.with_for_update()


# Generate a unique human-readable booking number within 40 characters.
def _generate_booking_number(db: Session) -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d")
    for _ in range(5):
        candidate = f"AGR-{stamp}-{uuid.uuid4().hex[:8].upper()}"
        exists_id = db.scalar(select(Booking.booking_id).where(Booking.booking_number == candidate))
        if exists_id is None:
            return candidate
    return f"AGR-{stamp}-{uuid.uuid4().hex[:12].upper()}"


# Build a human-readable location label from address parts.
def _format_location(district_name: str | None, state_name: str | None, locality: str | None = None) -> str:
    parts = [p.strip() for p in (locality, district_name, state_name) if p and p.strip()]
    return ", ".join(parts) if parts else "India"


# Fetch primary image URLs for a list of equipment IDs.
def _fetch_primary_images(db: Session, equipment_ids: list[int]) -> dict[int, str]:
    if not equipment_ids:
        return {}
    stmt = (
        select(EquipmentImage)
        .where(EquipmentImage.equipment_id.in_(equipment_ids))
        .order_by(
            EquipmentImage.equipment_id.asc(),
            EquipmentImage.is_primary.desc(),
            EquipmentImage.display_order.asc(),
            EquipmentImage.equipment_image_id.asc(),
        )
    )
    image_map: dict[int, str] = {}
    for img in db.scalars(stmt).all():
        if img.equipment_id not in image_map:
            image_map[img.equipment_id] = img.image_url
    return image_map


# Map joined booking row objects into a BookingSummaryItem DTO.
def _to_booking_summary(
    booking: Booking,
    equipment: Equipment,
    category: EquipmentCategory,
    renter: User,
    owner: User,
    address: Address,
    district: District,
    state: State,
    image_url: str | None,
) -> BookingSummaryItem:
    return BookingSummaryItem(
        BookingId=booking.booking_id,
        BookingNumber=booking.booking_number,
        EquipmentId=equipment.equipment_id,
        EquipmentName=equipment.equipment_name,
        EquipmentSlug=equipment.slug,
        CategoryName=category.category_name,
        ImageUrl=image_url,
        RenterId=renter.user_id,
        RenterName=f"{renter.first_name} {renter.last_name}".strip() or "Farmer",
        OwnerId=owner.user_id,
        OwnerName=f"{owner.first_name} {owner.last_name}".strip() or "Equipment Owner",
        LocationLabel=_format_location(
            district.district_name,
            state.state_name,
            address.locality or address.village,
        ),
        StartAt=booking.start_at.isoformat(),
        EndAt=booking.end_at.isoformat(),
        ActualReturnAt=booking.actual_return_at.isoformat() if booking.actual_return_at else None,
        RentalDays=int(booking.rental_days),
        RentalPricePerDay=float(booking.rental_price_per_day),
        SecurityDeposit=float(booking.security_deposit),
        SubTotal=float(booking.sub_total),
        TotalAmount=float(booking.total_amount),
        CurrencyCode=booking.currency_code,
        Status=booking.status,
        RenterNotes=booking.renter_notes,
        CancellationReason=booking.cancellation_reason,
        CancelledAt=booking.cancelled_at.isoformat() if booking.cancelled_at else None,
        CreatedAt=booking.created_at.isoformat(),
        UpdatedAt=booking.updated_at.isoformat() if booking.updated_at else None,
        RowVersion=_encode_row_version(booking.row_version),
    )


# Load full BookingDetail with charges and status history for a booking ID.
def _load_booking_detail(db: Session, booking_id: int) -> tuple[BookingDetail, Booking, Equipment] | None:
    RenterUser = aliased(User)
    OwnerUser = aliased(User)
    stmt = (
        select(Booking, Equipment, EquipmentCategory, RenterUser, OwnerUser, Address, District, State)
        .join(Equipment, Booking.equipment_id == Equipment.equipment_id)
        .join(EquipmentCategory, Equipment.category_id == EquipmentCategory.category_id)
        .join(RenterUser, Booking.renter_id == RenterUser.user_id)
        .join(OwnerUser, Equipment.owner_id == OwnerUser.user_id)
        .join(Address, Equipment.address_id == Address.address_id)
        .join(District, Address.district_id == District.district_id)
        .join(State, District.state_id == State.state_id)
        .where(Booking.booking_id == booking_id)
    )
    row = db.execute(stmt).first()
    if row is None:
        return None
    booking, equipment, category, renter, owner, address, district, state = row
    image_map = _fetch_primary_images(db, [equipment.equipment_id])
    summary = _to_booking_summary(
        booking,
        equipment,
        category,
        renter,
        owner,
        address,
        district,
        state,
        image_map.get(equipment.equipment_id),
    )

    charges = list(
        db.scalars(
            select(BookingCharge)
            .where(BookingCharge.booking_id == booking.booking_id)
            .order_by(BookingCharge.booking_charge_id.asc())
        ).all()
    )
    history = list(
        db.scalars(
            select(BookingStatusHistory)
            .where(BookingStatusHistory.booking_id == booking.booking_id)
            .order_by(BookingStatusHistory.changed_at.asc(), BookingStatusHistory.booking_status_history_id.asc())
        ).all()
    )

    detail = BookingDetail(
        **summary.model_dump(),
        PickupAddressId=booking.pickup_address_id,
        DeliveryAddressId=booking.delivery_address_id,
        Charges=[
            BookingChargeItem(
                BookingChargeId=c.booking_charge_id,
                ChargeType=c.charge_type,
                Description=c.description,
                Quantity=float(c.quantity),
                UnitPrice=float(c.unit_price),
                Amount=float(c.amount),
                IsRefundable=bool(c.is_refundable),
            )
            for c in charges
        ],
        StatusHistory=[
            BookingStatusHistoryItem(
                BookingStatusHistoryId=h.booking_status_history_id,
                PreviousStatus=h.previous_status,
                NewStatus=h.new_status,
                ChangedBy=h.changed_by,
                ChangeReason=h.change_reason,
                ChangedAt=h.changed_at.isoformat(),
            )
            for h in history
        ],
    )
    return detail, booking, equipment


class BookingService:
    """Business logic for equipment booking transactions, lifecycle transitions, and analytics."""

    @staticmethod
    # Create a booking transactionally using pessimistic update locks to prevent overlap conflicts.
    def create_booking(
        db: Session,
        renter_id: int,
        payload: BookingCreateRequest,
    ) -> BookingDetail:
        start_at = _to_utc_naive(payload.start_at)
        end_at = _to_utc_naive(payload.end_at)
        if end_at <= start_at:
            raise AppException(
                code="VALIDATION_ERROR",
                message="endAt must be strictly after startAt.",
                status_code=422,
            )

        eq_stmt = _apply_update_lock(
            select(Equipment).where(Equipment.equipment_id == payload.equipment_id),
            Equipment,
            db,
        )
        equipment = db.scalar(eq_stmt)
        if equipment is None:
            raise AppException(
                code="EQUIPMENT_NOT_FOUND",
                message=f"Equipment {payload.equipment_id} was not found.",
                status_code=404,
            )
        if equipment.status != "PUBLISHED":
            raise AppException(
                code="EQUIPMENT_UNAVAILABLE",
                message="Equipment is not currently published for booking.",
                status_code=409,
            )
        if equipment.owner_id == renter_id:
            raise AppException(
                code="SELF_BOOKING_NOT_ALLOWED",
                message="Owners cannot book their own equipment.",
                status_code=400,
            )

        rental_days = max(1, math.ceil((end_at - start_at).total_seconds() / 86400.0))
        if rental_days < equipment.minimum_rental_days:
            raise AppException(
                code="DURATION_BELOW_MINIMUM",
                message=f"Minimum rental duration is {equipment.minimum_rental_days} day(s).",
                status_code=422,
            )
        if equipment.maximum_rental_days is not None and rental_days > equipment.maximum_rental_days:
            raise AppException(
                code="DURATION_ABOVE_MAXIMUM",
                message=f"Maximum rental duration is {equipment.maximum_rental_days} day(s).",
                status_code=422,
            )

        for addr_id, label in (
            (payload.pickup_address_id, "pickupAddressId"),
            (payload.delivery_address_id, "deliveryAddressId"),
        ):
            if addr_id is not None:
                addr_exists = db.scalar(
                    select(Address.address_id).where(
                        Address.address_id == addr_id,
                        Address.is_active == True,  # noqa: E712
                    )
                )
                if addr_exists is None:
                    raise AppException(
                        code="ADDRESS_NOT_FOUND",
                        message=f"{label} ({addr_id}) was not found.",
                        status_code=404,
                    )

        overlap_booking_stmt = _apply_update_lock(
            select(Booking.booking_id).where(
                Booking.equipment_id == equipment.equipment_id,
                Booking.status.in_(BLOCKING_BOOKING_STATUSES),
                Booking.start_at < end_at,
                Booking.end_at > start_at,
            ),
            Booking,
            db,
        )
        if db.scalar(overlap_booking_stmt) is not None:
            raise AppException(
                code="BOOKING_CONFLICT",
                message="Equipment is already booked for the selected date range.",
                status_code=409,
            )

        overlap_block_stmt = _apply_update_lock(
            select(EquipmentAvailabilityBlock.availability_block_id).where(
                EquipmentAvailabilityBlock.equipment_id == equipment.equipment_id,
                EquipmentAvailabilityBlock.start_at < end_at,
                EquipmentAvailabilityBlock.end_at > start_at,
            ),
            EquipmentAvailabilityBlock,
            db,
        )
        if db.scalar(overlap_block_stmt) is not None:
            raise AppException(
                code="AVAILABILITY_CONFLICT",
                message="Equipment is blocked or under maintenance during the selected date range.",
                status_code=409,
            )

        daily_rate = Decimal(equipment.rental_price_per_day).quantize(TWO_PLACES)
        deposit = Decimal(equipment.security_deposit).quantize(TWO_PLACES)
        sub_total = (daily_rate * Decimal(rental_days)).quantize(TWO_PLACES)
        total_amount = (sub_total + deposit).quantize(TWO_PLACES)

        booking = Booking(
            booking_number=_generate_booking_number(db),
            equipment_id=equipment.equipment_id,
            renter_id=renter_id,
            pickup_address_id=payload.pickup_address_id,
            delivery_address_id=payload.delivery_address_id,
            start_at=start_at,
            end_at=end_at,
            rental_days=rental_days,
            rental_price_per_day=daily_rate,
            security_deposit=deposit,
            sub_total=sub_total,
            total_amount=total_amount,
            currency_code="INR",
            status="PENDING",
            renter_notes=payload.renter_notes,
        )
        db.add(booking)
        db.flush()

        db.add_all(
            [
                BookingCharge(
                    booking_id=booking.booking_id,
                    charge_type="RENTAL",
                    description=f"Equipment rental ({rental_days} day(s) @ {daily_rate}/day)",
                    quantity=Decimal(rental_days).quantize(TWO_PLACES),
                    unit_price=daily_rate,
                    amount=sub_total,
                    is_refundable=False,
                ),
                BookingCharge(
                    booking_id=booking.booking_id,
                    charge_type="SECURITY_DEPOSIT",
                    description="Refundable security deposit",
                    quantity=Decimal("1.00"),
                    unit_price=deposit,
                    amount=deposit,
                    is_refundable=True,
                ),
                BookingStatusHistory(
                    booking_id=booking.booking_id,
                    previous_status=None,
                    new_status="PENDING",
                    changed_by=renter_id,
                    change_reason="Booking created",
                ),
            ]
        )
        db.commit()

        loaded = _load_booking_detail(db, booking.booking_id)
        if loaded is None:
            raise AppException(
                code="BOOKING_NOT_FOUND",
                message="Created booking could not be loaded.",
                status_code=500,
            )
        return loaded[0]

    @staticmethod
    # List paginated bookings scoped to the current user as farmer (renter) or owner.
    def list_bookings(
        db: Session,
        user_id: int,
        *,
        scope: str = "farmer",
        status: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> BookingListData:
        normalized_scope = scope.strip().lower()
        if normalized_scope not in ("farmer", "owner"):
            raise AppException(
                code="VALIDATION_ERROR",
                message="scope must be 'farmer' or 'owner'.",
                status_code=422,
            )

        RenterUser = aliased(User)
        OwnerUser = aliased(User)

        filters: list[Any] = []
        if normalized_scope == "farmer":
            filters.append(Booking.renter_id == user_id)
        else:
            filters.append(Equipment.owner_id == user_id)

        if status and status.strip():
            normalized_status = status.strip().upper()
            if normalized_status not in VALID_BOOKING_STATUSES:
                raise AppException(
                    code="VALIDATION_ERROR",
                    message=f"Unsupported booking status '{status}'.",
                    status_code=422,
                )
            filters.append(Booking.status == normalized_status)

        from sqlalchemy import func

        count_stmt = (
            select(func.count(Booking.booking_id))
            .select_from(Booking)
            .join(Equipment, Booking.equipment_id == Equipment.equipment_id)
            .where(*filters)
        )
        total_items = int(db.scalar(count_stmt) or 0)
        total_pages = math.ceil(total_items / page_size) if total_items > 0 else 0

        if total_items == 0:
            return BookingListData(
                items=[],
                pagination=PaginationMeta(
                    page=page,
                    pageSize=page_size,
                    totalItems=0,
                    totalPages=0,
                    hasNextPage=False,
                    hasPrevPage=False,
                ),
            )

        data_stmt = (
            select(Booking, Equipment, EquipmentCategory, RenterUser, OwnerUser, Address, District, State)
            .join(Equipment, Booking.equipment_id == Equipment.equipment_id)
            .join(EquipmentCategory, Equipment.category_id == EquipmentCategory.category_id)
            .join(RenterUser, Booking.renter_id == RenterUser.user_id)
            .join(OwnerUser, Equipment.owner_id == OwnerUser.user_id)
            .join(Address, Equipment.address_id == Address.address_id)
            .join(District, Address.district_id == District.district_id)
            .join(State, District.state_id == State.state_id)
            .where(*filters)
            .order_by(Booking.created_at.desc(), Booking.booking_id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        rows = db.execute(data_stmt).all()
        image_map = _fetch_primary_images(db, list({row[1].equipment_id for row in rows}))
        items = [
            _to_booking_summary(
                booking,
                equipment,
                category,
                renter,
                owner,
                address,
                district,
                state,
                image_map.get(equipment.equipment_id),
            )
            for booking, equipment, category, renter, owner, address, district, state in rows
        ]
        return BookingListData(
            items=items,
            pagination=PaginationMeta(
                page=page,
                pageSize=page_size,
                totalItems=total_items,
                totalPages=total_pages,
                hasNextPage=page < total_pages,
                hasPrevPage=page > 1 and total_pages > 0,
            ),
        )

    @staticmethod
    # Fetch booking details if the current user is the renter or equipment owner.
    def get_booking_detail(db: Session, booking_id: int, user_id: int) -> BookingDetail:
        loaded = _load_booking_detail(db, booking_id)
        if loaded is None:
            raise AppException(
                code="BOOKING_NOT_FOUND",
                message=f"Booking {booking_id} was not found.",
                status_code=404,
            )
        detail, booking, equipment = loaded
        if booking.renter_id != user_id and equipment.owner_id != user_id:
            raise AppException(
                code="FORBIDDEN",
                message="You do not have permission to view this booking.",
                status_code=403,
            )
        return detail

    @staticmethod
    # Transition booking status while enforcing actor role, valid transitions, and audit history.
    def transition_booking(
        db: Session,
        booking_id: int,
        user_id: int,
        *,
        action: str,
        payload: BookingActionRequest | None = None,
    ) -> BookingDetail:
        stmt = _apply_update_lock(
            select(Booking, Equipment)
            .join(Equipment, Booking.equipment_id == Equipment.equipment_id)
            .where(Booking.booking_id == booking_id),
            Booking,
            db,
        )
        row = db.execute(stmt).first()
        if row is None:
            raise AppException(
                code="BOOKING_NOT_FOUND",
                message=f"Booking {booking_id} was not found.",
                status_code=404,
            )
        booking, equipment = row

        is_owner = equipment.owner_id == user_id
        is_renter = booking.renter_id == user_id

        transitions: dict[str, tuple[tuple[str, ...], str, bool]] = {
            "confirm": (("PENDING",), "CONFIRMED", True),
            "start": (("CONFIRMED",), "ONGOING", True),
            "complete": (("ONGOING",), "COMPLETED", True),
            "cancel": (("PENDING", "CONFIRMED"), "CANCELLED", False),
        }
        allowed_from, target_status, owner_only = transitions[action]

        if owner_only and not is_owner:
            raise AppException(
                code="FORBIDDEN",
                message=f"Only the equipment owner can {action} this booking.",
                status_code=403,
            )
        if not owner_only and not (is_owner or is_renter):
            raise AppException(
                code="FORBIDDEN",
                message="Only the renter or equipment owner can cancel this booking.",
                status_code=403,
            )

        if booking.status not in allowed_from:
            raise AppException(
                code="INVALID_STATE_TRANSITION",
                message=f"Cannot {action} booking from status '{booking.status}'.",
                status_code=409,
            )

        now = _utcnow_naive()
        previous_status = booking.status
        reason = payload.reason if payload and payload.reason else f"Booking {action}ed"

        booking.status = target_status
        booking.updated_at = now
        if action == "complete":
            booking.actual_return_at = max(now, booking.start_at)
        elif action == "cancel":
            booking.cancelled_at = now
            booking.cancellation_reason = payload.reason if payload and payload.reason else "Cancelled by user"

        db.add(
            BookingStatusHistory(
                booking_id=booking.booking_id,
                previous_status=previous_status,
                new_status=target_status,
                changed_by=user_id,
                change_reason=reason,
            )
        )
        db.commit()

        loaded = _load_booking_detail(db, booking.booking_id)
        if loaded is None:
            raise AppException(
                code="BOOKING_NOT_FOUND",
                message="Updated booking could not be loaded.",
                status_code=500,
            )
        return loaded[0]

    @staticmethod
    # Aggregate booking counts, earnings, top equipment, and monthly series for an owner.
    def get_owner_analytics(db: Session, owner_id: int) -> OwnerAnalyticsData:
        stmt = (
            select(Booking, Equipment)
            .join(Equipment, Booking.equipment_id == Equipment.equipment_id)
            .where(Equipment.owner_id == owner_id)
            .order_by(Booking.created_at.asc())
        )
        rows = db.execute(stmt).all()

        status_counts: dict[str, int] = {s: 0 for s in ("PENDING", "CONFIRMED", "ONGOING", "COMPLETED", "CANCELLED", "DISPUTED")}
        total_earnings = Decimal("0.00")
        gross_volume = Decimal("0.00")
        pending_earnings = Decimal("0.00")
        monthly_buckets: dict[str, dict[str, Any]] = {}
        eq_stats: dict[int, dict[str, Any]] = {}

        for booking, equipment in rows:
            status_counts[booking.status] = status_counts.get(booking.status, 0) + 1
            sub_total = Decimal(booking.sub_total)
            total_amt = Decimal(booking.total_amount)

            if booking.status == "COMPLETED":
                total_earnings += sub_total
                gross_volume += total_amt
            elif booking.status in ("CONFIRMED", "ONGOING"):
                pending_earnings += sub_total

            ref_dt = booking.start_at or booking.created_at
            month_key = ref_dt.strftime("%Y-%m")
            bucket = monthly_buckets.setdefault(
                month_key,
                {
                    "month": month_key,
                    "label": ref_dt.strftime("%b %Y"),
                    "bookingsCount": 0,
                    "amount": Decimal("0.00"),
                    "totalAmount": Decimal("0.00"),
                },
            )
            bucket["bookingsCount"] += 1
            if booking.status == "COMPLETED":
                bucket["amount"] += sub_total
                bucket["totalAmount"] += total_amt

            eq_entry = eq_stats.setdefault(
                equipment.equipment_id,
                {
                    "equipmentId": equipment.equipment_id,
                    "equipmentName": equipment.equipment_name,
                    "bookingsCount": 0,
                    "earnings": Decimal("0.00"),
                },
            )
            eq_entry["bookingsCount"] += 1
            if booking.status == "COMPLETED":
                eq_entry["earnings"] += sub_total

        monthly_series = [
            MonthlySeriesItem(
                month=b["month"],
                label=b["label"],
                bookingsCount=b["bookingsCount"],
                amount=float(b["amount"].quantize(TWO_PLACES)),
                totalAmount=float(b["totalAmount"].quantize(TWO_PLACES)),
            )
            for b in sorted(monthly_buckets.values(), key=lambda x: x["month"])
        ]

        top_equipment = [
            TopEquipmentItem(
                equipmentId=item["equipmentId"],
                equipmentName=item["equipmentName"],
                bookingsCount=item["bookingsCount"],
                earnings=float(item["earnings"].quantize(TWO_PLACES)),
            )
            for item in sorted(eq_stats.values(), key=lambda x: (-x["earnings"], -x["bookingsCount"]))[:5]
        ]

        return OwnerAnalyticsData(
            totalBookings=len(rows),
            completedBookings=status_counts.get("COMPLETED", 0),
            activeBookings=sum(status_counts.get(s, 0) for s in ACTIVE_BOOKING_STATUSES),
            totalEarnings=float(total_earnings.quantize(TWO_PLACES)),
            grossVolume=float(gross_volume.quantize(TWO_PLACES)),
            pendingEarnings=float(pending_earnings.quantize(TWO_PLACES)),
            statusCounts=status_counts,
            monthlySeries=monthly_series,
            topEquipment=top_equipment,
        )

    @staticmethod
    # Aggregate booking counts, spend, top categories, and monthly series for a farmer/renter.
    def get_farmer_analytics(db: Session, renter_id: int) -> FarmerAnalyticsData:
        stmt = (
            select(Booking, EquipmentCategory)
            .join(Equipment, Booking.equipment_id == Equipment.equipment_id)
            .join(EquipmentCategory, Equipment.category_id == EquipmentCategory.category_id)
            .where(Booking.renter_id == renter_id)
            .order_by(Booking.created_at.asc())
        )
        rows = db.execute(stmt).all()

        status_counts: dict[str, int] = {s: 0 for s in ("PENDING", "CONFIRMED", "ONGOING", "COMPLETED", "CANCELLED", "DISPUTED")}
        total_spend = Decimal("0.00")
        total_paid_with_deposits = Decimal("0.00")
        active_spend = Decimal("0.00")
        monthly_buckets: dict[str, dict[str, Any]] = {}
        cat_stats: dict[int, dict[str, Any]] = defaultdict(dict)

        for booking, category in rows:
            status_counts[booking.status] = status_counts.get(booking.status, 0) + 1
            sub_total = Decimal(booking.sub_total)
            total_amt = Decimal(booking.total_amount)

            if booking.status == "COMPLETED":
                total_spend += sub_total
                total_paid_with_deposits += total_amt
            elif booking.status in ACTIVE_BOOKING_STATUSES:
                active_spend += sub_total

            ref_dt = booking.start_at or booking.created_at
            month_key = ref_dt.strftime("%Y-%m")
            bucket = monthly_buckets.setdefault(
                month_key,
                {
                    "month": month_key,
                    "label": ref_dt.strftime("%b %Y"),
                    "bookingsCount": 0,
                    "amount": Decimal("0.00"),
                    "totalAmount": Decimal("0.00"),
                },
            )
            bucket["bookingsCount"] += 1
            if booking.status not in ("CANCELLED", "REJECTED", "EXPIRED"):
                bucket["amount"] += sub_total
                bucket["totalAmount"] += total_amt

            if category.category_id not in cat_stats:
                cat_stats[category.category_id] = {
                    "categoryId": category.category_id,
                    "categoryName": category.category_name,
                    "bookingsCount": 0,
                    "spend": Decimal("0.00"),
                }
            cat_stats[category.category_id]["bookingsCount"] += 1
            if booking.status not in ("CANCELLED", "REJECTED", "EXPIRED"):
                cat_stats[category.category_id]["spend"] += sub_total

        monthly_series = [
            MonthlySeriesItem(
                month=b["month"],
                label=b["label"],
                bookingsCount=b["bookingsCount"],
                amount=float(b["amount"].quantize(TWO_PLACES)),
                totalAmount=float(b["totalAmount"].quantize(TWO_PLACES)),
            )
            for b in sorted(monthly_buckets.values(), key=lambda x: x["month"])
        ]

        top_categories = [
            TopCategoryItem(
                categoryId=item["categoryId"],
                categoryName=item["categoryName"],
                bookingsCount=item["bookingsCount"],
                spend=float(item["spend"].quantize(TWO_PLACES)),
            )
            for item in sorted(cat_stats.values(), key=lambda x: (-x["bookingsCount"], -x["spend"]))[:5]
        ]

        return FarmerAnalyticsData(
            totalBookings=len(rows),
            completedBookings=status_counts.get("COMPLETED", 0),
            activeBookings=sum(status_counts.get(s, 0) for s in ACTIVE_BOOKING_STATUSES),
            totalSpend=float(total_spend.quantize(TWO_PLACES)),
            totalPaidWithDeposits=float(total_paid_with_deposits.quantize(TWO_PLACES)),
            activeSpend=float(active_spend.quantize(TWO_PLACES)),
            statusCounts=status_counts,
            monthlySeries=monthly_series,
            topCategories=top_categories,
        )
