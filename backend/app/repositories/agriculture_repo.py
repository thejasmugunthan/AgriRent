from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.models.agri import Crop, CropOperation, OperationEquipmentCategory


class AgricultureRepository:
    """Data access layer for agricultural crops, operations, and category mappings."""

    @staticmethod
    # Fetch all active crops optionally filtered by crop type.
    def list_active_crops(db: Session, crop_type: str | None = None) -> list[Crop]:
        stmt = select(Crop).where(Crop.is_active == True)  # noqa: E712
        if crop_type and crop_type.strip():
            stmt = stmt.where(func.lower(Crop.crop_type) == crop_type.strip().lower())
        stmt = stmt.order_by(Crop.crop_id.asc())
        return list(db.scalars(stmt).all())

    @staticmethod
    # Fetch a single active crop by its primary key.
    def get_active_crop(db: Session, crop_id: int) -> Crop | None:
        stmt = select(Crop).where(Crop.crop_id == crop_id, Crop.is_active == True)  # noqa: E712
        return db.scalars(stmt).first()

    @staticmethod
    # List ordered active field operations and mapped equipment categories for a crop.
    def list_crop_operations_with_categories(
        db: Session, crop_id: int
    ) -> list[CropOperation]:
        stmt = (
            select(CropOperation)
            .where(
                CropOperation.crop_id == crop_id,
                CropOperation.is_active == True,  # noqa: E712
            )
            .options(
                selectinload(CropOperation.equipment_categories).selectinload(
                    OperationEquipmentCategory.category
                )
            )
            .order_by(
                CropOperation.sequence_order.asc(),
                CropOperation.crop_operation_id.asc(),
            )
        )
        return list(db.scalars(stmt).all())
