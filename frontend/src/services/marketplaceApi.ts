import type {
  ApiResult,
  AvailabilityBlock,
  AvailabilitySlotsResponse,
  BookingConflictSummary,
  CropItem,
  CropOperation,
  EquipmentCategory,
  EquipmentDetail,
  EquipmentImage,
  EquipmentListing,
  FeaturedReview,
  IntelligenceRecommendation,
  MarketplaceSearchParams,
  PricingBreakdown,
  RentalModel,
  RentalType,
  TimeSlot,
} from "@/types/marketplace";
import {
  extractApiError,
  httpClient,
  unwrapEnvelope,
} from "@/services/httpClient";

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

interface RawV1EquipmentImage {
  EquipmentImageId?: number;
  equipmentImageId?: number;
  ImageUrl?: string;
  imageUrl?: string;
  AltText?: string | null;
  altText?: string | null;
  DisplayOrder?: number;
  displayOrder?: number;
  IsPrimary?: boolean;
  isPrimary?: boolean;
}

export interface RawV1Equipment {
  EquipmentId?: number | string;
  equipmentId?: number | string;
  id?: number | string;
  EquipmentName?: string;
  equipmentName?: string;
  name?: string;
  Slug?: string;
  slug?: string;
  Description?: string;
  description?: string;
  Brand?: string | null;
  brand?: string | null;
  Model?: string | null;
  model?: string | null;
  ManufacturingYear?: number | null;
  manufacturingYear?: number | null;
  Condition?: string;
  condition?: string;
  CategoryId?: number | string;
  categoryId?: number | string;
  CategoryName?: string;
  categoryName?: string;
  CategorySlug?: string;
  categorySlug?: string;
  AddressId?: number | string | null;
  addressId?: number | string | null;
  LocationLabel?: string;
  locationLabel?: string;
  DistrictName?: string | null;
  districtName?: string | null;
  StateName?: string | null;
  stateName?: string | null;
  OwnerId?: number | string;
  ownerId?: number | string;
  OwnerName?: string;
  ownerName?: string;
  OwnerVerified?: boolean;
  ownerVerified?: boolean;
  RentalPricePerDay?: number;
  rentalPricePerDay?: number;
  rental_price_per_day?: number;
  RentalPricePerHour?: number | null;
  rentalPricePerHour?: number | null;
  rental_price_per_hour?: number | null;
  RentalModel?: string;
  rentalModel?: string;
  rental_model?: string;
  MinimumRentalHours?: number;
  minimumRentalHours?: number;
  minimum_rental_hours?: number;
  MaximumRentalHours?: number | null;
  maximumRentalHours?: number | null;
  maximum_rental_hours?: number | null;
  DriverIncluded?: boolean;
  driverIncluded?: boolean;
  driver_included?: boolean;
  FuelIncluded?: boolean;
  fuelIncluded?: boolean;
  fuel_included?: boolean;
  TransportationIncluded?: boolean;
  transportationIncluded?: boolean;
  transportation_included?: boolean;
  AdditionalHourlyCharge?: number;
  additionalHourlyCharge?: number;
  additional_hourly_charge?: number;
  TransportationCharge?: number;
  transportationCharge?: number;
  transportation_charge?: number;
  FuelCharge?: number;
  fuelCharge?: number;
  fuel_charge?: number;
  ServiceArea?: string | null;
  serviceArea?: string | null;
  service_area?: string | null;
  OperatingHoursStart?: string | null;
  operatingHoursStart?: string | null;
  operating_hours_start?: string | null;
  OperatingHoursEnd?: string | null;
  operatingHoursEnd?: string | null;
  operating_hours_end?: string | null;
  AvailableWeekdays?: string | null;
  availableWeekdays?: string | null;
  available_weekdays?: string | null;
  BookingNoticeHours?: number;
  bookingNoticeHours?: number;
  booking_notice_hours?: number;
  SecurityDeposit?: number;
  securityDeposit?: number;
  MinimumRentalDays?: number;
  minimumRentalDays?: number;
  MaximumRentalDays?: number | null;
  maximumRentalDays?: number | null;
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
  RowVersion?: string | null;
  rowVersion?: string | null;
  Images?: RawV1EquipmentImage[];
  images?: RawV1EquipmentImage[];
}

// Map a raw FastAPI equipment object into a typed EquipmentListing.
export function mapV1Equipment(item: RawV1Equipment): EquipmentListing {
  const district = item.DistrictName ?? item.districtName;
  const state = item.StateName ?? item.stateName;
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

  const rawModel = String(
    item.RentalModel ?? item.rentalModel ?? item.rental_model ?? "DAILY"
  ).toUpperCase();
  const rentalModel: RentalModel =
    rawModel === "HOURLY" || rawModel === "BOTH" ? rawModel : "DAILY";

  const rentalPricePerDay = Number(
    item.RentalPricePerDay ??
      item.rentalPricePerDay ??
      item.rental_price_per_day ??
      0
  );
  const rawHourly =
    item.RentalPricePerHour ??
    item.rentalPricePerHour ??
    item.rental_price_per_hour;
  const rentalPricePerHour =
    rawHourly !== undefined && rawHourly !== null && Number(rawHourly) > 0
      ? Number(rawHourly)
      : null;

  const isHourlyOnly = rentalModel === "HOURLY";
  const displayPrice =
    isHourlyOnly && rentalPricePerHour
      ? rentalPricePerHour
      : rentalPricePerDay > 0
        ? rentalPricePerDay
        : rentalPricePerHour ?? 0;

  return {
    id: String(item.EquipmentId ?? item.equipmentId ?? item.id ?? ""),
    name:
      item.EquipmentName ||
      item.equipmentName ||
      item.name ||
      "Agricultural Equipment",
    slug: item.Slug || item.slug,
    brand: item.Brand ?? item.brand ?? null,
    model: item.Model ?? item.model ?? null,
    condition: item.Condition ?? item.condition,
    categoryId: item.CategoryId ?? item.categoryId,
    categoryName: item.CategoryName || item.categoryName || "Equipment",
    categorySlug: item.CategorySlug || item.categorySlug,
    districtName: district ?? null,
    stateName: state ?? null,
    locationLabel,
    ownerId: item.OwnerId ?? item.ownerId,
    ownerName: item.OwnerName || item.ownerName || "Equipment Owner",
    ownerVerified: Boolean(item.OwnerVerified ?? item.ownerVerified),
    rentalPrice: displayPrice,
    pricingUnit: isHourlyOnly ? "per hour" : "per day",
    rentalModel,
    rentalPricePerDay,
    rentalPricePerHour,
    securityDeposit:
      item.SecurityDeposit !== undefined
        ? Number(item.SecurityDeposit)
        : item.securityDeposit !== undefined
          ? Number(item.securityDeposit)
          : undefined,
    minimumRentalDays: item.MinimumRentalDays ?? item.minimumRentalDays ?? 1,
    maximumRentalDays:
      item.MaximumRentalDays ?? item.maximumRentalDays ?? null,
    minimumRentalHours: Number(
      item.MinimumRentalHours ??
        item.minimumRentalHours ??
        item.minimum_rental_hours ??
        1
    ),
    maximumRentalHours:
      item.MaximumRentalHours ??
      item.maximumRentalHours ??
      item.maximum_rental_hours ??
      null,
    driverIncluded: Boolean(
      item.DriverIncluded ?? item.driverIncluded ?? item.driver_included ?? false
    ),
    fuelIncluded: Boolean(
      item.FuelIncluded ?? item.fuelIncluded ?? item.fuel_included ?? false
    ),
    transportationIncluded: Boolean(
      item.TransportationIncluded ??
        item.transportationIncluded ??
        item.transportation_included ??
        false
    ),
    additionalHourlyCharge: Number(
      item.AdditionalHourlyCharge ??
        item.additionalHourlyCharge ??
        item.additional_hourly_charge ??
        0
    ),
    transportationCharge: Number(
      item.TransportationCharge ??
        item.transportationCharge ??
        item.transportation_charge ??
        0
    ),
    fuelCharge: Number(
      item.FuelCharge ?? item.fuelCharge ?? item.fuel_charge ?? 0
    ),
    serviceArea:
      item.ServiceArea ?? item.serviceArea ?? item.service_area ?? null,
    operatingHoursStart:
      item.OperatingHoursStart ??
      item.operatingHoursStart ??
      item.operating_hours_start ??
      null,
    operatingHoursEnd:
      item.OperatingHoursEnd ??
      item.operatingHoursEnd ??
      item.operating_hours_end ??
      null,
    availableWeekdays:
      item.AvailableWeekdays ??
      item.availableWeekdays ??
      item.available_weekdays ??
      null,
    bookingNoticeHours: Number(
      item.BookingNoticeHours ??
        item.bookingNoticeHours ??
        item.booking_notice_hours ??
        0
    ),
    status,
    isAvailable,
    imageUrl: item.ImageUrl ?? item.imageUrl ?? null,
    averageRating: item.AverageRating ?? item.averageRating ?? null,
    reviewCount: item.ReviewCount ?? item.reviewCount ?? null,
  };
}

// Fetch active equipment categories from FastAPI /api/v1/categories.
export async function fetchCategories(): Promise<
  ApiResult<EquipmentCategory[]>
> {
  try {
    const res = await httpClient.get("/categories");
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
    return {
      data: [],
      source: "empty",
      error: extractApiError(err, "Unable to load categories"),
    };
  }
}

// Fetch published equipment listings from FastAPI /api/v1/equipment.
export async function fetchEquipmentListings(
  params: MarketplaceSearchParams = {}
): Promise<ApiResult<EquipmentListing[]>> {
  try {
    const res = await httpClient.get("/equipment", {
      params: {
        q: params.query || undefined,
        category: params.category || undefined,
        location: params.location || undefined,
        startDate: params.startDate || undefined,
        endDate: params.endDate || undefined,
        page: params.page || undefined,
        pageSize: params.pageSize || undefined,
      },
    });
    const rawList: RawV1Equipment[] =
      res.data?.data?.items || res.data?.equipment || res.data?.data || [];
    const items = Array.isArray(rawList) ? rawList.map(mapV1Equipment) : [];
    return { data: items, source: "v1" };
  } catch (err) {
    return {
      data: [],
      source: "empty",
      error: extractApiError(err, "Unable to connect to marketplace API"),
    };
  }
}

// Fetch full equipment details including gallery images from /api/v1/equipment/{id}.
export async function fetchEquipmentDetail(
  equipmentId: string | number
): Promise<EquipmentDetail> {
  const res = await httpClient.get(`/equipment/${equipmentId}`);
  const raw = unwrapEnvelope<RawV1Equipment>(res.data);
  const base = mapV1Equipment(raw);
  const rawImages = raw.Images ?? raw.images ?? [];
  const images: EquipmentImage[] = Array.isArray(rawImages)
    ? rawImages.map((img) => ({
        equipmentImageId: Number(
          img.EquipmentImageId ?? img.equipmentImageId ?? 0
        ),
        imageUrl: String(img.ImageUrl ?? img.imageUrl ?? ""),
        altText: img.AltText ?? img.altText ?? null,
        displayOrder: Number(img.DisplayOrder ?? img.displayOrder ?? 0),
        isPrimary: Boolean(img.IsPrimary ?? img.isPrimary),
      }))
    : [];

  return {
    ...base,
    description: String(raw.Description ?? raw.description ?? ""),
    manufacturingYear: raw.ManufacturingYear ?? raw.manufacturingYear ?? null,
    addressId: raw.AddressId ?? raw.addressId ?? null,
    rowVersion: raw.RowVersion ?? raw.rowVersion ?? null,
    images,
  };
}

// Normalize a raw time slot object from /api/v1/equipment/{id}/availability.
function mapTimeSlot(raw: Record<string, unknown>, availableDefault: boolean): TimeSlot {
  return {
    startAt: String(raw.startAt ?? raw.StartAt ?? raw.start_at ?? ""),
    endAt: String(raw.endAt ?? raw.EndAt ?? raw.end_at ?? ""),
    startTime: String(raw.startTime ?? raw.StartTime ?? raw.start_time ?? ""),
    endTime: String(raw.endTime ?? raw.EndTime ?? raw.end_time ?? ""),
    available: Boolean(raw.available ?? raw.Available ?? availableDefault),
    reason: (raw.reason ?? raw.Reason ?? null) as string | null,
  };
}

// Fetch availability: either raw blocks/ranges (no params) or structured time slots for a date.
export async function fetchEquipmentAvailability(
  equipmentId: string | number
): Promise<AvailabilityBlock[]>;
export async function fetchEquipmentAvailability(
  equipmentId: string | number,
  params: {
    date: string;
    rentalType?: RentalType;
    durationHours?: number;
  },
  signal?: AbortSignal
): Promise<AvailabilitySlotsResponse>;
export async function fetchEquipmentAvailability(
  equipmentId: string | number,
  params?: {
    date: string;
    rentalType?: RentalType;
    durationHours?: number;
  },
  signal?: AbortSignal
): Promise<AvailabilityBlock[] | AvailabilitySlotsResponse> {
  if (params && params.date) {
    const res = await httpClient.get(`/equipment/${equipmentId}/availability`, {
      params: {
        date: params.date,
        rentalType: params.rentalType || undefined,
        durationHours: params.durationHours || undefined,
      },
      signal,
    });
    const raw = unwrapEnvelope<Record<string, unknown>>(res.data);
    const rawAvailable = (raw?.availableSlots ?? raw?.available_slots ?? []) as Array<
      Record<string, unknown>
    >;
    const rawUnavailable = (raw?.unavailableSlots ?? raw?.unavailable_slots ?? []) as Array<
      Record<string, unknown>
    >;
    const rawMaintenance = (raw?.maintenanceBlocks ??
      raw?.maintenance_blocks ??
      raw?.blocks ??
      []) as Array<Record<string, unknown>>;
    const rawConflicts = (raw?.bookingConflicts ??
      raw?.booking_conflicts ??
      []) as Array<Record<string, unknown>>;
    const rawOpHours = (raw?.operatingHours ?? raw?.operating_hours) as
      | Record<string, unknown>
      | undefined;

    return {
      equipmentId: Number(raw?.equipmentId ?? raw?.equipment_id ?? equipmentId),
      date: (raw?.date as string | undefined) ?? params.date,
      rentalType: (raw?.rentalType ?? raw?.rental_type ?? params.rentalType) as
        | RentalType
        | undefined,
      operatingHours: rawOpHours
        ? {
            start: String(rawOpHours.start ?? "06:00"),
            end: String(rawOpHours.end ?? "20:00"),
          }
        : undefined,
      availableSlots: Array.isArray(rawAvailable)
        ? rawAvailable.map((s) => mapTimeSlot(s, true))
        : [],
      unavailableSlots: Array.isArray(rawUnavailable)
        ? rawUnavailable.map((s) => mapTimeSlot(s, false))
        : [],
      maintenanceBlocks: Array.isArray(rawMaintenance)
        ? rawMaintenance.map((b) => ({
            availabilityBlockId: Number(
              b.availabilityBlockId ?? b.AvailabilityBlockId ?? 0
            ),
            equipmentId: Number(b.equipmentId ?? b.EquipmentId ?? equipmentId),
            startAt: String(b.startAt ?? b.StartAt ?? ""),
            endAt: String(b.endAt ?? b.EndAt ?? ""),
            blockType: String(b.blockType ?? b.BlockType ?? "MAINTENANCE"),
            reason: (b.reason ?? b.Reason ?? null) as string | null,
          }))
        : [],
      bookingConflicts: Array.isArray(rawConflicts)
        ? rawConflicts.map(
            (c): BookingConflictSummary => ({
              startAt: String(c.startAt ?? c.StartAt ?? ""),
              endAt: String(c.endAt ?? c.EndAt ?? ""),
              status: String(c.status ?? c.Status ?? "BOOKED"),
            })
          )
        : [],
      minimumDuration:
        raw?.minimumDuration !== undefined
          ? Number(raw.minimumDuration)
          : undefined,
      maximumDuration:
        raw?.maximumDuration !== undefined && raw?.maximumDuration !== null
          ? Number(raw.maximumDuration)
          : null,
    };
  }

  const res = await httpClient.get(`/availability/equipment/${equipmentId}`, {
    signal,
  });
  const data = unwrapEnvelope<
    | {
        blocks?: Array<Record<string, unknown>>;
        bookedRanges?: Array<Record<string, unknown>>;
        items?: Array<Record<string, unknown>>;
      }
    | Array<Record<string, unknown>>
  >(res.data);

  if (Array.isArray(data)) {
    return data.map((b) => ({
      availabilityBlockId: Number(
        b.availabilityBlockId ?? b.AvailabilityBlockId ?? 0
      ),
      equipmentId: Number(b.equipmentId ?? b.EquipmentId ?? equipmentId),
      startAt: String(b.startAt ?? b.StartAt ?? ""),
      endAt: String(b.endAt ?? b.EndAt ?? ""),
      blockType: String(b.blockType ?? b.BlockType ?? "BOOKED"),
      reason: (b.reason ?? b.Reason ?? null) as string | null,
    }));
  }

  const rawBlocks = data?.blocks ?? data?.items ?? [];
  const rawBooked = data?.bookedRanges ?? [];

  const mappedBlocks: AvailabilityBlock[] = rawBlocks.map((b) => ({
    availabilityBlockId: Number(
      b.availabilityBlockId ?? b.AvailabilityBlockId ?? 0
    ),
    equipmentId: Number(b.equipmentId ?? b.EquipmentId ?? equipmentId),
    startAt: String(b.startAt ?? b.StartAt ?? ""),
    endAt: String(b.endAt ?? b.EndAt ?? ""),
    blockType: String(b.blockType ?? b.BlockType ?? "MAINTENANCE"),
    reason: (b.reason ?? b.Reason ?? null) as string | null,
  }));

  const mappedBooked: AvailabilityBlock[] = rawBooked.map((r) => ({
    availabilityBlockId: -Number(r.BookingId ?? r.bookingId ?? 0),
    equipmentId: Number(equipmentId),
    startAt: String(r.StartAt ?? r.startAt ?? ""),
    endAt: String(r.EndAt ?? r.endAt ?? ""),
    blockType: "BOOKED",
    reason: `Booking (${String(r.Status ?? r.status ?? "BOOKED")})`,
  }));

  return [...mappedBlocks, ...mappedBooked];
}

// Fetch featured farmer reviews from FastAPI /api/v1/reviews/featured.
export async function fetchFeaturedReviews(): Promise<
  ApiResult<FeaturedReview[]>
> {
  try {
    const res = await httpClient.get("/reviews/featured");
    const list = res.data?.data?.items || res.data?.reviews || [];
    if (!Array.isArray(list)) {
      return { data: [], source: "empty" };
    }
    return { data: list as FeaturedReview[], source: "v1" };
  } catch (err) {
    return {
      data: [],
      source: "empty",
      error: extractApiError(err, "Unable to load reviews"),
    };
  }
}

interface RawInterpretedQuery {
  crop?: string;
  cropName?: string;
  crop_name?: string;
  operation?: string;
  operationName?: string;
  operation_name?: string;
  operationKeyword?: string;
  operation_keyword?: string;
  category?: string;
  categoryName?: string;
  category_name?: string;
  categorySlug?: string;
  category_slug?: string;
  location?: string;
  district?: string;
  state?: string;
}

interface RawIntelligenceRecommendation {
  equipmentId?: string | number;
  EquipmentId?: string | number;
  equipment_id?: string | number;
  id?: string | number;
  equipmentName?: string;
  EquipmentName?: string;
  equipment_name?: string;
  name?: string;
  categoryName?: string;
  CategoryName?: string;
  category_name?: string;
  operationName?: string;
  OperationName?: string;
  operation_name?: string;
  cropName?: string;
  CropName?: string;
  crop_name?: string;
  locationLabel?: string;
  LocationLabel?: string;
  location_label?: string;
  districtName?: string;
  district_name?: string;
  stateName?: string;
  state_name?: string;
  availabilityStatus?: string;
  AvailabilityStatus?: string;
  availability_status?: string;
  isBookable?: boolean;
  IsBookable?: boolean;
  is_bookable?: boolean;
  bookable?: boolean;
  rentalPricePerDay?: number | string;
  RentalPricePerDay?: number | string;
  rental_price_per_day?: number | string;
  estimatedTotal?: number | string | null;
  estimated_total?: number | string | null;
  reason?: string;
  reasons?: string[];
}

// Normalize parsed query metadata from the intelligence search response.
function mapInterpretedQuery(raw?: RawInterpretedQuery | null): {
  crop?: string;
  operation?: string;
  category?: string;
  location?: string;
} {
  if (!raw || typeof raw !== "object") {
    return {};
  }
  return {
    crop: raw.crop ?? raw.cropName ?? raw.crop_name ?? undefined,
    operation:
      raw.operation ??
      raw.operationName ??
      raw.operation_name ??
      raw.operationKeyword ??
      raw.operation_keyword ??
      undefined,
    category:
      raw.category ??
      raw.categoryName ??
      raw.category_name ??
      raw.categorySlug ??
      raw.category_slug ??
      undefined,
    location: raw.location ?? raw.district ?? raw.state ?? undefined,
  };
}

// Map a raw intelligence recommendation record to a typed recommendation.
function mapIntelligenceRecommendation(
  raw: RawIntelligenceRecommendation,
  interpreted: { crop?: string; operation?: string }
): IntelligenceRecommendation {
  const isBookable = Boolean(
    raw.isBookable ?? raw.IsBookable ?? raw.is_bookable ?? raw.bookable ?? false
  );
  const locationParts = [
    raw.districtName ?? raw.district_name,
    raw.stateName ?? raw.state_name,
  ].filter(Boolean);
  const rawEstimatedTotal = raw.estimatedTotal ?? raw.estimated_total;
  const reasonText =
    raw.reason ||
    (Array.isArray(raw.reasons) ? raw.reasons.filter(Boolean).join(" ") : "") ||
    "Matched agricultural operation and marketplace criteria.";

  return {
    equipmentId: String(
      raw.equipmentId ?? raw.EquipmentId ?? raw.equipment_id ?? raw.id ?? ""
    ),
    equipmentName: String(
      raw.equipmentName ??
        raw.EquipmentName ??
        raw.equipment_name ??
        raw.name ??
        "Agricultural Equipment"
    ),
    categoryName: String(
      raw.categoryName ?? raw.CategoryName ?? raw.category_name ?? "Equipment"
    ),
    operationName: String(
      raw.operationName ??
        raw.OperationName ??
        raw.operation_name ??
        interpreted.operation ??
        "Field Operation"
    ),
    cropName:
      raw.cropName ??
      raw.CropName ??
      raw.crop_name ??
      interpreted.crop ??
      undefined,
    locationLabel: String(
      raw.locationLabel ??
        raw.LocationLabel ??
        raw.location_label ??
        (locationParts.length > 0
          ? locationParts.join(", ")
          : "Location verified on booking")
    ),
    availabilityStatus: String(
      raw.availabilityStatus ??
        raw.AvailabilityStatus ??
        raw.availability_status ??
        (isBookable ? "AVAILABLE" : "UNAVAILABLE")
    ),
    isBookable,
    rentalPricePerDay: Number(
      raw.rentalPricePerDay ??
        raw.RentalPricePerDay ??
        raw.rental_price_per_day ??
        0
    ),
    estimatedTotal:
      rawEstimatedTotal !== undefined && rawEstimatedTotal !== null
        ? Number(rawEstimatedTotal)
        : undefined,
    reason: reasonText,
  };
}

// Query the FastAPI intelligence search endpoint with natural language text.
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
    const res = await httpClient.post(
      "/intelligence/search",
      { query: prompt, location: location || undefined },
      { timeout: 12000 }
    );

    if (res.data?.success === false) {
      const apiError =
        res.data?.error?.message ||
        "Intelligent search request could not be completed";
      return {
        data: { interpretedQuery: {}, recommendations: [] },
        source: "empty",
        error: apiError,
      };
    }

    const envelopeData =
      res.data && typeof res.data === "object" && "data" in res.data
        ? res.data.data
        : res.data;
    const payload =
      envelopeData && typeof envelopeData === "object" ? envelopeData : {};

    const rawInterpreted: RawInterpretedQuery | undefined =
      payload.interpretedQuery ??
      payload.interpreted_query ??
      payload.parsedFilters ??
      payload.parsed_filters ??
      payload.filters;
    const interpretedQuery = mapInterpretedQuery(rawInterpreted);

    const rawRecommendations: unknown = Array.isArray(envelopeData)
      ? envelopeData
      : payload.recommendations ?? payload.items ?? payload.results ?? [];

    const recommendations = Array.isArray(rawRecommendations)
      ? (rawRecommendations as RawIntelligenceRecommendation[]).map((item) =>
          mapIntelligenceRecommendation(item, interpretedQuery)
        )
      : [];

    return {
      data: {
        interpretedQuery,
        recommendations,
      },
      source: "v1",
    };
  } catch (err) {
    return {
      data: { interpretedQuery: {}, recommendations: [] },
      source: "empty",
      error: extractApiError(
        err,
        "Intelligent search service is not connected yet"
      ),
    };
  }
}

// Fetch active agricultural crops from /api/v1/agriculture/crops.
export async function fetchCrops(): Promise<CropItem[]> {
  const res = await httpClient.get("/agriculture/crops");
  const data = unwrapEnvelope<{ items?: Array<Record<string, unknown>> }>(
    res.data
  );
  const items = data?.items ?? [];
  return items.map((c) => ({
    cropId: Number(c.CropId ?? c.cropId ?? 0),
    cropName: String(c.CropName ?? c.cropName ?? ""),
    scientificName: (c.ScientificName ?? c.scientificName ?? null) as
      | string
      | null,
    cropType: String(c.CropType ?? c.cropType ?? ""),
    description: (c.Description ?? c.description ?? null) as string | null,
  }));
}

// Fetch ordered field operations and category mappings for a crop.
export async function fetchCropOperations(
  cropId: number
): Promise<CropOperation[]> {
  const res = await httpClient.get(`/agriculture/crops/${cropId}/operations`);
  const data = unwrapEnvelope<{ items?: Array<Record<string, unknown>> }>(
    res.data
  );
  const items = data?.items ?? [];
  return items.map((op) => {
    const rawCats =
      (op.equipmentCategories as Array<Record<string, unknown>>) ?? [];
    return {
      cropOperationId: Number(op.CropOperationId ?? op.cropOperationId ?? 0),
      cropId: Number(op.CropId ?? op.cropId ?? cropId),
      operationName: String(op.OperationName ?? op.operationName ?? ""),
      operationCode: String(op.OperationCode ?? op.operationCode ?? ""),
      description: (op.Description ?? op.description ?? null) as string | null,
      sequenceOrder: Number(op.SequenceOrder ?? op.sequenceOrder ?? 0),
      equipmentCategories: rawCats.map((cat) => ({
        categoryId: Number(cat.CategoryId ?? cat.categoryId ?? 0),
        categoryName: String(cat.CategoryName ?? cat.categoryName ?? ""),
        categorySlug: String(cat.CategorySlug ?? cat.categorySlug ?? ""),
        isRecommended: Boolean(cat.IsRecommended ?? cat.isRecommended),
        priority: Number(cat.Priority ?? cat.priority ?? 0),
      })),
    };
  });
}

// Estimate deterministic rental pricing via POST /api/v1/intelligence/pricing/estimate.
export async function estimatePricing(payload: {
  equipmentId?: number;
  rentalType?: RentalType;
  rentalPricePerDay?: number;
  rentalPricePerHour?: number;
  securityDeposit?: number;
  rentalDays?: number;
  rentalHours?: number;
  startAt?: string;
  endAt?: string;
  includeTax?: boolean;
}): Promise<PricingBreakdown> {
  const res = await httpClient.post("/intelligence/pricing/estimate", payload);
  const raw = unwrapEnvelope<Record<string, unknown>>(res.data);
  const rawLineItems =
    (raw.lineItems as Array<Record<string, unknown>>) ?? [];
  return {
    currencyCode: String(raw.currencyCode ?? "INR"),
    rentalType: (raw.rentalType ?? raw.rental_type ?? payload.rentalType) as
      | RentalType
      | undefined,
    rentalDays: Number(raw.rentalDays ?? 1),
    rentalHours:
      raw.rentalHours !== undefined && raw.rentalHours !== null
        ? Number(raw.rentalHours)
        : raw.rental_hours !== undefined && raw.rental_hours !== null
          ? Number(raw.rental_hours)
          : null,
    rentalPricePerDay: Number(raw.rentalPricePerDay ?? 0),
    rentalPricePerHour:
      raw.rentalPricePerHour !== undefined && raw.rentalPricePerHour !== null
        ? Number(raw.rentalPricePerHour)
        : raw.rental_price_per_hour !== undefined &&
            raw.rental_price_per_hour !== null
          ? Number(raw.rental_price_per_hour)
          : null,
    baseRentalAmount: Number(raw.baseRentalAmount ?? 0),
    driverIncluded:
      raw.driverIncluded !== undefined
        ? Boolean(raw.driverIncluded)
        : undefined,
    transportationCharge:
      raw.transportationCharge !== undefined
        ? Number(raw.transportationCharge)
        : undefined,
    fuelCharge:
      raw.fuelCharge !== undefined ? Number(raw.fuelCharge) : undefined,
    additionalCharges:
      raw.additionalCharges !== undefined
        ? Number(raw.additionalCharges)
        : undefined,
    securityDeposit: Number(raw.securityDeposit ?? 0),
    bookingChargesTotal: Number(raw.bookingChargesTotal ?? 0),
    serviceFeeAmount: Number(raw.serviceFeeAmount ?? 0),
    discountTotal: Number(raw.discountTotal ?? 0),
    taxableAmount: Number(raw.taxableAmount ?? 0),
    taxRateBps: Number(raw.taxRateBps ?? 0),
    taxAmount: Number(raw.taxAmount ?? 0),
    netRentalCost: Number(raw.netRentalCost ?? 0),
    totalPayable: Number(raw.totalPayable ?? 0),
    estimatedTotal:
      raw.estimatedTotal !== undefined ? Number(raw.estimatedTotal) : undefined,
    lineItems: rawLineItems.map((li) => ({
      chargeType: String(li.chargeType ?? ""),
      description: String(li.description ?? ""),
      quantity: Number(li.quantity ?? 1),
      unitPrice: Number(li.unitPrice ?? 0),
      amount: Number(li.amount ?? 0),
      isRefundable: Boolean(li.isRefundable),
    })),
    priceSource:
      raw.priceSource === "DATABASE_LISTING"
        ? "DATABASE_LISTING"
        : "OWNER_LISTED_INPUT",
    notes: Array.isArray(raw.notes) ? raw.notes.map(String) : [],
  };
}
