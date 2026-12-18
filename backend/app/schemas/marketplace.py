from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class ResponseMeta(BaseModel):
    requestId: str | None = None


class PaginationMeta(BaseModel):
    page: int
    pageSize: int
    totalItems: int
    totalPages: int
    hasNextPage: bool
    hasPrevPage: bool


class CategoryItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    CategoryId: int
    CategoryName: str
    CategorySlug: str
    Description: str | None = None
    ParentCategoryId: int | None = None
    equipmentCount: int = 0


class CategoryListData(BaseModel):
    items: list[CategoryItem]


class EquipmentImageItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    EquipmentImageId: int
    ImageUrl: str
    AltText: str | None = None
    DisplayOrder: int
    IsPrimary: bool


class EquipmentListItem(BaseModel):
    EquipmentId: int
    EquipmentName: str
    Slug: str
    Brand: str | None = None
    Model: str | None = None
    Condition: str
    CategoryId: int
    CategoryName: str
    CategorySlug: str
    DistrictName: str | None = None
    StateName: str | None = None
    LocationLabel: str
    OwnerId: int
    OwnerName: str
    OwnerVerified: bool
    RentalPricePerDay: float
    SecurityDeposit: float
    MinimumRentalDays: int
    MaximumRentalDays: int | None = None
    Status: str
    IsAvailable: bool
    ImageUrl: str | None = None
    AverageRating: float | None = None
    ReviewCount: int = 0


class EquipmentDetail(EquipmentListItem):
    Description: str
    ManufacturingYear: int | None = None
    Images: list[EquipmentImageItem] = []


class EquipmentListData(BaseModel):
    items: list[EquipmentListItem]
    pagination: PaginationMeta


class FeaturedReviewItem(BaseModel):
    reviewId: str
    reviewerName: str
    locationLabel: str
    equipmentName: str | None = None
    rating: int
    title: str | None = None
    comment: str
    createdAt: str | None = None


class FeaturedReviewsData(BaseModel):
    items: list[FeaturedReviewItem]
