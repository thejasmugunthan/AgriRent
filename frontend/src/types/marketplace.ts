export interface EquipmentCategory {
  categoryId: number | string;
  categoryName: string;
  categorySlug: string;
  description?: string | null;
  parentCategoryId?: number | string | null;
  equipmentCount?: number | null;
  imageUrl?: string;
}

export interface EquipmentListing {
  id: string;
  name: string;
  slug?: string;
  brand?: string | null;
  model?: string | null;
  categoryName: string;
  categorySlug?: string;
  locationLabel: string;
  ownerName: string;
  ownerVerified?: boolean;
  rentalPrice: number;
  pricingUnit: "per day" | "per hour";
  securityDeposit?: number;
  status: string;
  isAvailable: boolean;
  imageUrl?: string | null;
  averageRating?: number | null;
  reviewCount?: number | null;
}

export interface MarketplaceSearchParams {
  query?: string;
  category?: string;
  location?: string;
  startDate?: string;
  endDate?: string;
}

export interface FeaturedReview {
  reviewId: string;
  reviewerName: string;
  locationLabel: string;
  equipmentName?: string;
  rating: number;
  title?: string | null;
  comment: string;
  createdAt?: string;
}

export interface IntelligenceRecommendation {
  equipmentId: string;
  equipmentName: string;
  categoryName: string;
  operationName: string;
  cropName?: string;
  locationLabel: string;
  availabilityStatus: string;
  isBookable: boolean;
  rentalPricePerDay: number;
  estimatedTotal?: number;
  reason: string;
}

export interface ApiResult<T> {
  data: T;
  source: "v1" | "legacy" | "empty";
  error?: string;
}
