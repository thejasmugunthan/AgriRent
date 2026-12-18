from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, ForeignKey, SmallInteger, text
from sqlalchemy.dialects.mssql import BIT, DATETIME2, NVARCHAR, VARCHAR
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.market import EquipmentCategory


class Crop(Base):
    """ORM mapping for [agri].[Crops]."""

    __tablename__ = "Crops"
    __table_args__ = {"schema": "agri"}

    crop_id: Mapped[int] = mapped_column("CropId", BigInteger, primary_key=True, autoincrement=True)
    crop_name: Mapped[str] = mapped_column("CropName", NVARCHAR(120), nullable=False, unique=True)
    scientific_name: Mapped[str | None] = mapped_column("ScientificName", NVARCHAR(150), nullable=True)
    crop_type: Mapped[str] = mapped_column("CropType", VARCHAR(40), nullable=False)
    description: Mapped[str | None] = mapped_column("Description", NVARCHAR(1000), nullable=True)
    is_active: Mapped[bool] = mapped_column(
        "IsActive", BIT, nullable=False, default=True, server_default=text("1")
    )
    created_at: Mapped[datetime] = mapped_column(
        "CreatedAt", DATETIME2(precision=0), nullable=False, server_default=text("sysutcdatetime()")
    )
    updated_at: Mapped[datetime | None] = mapped_column("UpdatedAt", DATETIME2(precision=0), nullable=True)

    operations: Mapped[list[CropOperation]] = relationship("CropOperation", back_populates="crop")


class CropOperation(Base):
    """ORM mapping for [agri].[CropOperations]."""

    __tablename__ = "CropOperations"
    __table_args__ = {"schema": "agri"}

    crop_operation_id: Mapped[int] = mapped_column(
        "CropOperationId", BigInteger, primary_key=True, autoincrement=True
    )
    crop_id: Mapped[int] = mapped_column(
        "CropId",
        BigInteger,
        ForeignKey("agri.Crops.CropId", ondelete="NO ACTION", onupdate="NO ACTION"),
        nullable=False,
    )
    operation_name: Mapped[str] = mapped_column("OperationName", NVARCHAR(120), nullable=False)
    operation_code: Mapped[str] = mapped_column("OperationCode", VARCHAR(50), nullable=False)
    description: Mapped[str | None] = mapped_column("Description", NVARCHAR(1000), nullable=True)
    sequence_order: Mapped[int] = mapped_column("SequenceOrder", SmallInteger, nullable=False)
    is_active: Mapped[bool] = mapped_column(
        "IsActive", BIT, nullable=False, default=True, server_default=text("1")
    )
    created_at: Mapped[datetime] = mapped_column(
        "CreatedAt", DATETIME2(precision=0), nullable=False, server_default=text("sysutcdatetime()")
    )

    crop: Mapped[Crop] = relationship("Crop", back_populates="operations")
    equipment_categories: Mapped[list[OperationEquipmentCategory]] = relationship(
        "OperationEquipmentCategory",
        back_populates="crop_operation",
    )


class OperationEquipmentCategory(Base):
    """ORM mapping for [agri].[OperationEquipmentCategories]."""

    __tablename__ = "OperationEquipmentCategories"
    __table_args__ = {"schema": "agri"}

    operation_equipment_category_id: Mapped[int] = mapped_column(
        "OperationEquipmentCategoryId", BigInteger, primary_key=True, autoincrement=True
    )
    crop_operation_id: Mapped[int] = mapped_column(
        "CropOperationId",
        BigInteger,
        ForeignKey("agri.CropOperations.CropOperationId", ondelete="NO ACTION", onupdate="NO ACTION"),
        nullable=False,
    )
    category_id: Mapped[int] = mapped_column(
        "CategoryId",
        BigInteger,
        ForeignKey("market.EquipmentCategories.CategoryId", ondelete="NO ACTION", onupdate="NO ACTION"),
        nullable=False,
    )
    is_recommended: Mapped[bool] = mapped_column(
        "IsRecommended", BIT, nullable=False, default=True, server_default=text("1")
    )
    priority: Mapped[int] = mapped_column(
        "Priority", SmallInteger, nullable=False, default=1, server_default=text("1")
    )
    created_at: Mapped[datetime] = mapped_column(
        "CreatedAt", DATETIME2(precision=0), nullable=False, server_default=text("sysutcdatetime()")
    )

    crop_operation: Mapped[CropOperation] = relationship(
        "CropOperation",
        back_populates="equipment_categories",
    )
    category: Mapped[EquipmentCategory] = relationship(
        "EquipmentCategory",
        back_populates="operation_equipment_categories",
    )
