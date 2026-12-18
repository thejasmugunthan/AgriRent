from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class CropItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    CropId: int
    CropName: str
    ScientificName: str | None = None
    CropType: str
    Description: str | None = None


class CropListData(BaseModel):
    items: list[CropItem]


class OperationCategoryMapping(BaseModel):
    OperationEquipmentCategoryId: int
    CategoryId: int
    CategoryName: str
    CategorySlug: str
    IsRecommended: bool
    Priority: int


class CropOperationItem(BaseModel):
    CropOperationId: int
    CropId: int
    OperationName: str
    OperationCode: str
    Description: str | None = None
    SequenceOrder: int
    equipmentCategories: list[OperationCategoryMapping] = []


class CropOperationsData(BaseModel):
    crop: CropItem
    items: list[CropOperationItem]
