from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import Float, and_, cast, exists, func, or_, select
from sqlalchemy.orm import Session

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

ACTIVE_BOOKING_STATUSES = ("PENDING", "CONFIRMED", "ONGOING")


class MarketplaceRepository:
    """Data access layer for categories, equipment catalog, and featured reviews."""

    @staticmethod
    # Return active equipment categories paired with their published listing counts.
    def list_active_categories_with_counts(
        db: Session,
    ) -> list[tuple[EquipmentCategory, int]]:
        published_counts = (
            select(
                Equipment.category_id,
                func.count(Equipment.equipment_id).label("equipment_count"),
            )
            .where(Equipment.status == "PUBLISHED")
            .group_by(Equipment.category_id)
            .subquery()
        )
        stmt = (
            select(
                EquipmentCategory,
                func.coalesce(published_counts.c.equipment_count, 0).label("equipment_count"),
            )
            .outerjoin(
                published_counts,
                EquipmentCategory.category_id == published_counts.c.category_id,
            )
            .where(EquipmentCategory.is_active == True)  # noqa: E712
            .order_by(EquipmentCategory.category_id.asc())
        )
        rows = db.execute(stmt).all()
        return [(row[0], int(row[1])) for row in rows]

    @staticmethod
    # Search published equipment listings with keyword, category, location, and date filters.
    def search_equipment(
        db: Session,
        *,
        q: str | None = None,
        category: str | None = None,
        location: str | None = None,
        start_at: datetime | None = None,
        end_at: datetime | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[dict[str, Any]], int]:
        filters = [Equipment.status == "PUBLISHED"]

        if q and q.strip():
            pattern = f"%{q.strip()}%"
            filters.append(
                or_(
                    Equipment.equipment_name.ilike(pattern),
                    Equipment.description.ilike(pattern),
                    Equipment.brand.ilike(pattern),
                    Equipment.model.ilike(pattern),
                    EquipmentCategory.category_name.ilike(pattern),
                )
            )

        if category and category.strip():
            cat_lower = category.strip().lower()
            filters.append(
                or_(
                    func.lower(EquipmentCategory.category_slug) == cat_lower,
                    func.lower(EquipmentCategory.category_name) == cat_lower,
                )
            )

        if location and location.strip():
            loc_pattern = f"%{location.strip()}%"
            filters.append(
                or_(
                    District.district_name.ilike(loc_pattern),
                    State.state_name.ilike(loc_pattern),
                    Address.locality.ilike(loc_pattern),
                    Address.village.ilike(loc_pattern),
                    Address.postal_code.ilike(loc_pattern),
                )
            )

        if start_at is not None and end_at is not None:
            if start_at == end_at:
                block_overlap = and_(
                    EquipmentAvailabilityBlock.equipment_id == Equipment.equipment_id,
                    EquipmentAvailabilityBlock.start_at <= end_at,
                    EquipmentAvailabilityBlock.end_at >= start_at,
                )
                booking_overlap = and_(
                    Booking.equipment_id == Equipment.equipment_id,
                    or_(
                        Booking.status.in_(("CONFIRMED", "ONGOING", "DISPUTED")),
                        and_(
                            Booking.status == "PENDING",
                            or_(
                                Booking.hold_expires_at.is_(None),
                                Booking.hold_expires_at > datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0),
                            ),
                        ),
                    ),
                    Booking.start_at <= end_at,
                    Booking.end_at >= start_at,
                )
            else:
                block_overlap = and_(
                    EquipmentAvailabilityBlock.equipment_id == Equipment.equipment_id,
                    EquipmentAvailabilityBlock.start_at < end_at,
                    EquipmentAvailabilityBlock.end_at > start_at,
                )
                booking_overlap = and_(
                    Booking.equipment_id == Equipment.equipment_id,
                    or_(
                        Booking.status.in_(("CONFIRMED", "ONGOING", "DISPUTED")),
                        and_(
                            Booking.status == "PENDING",
                            or_(
                                Booking.hold_expires_at.is_(None),
                                Booking.hold_expires_at > datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0),
                            ),
                        ),
                    ),
                    Booking.start_at < end_at,
                    Booking.end_at > start_at,
                )
            filters.append(~exists(select(1).where(block_overlap)))
            filters.append(~exists(select(1).where(booking_overlap)))

        count_stmt = (
            select(func.count(Equipment.equipment_id))
            .select_from(Equipment)
            .join(EquipmentCategory, Equipment.category_id == EquipmentCategory.category_id)
            .join(User, Equipment.owner_id == User.user_id)
            .join(Address, Equipment.address_id == Address.address_id)
            .join(District, Address.district_id == District.district_id)
            .join(State, District.state_id == State.state_id)
            .where(*filters)
        )
        total_items = int(db.execute(count_stmt).scalar_one())

        if total_items == 0:
            return [], 0

        data_stmt = (
            select(Equipment, EquipmentCategory, User, Address, District, State)
            .join(EquipmentCategory, Equipment.category_id == EquipmentCategory.category_id)
            .join(User, Equipment.owner_id == User.user_id)
            .join(Address, Equipment.address_id == Address.address_id)
            .join(District, Address.district_id == District.district_id)
            .join(State, District.state_id == State.state_id)
            .where(*filters)
            .order_by(Equipment.published_at.desc(), Equipment.equipment_id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        rows = db.execute(data_stmt).all()
        if not rows:
            return [], total_items

        equipment_ids = [row[0].equipment_id for row in rows]
        primary_images = MarketplaceRepository._fetch_primary_images(db, equipment_ids)
        review_stats = MarketplaceRepository._fetch_review_stats(db, equipment_ids)

        results: list[dict[str, Any]] = []
        for eq, cat, owner, address, district, state in rows:
            avg_rating, review_count = review_stats.get(eq.equipment_id, (None, 0))
            results.append(
                {
                    "equipment": eq,
                    "category": cat,
                    "owner": owner,
                    "address": address,
                    "district": district,
                    "state": state,
                    "image_url": primary_images.get(eq.equipment_id),
                    "average_rating": avg_rating,
                    "review_count": review_count,
                }
            )
        return results, total_items

    @staticmethod
    # Fetch full published equipment details, images, and review summary by ID.
    def get_published_equipment_by_id(
        db: Session, equipment_id: int
    ) -> dict[str, Any] | None:
        stmt = (
            select(Equipment, EquipmentCategory, User, Address, District, State)
            .join(EquipmentCategory, Equipment.category_id == EquipmentCategory.category_id)
            .join(User, Equipment.owner_id == User.user_id)
            .join(Address, Equipment.address_id == Address.address_id)
            .join(District, Address.district_id == District.district_id)
            .join(State, District.state_id == State.state_id)
            .where(
                Equipment.equipment_id == equipment_id,
                Equipment.status == "PUBLISHED",
            )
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
        review_stats = MarketplaceRepository._fetch_review_stats(db, [eq.equipment_id])
        avg_rating, review_count = review_stats.get(eq.equipment_id, (None, 0))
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

    @staticmethod
    # Return top visible reviews ordered by verification, rating, and recency.
    def list_featured_reviews(db: Session, limit: int = 6) -> list[dict[str, Any]]:
        stmt = (
            select(Review, User, Equipment, District, State)
            .join(User, Review.reviewer_id == User.user_id)
            .join(Equipment, Review.equipment_id == Equipment.equipment_id)
            .join(Address, Equipment.address_id == Address.address_id)
            .join(District, Address.district_id == District.district_id)
            .join(State, District.state_id == State.state_id)
            .where(Review.is_visible == True)  # noqa: E712
            .order_by(
                Review.is_verified.desc(),
                Review.rating.desc(),
                Review.created_at.desc(),
                Review.review_id.desc(),
            )
            .limit(limit)
        )
        rows = db.execute(stmt).all()
        return [
            {
                "review": row[0],
                "reviewer": row[1],
                "equipment": row[2],
                "district": row[3],
                "state": row[4],
            }
            for row in rows
        ]

    @staticmethod
    # Map equipment IDs to their primary or first display image URL.
    def _fetch_primary_images(db: Session, equipment_ids: list[int]) -> dict[int, str]:
        img_stmt = (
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
        for img in db.scalars(img_stmt).all():
            if img.equipment_id not in image_map:
                image_map[img.equipment_id] = img.image_url
        return image_map

    @staticmethod
    # Aggregate average rating and visible review count per equipment ID.
    def _fetch_review_stats(
        db: Session, equipment_ids: list[int]
    ) -> dict[int, tuple[float | None, int]]:
        stats_stmt = (
            select(
                Review.equipment_id,
                func.avg(cast(Review.rating, Float)).label("avg_rating"),
                func.count(Review.review_id).label("review_count"),
            )
            .where(
                Review.equipment_id.in_(equipment_ids),
                Review.is_visible == True,  # noqa: E712
            )
            .group_by(Review.equipment_id)
        )
        stats: dict[int, tuple[float | None, int]] = {}
        for eq_id, avg_val, count_val in db.execute(stats_stmt).all():
            stats[int(eq_id)] = (
                round(float(avg_val), 2) if avg_val is not None else None,
                int(count_val or 0),
            )
        return stats

    @staticmethod
    # Paginated owner equipment query aligned with IX_Equipment_OwnerId_Status_CreatedAt.
    def list_owner_equipment_paginated(
        db: Session,
        owner_id: int,
        *,
        status: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[dict[str, Any]], int]:
        filters = [Equipment.owner_id == owner_id]
        if status and status.strip():
            filters.append(Equipment.status == status.strip().upper())

        count_stmt = (
            select(func.count(Equipment.equipment_id))
            .select_from(Equipment)
            .where(*filters)
        )
        total_items = int(db.execute(count_stmt).scalar_one())
        if total_items == 0:
            return [], 0

        data_stmt = (
            select(Equipment, EquipmentCategory, User, Address, District, State)
            .join(EquipmentCategory, Equipment.category_id == EquipmentCategory.category_id)
            .join(User, Equipment.owner_id == User.user_id)
            .join(Address, Equipment.address_id == Address.address_id)
            .join(District, Address.district_id == District.district_id)
            .join(State, District.state_id == State.state_id)
            .where(*filters)
            .order_by(Equipment.created_at.desc(), Equipment.equipment_id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        rows = db.execute(data_stmt).all()
        if not rows:
            return [], total_items

        eq_ids = [row[0].equipment_id for row in rows]
        images_by_eq: dict[int, list[EquipmentImage]] = {eid: [] for eid in eq_ids}
        img_stmt = (
            select(EquipmentImage)
            .where(EquipmentImage.equipment_id.in_(eq_ids))
            .order_by(
                EquipmentImage.equipment_id.asc(),
                EquipmentImage.is_primary.desc(),
                EquipmentImage.display_order.asc(),
                EquipmentImage.equipment_image_id.asc(),
            )
        )
        for img in db.scalars(img_stmt).all():
            images_by_eq.setdefault(img.equipment_id, []).append(img)

        review_stats = MarketplaceRepository._fetch_review_stats(db, eq_ids)
        results: list[dict[str, Any]] = []
        for eq, cat, owner, address, district, state in rows:
            eq_images = images_by_eq.get(eq.equipment_id, [])
            avg_rating, review_count = review_stats.get(eq.equipment_id, (None, 0))
            results.append(
                {
                    "equipment": eq,
                    "category": cat,
                    "owner": owner,
                    "address": address,
                    "district": district,
                    "state": state,
                    "images": eq_images,
                    "image_url": eq_images[0].image_url if eq_images else None,
                    "average_rating": avg_rating,
                    "review_count": review_count,
                }
            )
        return results, total_items
