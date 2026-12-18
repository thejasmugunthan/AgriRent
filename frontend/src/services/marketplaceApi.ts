import axios from "axios";
import type {
  ApiResult,
  EquipmentCategory,
  EquipmentListing,
  FeaturedReview,
  IntelligenceRecommendation,
  MarketplaceSearchParams,
} from "@/types/marketplace";

const API_ORIGIN =
  (import.meta as unknown as { env?: Record<string, string | undefined> }).env
    ?.VITE_API_BASE_URL || "http://localhost:5000";

const v1Client = axios.create({
  baseURL: `${API_ORIGIN}/api/v1`,
  timeout: 8000,
});

const legacyClient = axios.create({
  baseURL: `${API_ORIGIN}/api`,
  timeout: 8000,
});

function getAuthHeader(): Record<string, string> {
  try {
    const token = localStorage.getItem("token");
    return token ? { Authorization: `Bearer ${token}` } : {};
  } catch {
    return {};
  }
}

interface RawV1Category {
  CategoryId?: number;
  categoryId?: number;
  CategoryName?: string;
  categoryName?: string;
  CategorySlug?: string;
  categorySlug?: string;
  Description?: string | null;
  description?: string | null;
  ParentCategoryId?: number | null;
  parentCategoryId?: number | null;
  equipmentCount?: number | null;
}

interface RawV1Equipment {
  EquipmentId?: number | string;
  id?: number | string;
  EquipmentName?: string;
  equipmentName?: string;
  name?: string;
  Slug?: string;
  slug?: string;
  Brand?: string | null;
  brand?: string | null;
  Model?: string | null;
  model?: string | null;
  CategoryName?: string;
  categoryName?: string;
  CategorySlug?: string;
  categorySlug?: string;
  LocationLabel?: string;
  locationLabel?: string;
  DistrictName?: string;
  StateName?: string;
  OwnerName?: string;
  ownerName?: string;
  OwnerVerified?: boolean;
  ownerVerified?: boolean;
  RentalPricePerDay?: number;
  rentalPricePerDay?: number;
  SecurityDeposit?: number;
  securityDeposit?: number;
  Status?: string;
  status?: string;
  IsAvailable?: boolean;
  isAvailable?: boolean;
  ImageUrl?: string | null;
  imageUrl?: string | null;
  AverageRating?: number | null;
  averageRating?: number | null;
  ReviewCount?: number | null;
  reviewCount?: number | null;
}

interface RawLegacyMachine {
  _id: string;
  name?: string;
  type?: string;
  brand?: string;
  model?: string;
  pincode?: string;
  rentPerHour?: number;
  available?: boolean;
  image_url?: string;
  averageRating?: number;
  ratings?: unknown[];
  ownerId?: { name?: string } | string;
  meta?: { brand?: string; model?: string; location?: string };
}

function mapV1Equipment(item: RawV1Equipment): EquipmentListing {
  const district = item.DistrictName;
  const state = item.StateName;
  const locationLabel =
    item.LocationLabel ||
    item.locationLabel ||
    [district, state].filter(Boolean).join(", ") ||
    "Location verified on booking";

  const status = String(item.Status || item.status || "PUBLISHED");
  const isAvailable =
    item.IsAvailable ??
    item.isAvailable ??
    status.toUpperCase() === "PUBLISHED";

  return {
    id: String(item.EquipmentId ?? item.id ?? ""),
    name: item.EquipmentName || item.equipmentName || item.name || "Agricultural Equipment",
    slug: item.Slug || item.slug,
    brand: item.Brand ?? item.brand ?? null,
    model: item.Model ?? item.model ?? null,
    categoryName: item.CategoryName || item.categoryName || "Equipment",
    categorySlug: item.CategorySlug || item.categorySlug,
    locationLabel,
    ownerName: item.OwnerName || item.ownerName || "Equipment Owner",
    ownerVerified: Boolean(item.OwnerVerified ?? item.ownerVerified),
    rentalPrice: Number(item.RentalPricePerDay ?? item.rentalPricePerDay ?? 0),
    pricingUnit: "per day",
    securityDeposit:
      item.SecurityDeposit !== undefined
        ? Number(item.SecurityDeposit)
        : item.securityDeposit !== undefined
          ? Number(item.securityDeposit)
          : undefined,
    status,
    isAvailable,
    imageUrl: item.ImageUrl ?? item.imageUrl ?? null,
    averageRating: item.AverageRating ?? item.averageRating ?? null,
    reviewCount: item.ReviewCount ?? item.reviewCount ?? null,
  };
}

function mapLegacyMachine(m: RawLegacyMachine): EquipmentListing {
  const ownerName =
    typeof m.ownerId === "object" && m.ownerId?.name
      ? m.ownerId.name
      : "Verified Listing Owner";
  const isAvailable = m.available !== false;
  return {
    id: m._id,
    name: m.name || "Agricultural Machine",
    brand: m.brand || m.meta?.brand || null,
    model: m.model || m.meta?.model || null,
    categoryName: m.type || "Equipment",
    categorySlug: (m.type || "equipment").toLowerCase().replace(/\s+/g, "-"),
    locationLabel:
      m.meta?.location || (m.pincode ? `Pincode ${m.pincode}` : "India"),
    ownerName,
    ownerVerified: false,
    rentalPrice: Number(m.rentPerHour || 0),
    pricingUnit: "per hour",
    status: isAvailable ? "PUBLISHED" : "UNAVAILABLE",
    isAvailable,
    imageUrl: m.image_url || null,
    averageRating:
      m.ratings && m.ratings.length > 0 ? Number(m.averageRating || 0) : null,
    reviewCount: m.ratings ? m.ratings.length : null,
  };
}

export async function fetchCategories(): Promise<ApiResult<EquipmentCategory[]>> {
  try {
    const res = await v1Client.get("/categories", { headers: getAuthHeader() });
    const rawList: RawV1Category[] =
      res.data?.data?.items || res.data?.categories || res.data?.data || [];
    if (!Array.isArray(rawList)) {
      return { data: [], source: "empty" };
    }
    const items: EquipmentCategory[] = rawList.map((c) => ({
      categoryId: c.CategoryId ?? c.categoryId ?? "",
      categoryName: c.CategoryName ?? c.categoryName ?? "",
      categorySlug: c.CategorySlug ?? c.categorySlug ?? "",
      description: c.Description ?? c.description ?? null,
      parentCategoryId: c.ParentCategoryId ?? c.parentCategoryId ?? null,
      equipmentCount:
        typeof c.equipmentCount === "number" ? c.equipmentCount : null,
    }));
    return { data: items, source: "v1" };
  } catch (err) {
    const message =
      err instanceof Error ? err.message : "Unable to load categories";
    return { data: [], source: "empty", error: message };
  }
}

export async function fetchEquipmentListings(
  params: MarketplaceSearchParams = {}
): Promise<ApiResult<EquipmentListing[]>> {
  try {
    const res = await v1Client.get("/equipment", {
      params: {
        q: params.query || undefined,
        category: params.category || undefined,
        location: params.location || undefined,
        startDate: params.startDate || undefined,
        endDate: params.endDate || undefined,
      },
      headers: getAuthHeader(),
    });
    const rawList: RawV1Equipment[] =
      res.data?.data?.items || res.data?.equipment || res.data?.data || [];
    const items = Array.isArray(rawList) ? rawList.map(mapV1Equipment) : [];
    return { data: items, source: "v1" };
  } catch (v1Error) {
    // Fallback to existing legacy /api/machines endpoint if /api/v1/equipment is not yet mounted
    try {
      const legacyRes = await legacyClient.get("/machines", {
        headers: getAuthHeader(),
      });
      const list: RawLegacyMachine[] = Array.isArray(legacyRes.data)
        ? legacyRes.data
        : legacyRes.data?.machines || [];
      let mapped = list.map(mapLegacyMachine);

      if (params.query) {
        const q = params.query.trim().toLowerCase();
        mapped = mapped.filter(
          (item) =>
            item.name.toLowerCase().includes(q) ||
            item.categoryName.toLowerCase().includes(q) ||
            (item.brand || "").toLowerCase().includes(q)
        );
      }
      if (params.category) {
        const c = params.category.trim().toLowerCase();
        mapped = mapped.filter(
          (item) =>
            item.categoryName.toLowerCase().includes(c) ||
            (item.categorySlug || "").toLowerCase().includes(c)
        );
      }
      if (params.location) {
        const loc = params.location.trim().toLowerCase();
        mapped = mapped.filter((item) =>
          item.locationLabel.toLowerCase().includes(loc)
        );
      }

      return { data: mapped, source: "legacy" };
    } catch {
      const message =
        v1Error instanceof Error
          ? v1Error.message
          : "Unable to connect to marketplace API";
      return { data: [], source: "empty", error: message };
    }
  }
}

export async function fetchFeaturedReviews(): Promise<ApiResult<FeaturedReview[]>> {
  try {
    const res = await v1Client.get("/reviews/featured", {
      headers: getAuthHeader(),
    });
    const list = res.data?.data?.items || res.data?.reviews || [];
    if (!Array.isArray(list)) {
      return { data: [], source: "empty" };
    }
    return { data: list as FeaturedReview[], source: "v1" };
  } catch (err) {
    const message =
      err instanceof Error ? err.message : "Unable to load reviews";
    return { data: [], source: "empty", error: message };
  }
}

export async function queryIntelligentSearch(
  prompt: string,
  location?: string
): Promise<
  ApiResult<{
    interpretedQuery: {
      crop?: string;
      operation?: string;
      category?: string;
      location?: string;
    };
    recommendations: IntelligenceRecommendation[];
  }>
> {
  try {
    const res = await v1Client.post(
      "/intelligence/search",
      { query: prompt, location: location || undefined },
      { headers: getAuthHeader() }
    );
    const payload = res.data?.data || res.data || {};
    return {
      data: {
        interpretedQuery: payload.interpretedQuery || {},
        recommendations: Array.isArray(payload.recommendations)
          ? payload.recommendations
          : [],
      },
      source: "v1",
    };
  } catch (err) {
    const message =
      err instanceof Error
        ? err.message
        : "Intelligent search service is not connected yet";
    return {
      data: { interpretedQuery: {}, recommendations: [] },
      source: "empty",
      error: message,
    };
  }
}
