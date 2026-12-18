from __future__ import annotations

import math
from datetime import date, datetime, time, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.core.exceptions import AppException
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
    CategoryItem,
    CategoryListData,
    EquipmentDetail,
    EquipmentImageItem,
    EquipmentListData,
    EquipmentListItem,
    FeaturedReviewItem,
    FeaturedReviewsData,
    PaginationMeta,
)


def _parse_filter_datetime(value: str | date | datetime | None, *, is_end: bool) -> datetime | None:
    """Parse ISO date or datetime strings into naive UTC datetimes for DATETIME2(0) comparison."""
    if value is None:
        return None
    if isinstance(value, datetime):
        dt = value
        if dt.tzinfo is not None:
            dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
        return dt
    if isinstance(value, date):
        return datetime.combine(value, time(23, 59, 59) if is_end else time(0, 0, 0))

    raw = value.strip()
    if not raw:
        return None
    # Pure YYYY-MM-DD date string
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

    if dt.tzinfo is not None:
        dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def _format_location_label(district_name: str | None, state_name: str | None, locality: str | None = None) -> str:
    parts = [part.strip() for part in (locality, district_name, state_name) if part and part.strip()]
    return ", ".join(parts) if parts else "India"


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
        Status=eq.status,
        IsAvailable=eq.status == "PUBLISHED",
        ImageUrl=row.get("image_url"),
        AverageRating=row.get("average_rating"),
        ReviewCount=row.get("review_count", 0),
    )


class MarketplaceService:
    """Business logic for public marketplace, reviews, and agriculture metadata."""

    @staticmethod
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
    def get_equipment_detail(db: Session, equipment_id: int) -> EquipmentDetail:
        row = MarketplaceRepository.get_published_equipment_by_id(db, equipment_id)
        if row is None:
            raise AppException(
                code="EQUIPMENT_NOT_FOUND",
                message=f"Equipment {equipment_id} was not found.",
                status_code=404,
            )

        base = _build_equipment_list_item(row)
        eq = row["equipment"]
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
        )

    @staticmethod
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
    def _to_crop_item(crop: Any) -> CropItem:
        return CropItem(
            CropId=crop.crop_id,
            CropName=crop.crop_name,
            ScientificName=crop.scientific_name,
            CropType=crop.crop_type,
            Description=crop.description,
        )

    @staticmethod
    def list_crops(db: Session, crop_type: str | None = None) -> CropListData:
        crops = AgricultureRepository.list_active_crops(db, crop_type=crop_type)
        items = [MarketplaceService._to_crop_item(crop) for crop in crops]
        return CropListData(items=items)

    @staticmethod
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
