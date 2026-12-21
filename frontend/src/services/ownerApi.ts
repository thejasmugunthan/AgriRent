import type {
  AvailabilityBlock,
  EquipmentDetail,
  EquipmentListing,
  PaginationMeta,
  RentalModel,
} from "@/types/marketplace";
import { httpClient, unwrapEnvelope } from "@/services/httpClient";
import {
  mapV1Equipment,
  type RawV1Equipment,
} from "@/services/marketplaceApi";

export interface CreateEquipmentPayload {
  categoryId: number;
  addressId: number;
  equipmentName: string;
  description: string;
  brand?: string;
  model?: string;
  manufacturingYear?: number;
  condition: string;
  rentalModel?: RentalModel;
  rentalPricePerDay?: number | null;
  rentalPricePerHour?: number | null;
  securityDeposit?: number;
  minimumRentalDays?: number;
  maximumRentalDays?: number | null;
  minimumRentalHours?: number;
  maximumRentalHours?: number | null;
  driverIncluded?: boolean;
  fuelIncluded?: boolean;
  transportationIncluded?: boolean;
  additionalHourlyCharge?: number;
  transportationCharge?: number;
  fuelCharge?: number;
  serviceArea?: string;
  operatingHoursStart?: string;
  operatingHoursEnd?: string;
  availableWeekdays?: string;
  bookingNoticeHours?: number;
  status?: "DRAFT" | "PENDING_APPROVAL" | "PUBLISHED" | "UNAVAILABLE";
}

export interface UpdateEquipmentPayload extends Partial<CreateEquipmentPayload> {
  rowVersion?: string | null;
}

export interface FetchOwnerEquipmentOptions {
  page?: number;
  pageSize?: number;
  status?: string;
  signal?: AbortSignal;
}

export interface PaginatedOwnerEquipment {
  items: EquipmentListing[];
  pagination: PaginationMeta;
}

// Fetch a paginated page of equipment listings owned by the signed-in owner.
export async function fetchOwnerEquipmentPaginated(
  options: FetchOwnerEquipmentOptions = {}
): Promise<PaginatedOwnerEquipment> {
  const params: Record<string, string | number> = {};
  if (options.page !== undefined) params.page = options.page;
  if (options.pageSize !== undefined) params.pageSize = options.pageSize;
  if (options.status) params.status = options.status;

  const res = await httpClient.get("/equipment/owner/me", {
    params,
    signal: options.signal,
  });
  const data = unwrapEnvelope<
    | { items?: RawV1Equipment[]; pagination?: PaginationMeta }
    | RawV1Equipment[]
  >(res.data);

  const rawItems = Array.isArray(data) ? data : data?.items ?? [];
  const items = rawItems.map(mapV1Equipment);
  const pagination: PaginationMeta =
    !Array.isArray(data) && data?.pagination
      ? data.pagination
      : {
          page: options.page ?? 1,
          pageSize: options.pageSize ?? Math.max(items.length, 1),
          totalItems: items.length,
          totalPages: 1,
          hasNextPage: false,
          hasPrevPage: false,
        };

  return { items, pagination };
}

// Fetch equipment listings owned by the signed-in owner (supports AbortSignal).
export async function fetchOwnerEquipment(
  optionsOrSignal?: FetchOwnerEquipmentOptions | AbortSignal
): Promise<EquipmentListing[]> {
  const options: FetchOwnerEquipmentOptions =
    optionsOrSignal && "aborted" in optionsOrSignal
      ? { signal: optionsOrSignal }
      : optionsOrSignal ?? {};
  const { items } = await fetchOwnerEquipmentPaginated(options);
  return items;
}

// Create a new equipment listing via POST /api/v1/equipment.
export async function createOwnerEquipment(
  payload: CreateEquipmentPayload,
  signal?: AbortSignal
): Promise<EquipmentDetail> {
  const res = await httpClient.post("/equipment", payload, { signal });
  const raw = unwrapEnvelope<RawV1Equipment>(res.data);
  const mapped = mapV1Equipment(raw);
  return {
    ...mapped,
    description: String(raw.Description ?? raw.description ?? payload.description),
    manufacturingYear: raw.ManufacturingYear ?? raw.manufacturingYear ?? null,
    addressId: raw.AddressId ?? raw.addressId ?? payload.addressId,
    rowVersion: raw.RowVersion ?? raw.rowVersion ?? null,
    images: [],
  };
}

// Update an existing equipment listing via PATCH /api/v1/equipment/{id}.
export async function updateOwnerEquipment(
  equipmentId: number | string,
  payload: UpdateEquipmentPayload,
  signal?: AbortSignal
): Promise<EquipmentListing> {
  const res = await httpClient.patch(`/equipment/${equipmentId}`, payload, {
    signal,
  });
  const raw = unwrapEnvelope<RawV1Equipment>(res.data);
  return mapV1Equipment(raw);
}

// Delete an equipment listing via DELETE /api/v1/equipment/{id}.
export async function deleteOwnerEquipment(
  equipmentId: number | string,
  signal?: AbortSignal
): Promise<void> {
  await httpClient.delete(`/equipment/${equipmentId}`, { signal });
}

// Attach an uploaded image URL and storageKey to an equipment listing.
export async function addEquipmentImage(
  equipmentId: number | string,
  payload: {
    imageUrl: string;
    storageKey: string;
    altText?: string;
    displayOrder?: number;
    isPrimary?: boolean;
  }
): Promise<void> {
  await httpClient.post(`/equipment/${equipmentId}/images`, payload);
}

// Create a maintenance or owner availability block for an equipment listing.
export async function createAvailabilityBlock(
  equipmentId: number | string,
  payload: {
    startAt: string;
    endAt: string;
    blockType: string;
    reason?: string;
  }
): Promise<AvailabilityBlock> {
  const res = await httpClient.post(
    `/availability/equipment/${equipmentId}`,
    payload
  );
  const raw = unwrapEnvelope<Record<string, unknown>>(res.data);
  return {
    availabilityBlockId: Number(
      raw.availabilityBlockId ?? raw.AvailabilityBlockId ?? 0
    ),
    equipmentId: Number(raw.equipmentId ?? raw.EquipmentId ?? equipmentId),
    startAt: String(raw.startAt ?? raw.StartAt ?? payload.startAt),
    endAt: String(raw.endAt ?? raw.EndAt ?? payload.endAt),
    blockType: String(raw.blockType ?? raw.BlockType ?? payload.blockType),
    reason: (raw.reason ?? raw.Reason ?? payload.reason ?? null) as
      | string
      | null,
  };
}

export interface RentalConfigurationFormState {
  rentalModel: RentalModel;
  hourlyPrice: string;
  dailyPrice: string;
  minimumRentalDays: string;
  maximumRentalDays: string;
  minimumRentalHours: string;
  maximumRentalHours: string;
  driverIncluded: boolean;
  fuelIncluded: boolean;
  transportationIncluded: boolean;
  additionalHourlyCharge: string;
  transportationCharge: string;
  fuelCharge: string;
  securityDeposit: string;
  serviceArea: string;
  operatingHoursStart: string;
  operatingHoursEnd: string;
  availableWeekdays: string[];
  bookingNoticeHours: string;
}

export const WEEKDAY_OPTIONS = [
  "MON",
  "TUE",
  "WED",
  "THU",
  "FRI",
  "SAT",
  "SUN",
] as const;

// Validate rental configuration fields against backend rules and return an error message or null.
export function validateRentalConfiguration(
  config: RentalConfigurationFormState
): string | null {
  const supportsHourly =
    config.rentalModel === "HOURLY" || config.rentalModel === "BOTH";
  const supportsDaily =
    config.rentalModel === "DAILY" || config.rentalModel === "BOTH";

  if (supportsHourly) {
    const hourly = Number(config.hourlyPrice);
    if (!config.hourlyPrice || Number.isNaN(hourly) || hourly <= 0) {
      return "Hourly rental price must be greater than zero for hourly rentals.";
    }
    const minHours = Number(config.minimumRentalHours || 1);
    if (!Number.isInteger(minHours) || minHours < 1) {
      return "Minimum rental hours must be at least 1.";
    }
    if (config.maximumRentalHours.trim() !== "") {
      const maxHours = Number(config.maximumRentalHours);
      if (!Number.isInteger(maxHours) || maxHours < minHours) {
        return "Maximum rental hours must be greater than or equal to minimum rental hours.";
      }
    }
    const timePattern = /^([01]\d|2[0-3]):[0-5]\d$/;
    if (
      (config.operatingHoursStart && !timePattern.test(config.operatingHoursStart)) ||
      (config.operatingHoursEnd && !timePattern.test(config.operatingHoursEnd))
    ) {
      return "Operating hours must be in valid HH:MM format.";
    }
    if (
      config.operatingHoursStart &&
      config.operatingHoursEnd &&
      config.operatingHoursStart >= config.operatingHoursEnd
    ) {
      return "Operating start time must be earlier than operating end time.";
    }
  }

  if (supportsDaily) {
    const daily = Number(config.dailyPrice);
    if (!config.dailyPrice || Number.isNaN(daily) || daily <= 0) {
      return "Daily rental price must be greater than zero for daily rentals.";
    }
    const minDays = Number(config.minimumRentalDays || 1);
    if (!Number.isInteger(minDays) || minDays < 1) {
      return "Minimum rental days must be at least 1.";
    }
    if (config.maximumRentalDays.trim() !== "") {
      const maxDays = Number(config.maximumRentalDays);
      if (!Number.isInteger(maxDays) || maxDays < minDays) {
        return "Maximum rental days must be greater than or equal to minimum rental days.";
      }
    }
  }

  const nonNegativeChecks: Array<[string, string]> = [
    ["Security deposit", config.securityDeposit],
    ["Additional hourly charge", config.additionalHourlyCharge],
    ["Transportation charge", config.transportationCharge],
    ["Fuel charge", config.fuelCharge],
    ["Booking notice hours", config.bookingNoticeHours],
  ];
  for (const [label, raw] of nonNegativeChecks) {
    if (raw.trim() !== "") {
      const val = Number(raw);
      if (Number.isNaN(val) || val < 0) {
        return `${label} cannot be negative.`;
      }
    }
  }

  return null;
}

// Convert rental configuration form state into API payload fields.
export function buildRentalPayload(config: RentalConfigurationFormState) {
  const supportsHourly =
    config.rentalModel === "HOURLY" || config.rentalModel === "BOTH";
  const supportsDaily =
    config.rentalModel === "DAILY" || config.rentalModel === "BOTH";

  return {
    rentalModel: config.rentalModel,
    rentalPricePerHour: supportsHourly ? Number(config.hourlyPrice) : null,
    rentalPricePerDay: supportsDaily
      ? Number(config.dailyPrice)
      : Number(config.hourlyPrice || 0) * 8 || 1,
    securityDeposit: Number(config.securityDeposit || 0),
    minimumRentalDays: supportsDaily ? Number(config.minimumRentalDays || 1) : 1,
    maximumRentalDays:
      supportsDaily && config.maximumRentalDays.trim() !== ""
        ? Number(config.maximumRentalDays)
        : null,
    minimumRentalHours: supportsHourly
      ? Number(config.minimumRentalHours || 1)
      : 1,
    maximumRentalHours:
      supportsHourly && config.maximumRentalHours.trim() !== ""
        ? Number(config.maximumRentalHours)
        : null,
    driverIncluded: config.driverIncluded,
    fuelIncluded: config.fuelIncluded,
    transportationIncluded: config.transportationIncluded,
    additionalHourlyCharge: supportsHourly
      ? Number(config.additionalHourlyCharge || 0)
      : 0,
    transportationCharge: config.transportationIncluded
      ? 0
      : Number(config.transportationCharge || 0),
    fuelCharge: config.fuelIncluded ? 0 : Number(config.fuelCharge || 0),
    serviceArea: config.serviceArea.trim() || undefined,
    operatingHoursStart: supportsHourly
      ? config.operatingHoursStart || undefined
      : undefined,
    operatingHoursEnd: supportsHourly
      ? config.operatingHoursEnd || undefined
      : undefined,
    availableWeekdays:
      config.availableWeekdays.length > 0
        ? config.availableWeekdays.join(",")
        : undefined,
    bookingNoticeHours: Number(config.bookingNoticeHours || 0),
  };
}

// Remove an availability block by block ID.
export async function deleteAvailabilityBlock(
  equipmentId: number | string,
  blockId: number
): Promise<void> {
  await httpClient.delete(
    `/availability/equipment/${equipmentId}/${blockId}`
  );
}
