import axios from "axios";
import type {
  BookingCreateRequest,
  BookingRecord,
  FarmerAnalyticsData,
  OwnerAnalyticsData,
} from "@/types/marketplace";
import { extractApiError, httpClient, unwrapEnvelope } from "@/services/httpClient";

type RawRecord = Record<string, unknown>;

// Normalize a backend booking object into a typed BookingRecord.
function normalizeBooking(raw: RawRecord): BookingRecord {
  const equipment = (raw.equipment as RawRecord | undefined) ?? {};
  const renter = (raw.renter as RawRecord | undefined) ?? {};
  const owner = (raw.owner as RawRecord | undefined) ?? {};

  return {
    bookingId: Number(raw.bookingId ?? raw.BookingId ?? raw.id ?? 0),
    bookingNumber: String(
      raw.bookingNumber ?? raw.BookingNumber ?? `BK-${raw.bookingId ?? ""}`
    ),
    equipmentId: Number(
      raw.equipmentId ?? raw.EquipmentId ?? equipment.equipmentId ?? 0
    ),
    equipmentName: String(
      raw.equipmentName ??
        raw.EquipmentName ??
        equipment.equipmentName ??
        equipment.EquipmentName ??
        "Agricultural Equipment"
    ),
    equipmentImageUrl: (raw.equipmentImageUrl ??
      raw.imageUrl ??
      equipment.imageUrl ??
      equipment.ImageUrl ??
      null) as string | null,
    categoryName: (raw.categoryName ??
      equipment.categoryName ??
      undefined) as string | undefined,
    renterId: Number(raw.renterId ?? raw.RenterId ?? renter.userId ?? 0),
    renterName: (raw.renterName ??
      raw.RenterName ??
      renter.fullName ??
      ([renter.firstName, renter.lastName].filter(Boolean).join(" ") ||
        undefined)) as string | undefined,
    renterPhone: (raw.renterPhone ?? renter.phoneNumber ?? null) as
      | string
      | null,
    ownerId:
      raw.ownerId !== undefined
        ? Number(raw.ownerId)
        : raw.OwnerId !== undefined
          ? Number(raw.OwnerId)
          : owner.userId !== undefined
            ? Number(owner.userId)
            : undefined,
    ownerName: (raw.ownerName ??
      raw.OwnerName ??
      owner.fullName ??
      ([owner.firstName, owner.lastName].filter(Boolean).join(" ") ||
        undefined)) as string | undefined,
    ownerPhone: (raw.ownerPhone ?? owner.phoneNumber ?? null) as
      | string
      | null,
    startAt: String(raw.startAt ?? raw.StartAt ?? ""),
    endAt: String(raw.endAt ?? raw.EndAt ?? ""),
    rentalType: (raw.rentalType ?? raw.RentalType ?? raw.rental_type ?? "daily") as
      | "hourly"
      | "daily",
    rentalDays: Number(raw.rentalDays ?? raw.RentalDays ?? 1),
    rentalHours:
      raw.rentalHours !== undefined && raw.rentalHours !== null
        ? Number(raw.rentalHours)
        : raw.RentalHours !== undefined && raw.RentalHours !== null
          ? Number(raw.RentalHours)
          : null,
    rentalPricePerDay: Number(
      raw.rentalPricePerDay ?? raw.RentalPricePerDay ?? 0
    ),
    rentalPricePerHour:
      raw.rentalPricePerHour !== undefined && raw.rentalPricePerHour !== null
        ? Number(raw.rentalPricePerHour)
        : raw.RentalPricePerHour !== undefined && raw.RentalPricePerHour !== null
          ? Number(raw.RentalPricePerHour)
          : null,
    driverIncluded:
      raw.driverIncluded !== undefined
        ? Boolean(raw.driverIncluded)
        : raw.DriverIncluded !== undefined
          ? Boolean(raw.DriverIncluded)
          : undefined,
    fuelIncluded:
      raw.fuelIncluded !== undefined
        ? Boolean(raw.fuelIncluded)
        : raw.FuelIncluded !== undefined
          ? Boolean(raw.FuelIncluded)
          : undefined,
    transportationIncluded:
      raw.transportationIncluded !== undefined
        ? Boolean(raw.transportationIncluded)
        : raw.TransportationIncluded !== undefined
          ? Boolean(raw.TransportationIncluded)
          : undefined,
    securityDeposit: Number(raw.securityDeposit ?? raw.SecurityDeposit ?? 0),
    subTotal: Number(raw.subTotal ?? raw.SubTotal ?? 0),
    totalAmount: Number(raw.totalAmount ?? raw.TotalAmount ?? 0),
    currencyCode: String(raw.currencyCode ?? raw.CurrencyCode ?? "INR"),
    status: String(raw.status ?? raw.Status ?? "PENDING").toUpperCase(),
    holdExpiresAt: (raw.holdExpiresAt ??
      raw.HoldExpiresAt ??
      raw.hold_expires_at ??
      null) as string | null,
    renterNotes: (raw.renterNotes ?? raw.RenterNotes ?? null) as
      | string
      | null,
    cancellationReason: (raw.cancellationReason ??
      raw.CancellationReason ??
      null) as string | null,
    createdAt: (raw.createdAt ?? raw.CreatedAt ?? undefined) as
      | string
      | undefined,
  };
}

export class BookingConflictError extends Error {
  readonly code = "BOOKING_CONFLICT";
  readonly status = 409;

  constructor(message: string) {
    super(message);
    this.name = "BookingConflictError";
  }
}

// Create a new equipment booking via POST /api/v1/bookings.
export async function createBooking(
  payload: BookingCreateRequest & { pickupAddressId?: number }
): Promise<BookingRecord> {
  try {
    const res = await httpClient.post("/bookings", {
      ...payload,
      rentalType: payload.rentalType ?? "daily",
    });
    const data = unwrapEnvelope<RawRecord>(res.data);
    return normalizeBooking(data);
  } catch (err) {
    if (axios.isAxiosError(err) && err.response?.status === 409) {
      const conflictMsg = extractApiError(
        err,
        "This time slot or date range was just reserved. Please pick another available slot."
      );
      throw new BookingConflictError(conflictMsg);
    }
    throw err;
  }
}

// Fetch bookings scoped to either the signed-in farmer or equipment owner.
export async function fetchBookings(
  scope: "farmer" | "owner"
): Promise<BookingRecord[]> {
  const res = await httpClient.get("/bookings", { params: { scope } });
  const data = unwrapEnvelope<{ items?: RawRecord[] } | RawRecord[]>(res.data);
  const list = Array.isArray(data) ? data : data?.items ?? [];
  return list.map(normalizeBooking);
}

// Fetch a single booking record by ID.
export async function fetchBookingDetail(
  bookingId: number | string
): Promise<BookingRecord> {
  const res = await httpClient.get(`/bookings/${bookingId}`);
  const data = unwrapEnvelope<RawRecord>(res.data);
  return normalizeBooking(data);
}

// Confirm a pending booking as the equipment owner.
export async function confirmBooking(
  bookingId: number,
  reason?: string
): Promise<BookingRecord> {
  const res = await httpClient.post(`/bookings/${bookingId}/confirm`, {
    reason,
  });
  return normalizeBooking(unwrapEnvelope<RawRecord>(res.data));
}

// Mark a confirmed booking as in-progress/started.
export async function startBooking(
  bookingId: number,
  reason?: string
): Promise<BookingRecord> {
  const res = await httpClient.post(`/bookings/${bookingId}/start`, {
    reason,
  });
  return normalizeBooking(unwrapEnvelope<RawRecord>(res.data));
}

// Mark an active booking as completed.
export async function completeBooking(
  bookingId: number,
  reason?: string
): Promise<BookingRecord> {
  const res = await httpClient.post(`/bookings/${bookingId}/complete`, {
    reason,
  });
  return normalizeBooking(unwrapEnvelope<RawRecord>(res.data));
}

// Cancel a pending or confirmed booking with an optional reason.
export async function cancelBooking(
  bookingId: number,
  reason?: string
): Promise<BookingRecord> {
  const res = await httpClient.post(`/bookings/${bookingId}/cancel`, {
    reason,
  });
  return normalizeBooking(unwrapEnvelope<RawRecord>(res.data));
}

// Fetch owner earnings and booking analytics from /api/v1/bookings/analytics/owner.
export async function fetchOwnerAnalytics(): Promise<OwnerAnalyticsData> {
  const res = await httpClient.get("/bookings/analytics/owner");
  const raw = unwrapEnvelope<RawRecord>(res.data);
  const rawMonthly = (raw.monthlySeries ??
    raw.monthlyMetrics ??
    raw.monthly ??
    []) as RawRecord[];
  const rawTop = (raw.topEquipment ??
    raw.topMachines ??
    []) as RawRecord[];

  return {
    totalEarnings: Number(raw.totalEarnings ?? 0),
    totalBookings: Number(raw.totalBookings ?? 0),
    completedBookings: Number(raw.completedBookings ?? 0),
    activeBookings: Number(raw.activeBookings ?? 0),
    pendingBookings: Number(raw.pendingBookings ?? 0),
    monthlyMetrics: Array.isArray(rawMonthly)
      ? rawMonthly.map((m) => ({
          month: String(m.label ?? m.month ?? ""),
          count: Number(m.bookingsCount ?? m.count ?? 0),
          amount: Number(m.amount ?? m.totalAmount ?? m.earnings ?? 0),
        }))
      : [],
    topMachines: Array.isArray(rawTop)
      ? rawTop.map((t) => ({
          equipmentId: Number(t.equipmentId ?? 0),
          equipmentName: String(t.equipmentName ?? "Equipment"),
          bookingsCount: Number(t.bookingsCount ?? 0),
          totalEarnings: Number(t.earnings ?? t.totalEarnings ?? 0),
        }))
      : [],
  };
}

// Fetch farmer spending and rental analytics from /api/v1/bookings/analytics/farmer.
export async function fetchFarmerAnalytics(): Promise<FarmerAnalyticsData> {
  const res = await httpClient.get("/bookings/analytics/farmer");
  const raw = unwrapEnvelope<RawRecord>(res.data);
  const rawMonthly = (raw.monthlySeries ??
    raw.monthlyMetrics ??
    raw.monthly ??
    []) as RawRecord[];
  const rawCategories = (raw.topCategories ??
    raw.categoryBreakdown ??
    raw.mostRentedCategories ??
    []) as RawRecord[];

  return {
    totalSpent: Number(raw.totalSpend ?? raw.totalSpent ?? 0),
    totalBookings: Number(raw.totalBookings ?? 0),
    completedBookings: Number(raw.completedBookings ?? 0),
    activeBookings: Number(raw.activeBookings ?? 0),
    monthlyMetrics: Array.isArray(rawMonthly)
      ? rawMonthly.map((m) => ({
          month: String(m.label ?? m.month ?? ""),
          count: Number(m.bookingsCount ?? m.count ?? 0),
          amount: Number(m.amount ?? m.totalAmount ?? m.spent ?? 0),
        }))
      : [],
    categoryBreakdown: Array.isArray(rawCategories)
      ? rawCategories.map((c) => ({
          categoryName: String(c.categoryName ?? "Equipment"),
          count: Number(c.bookingsCount ?? c.count ?? 0),
          totalSpent: Number(c.spend ?? c.totalSpent ?? 0),
        }))
      : [],
  };
}

// Submit a verified booking review via POST /api/v1/reviews.
export async function submitReview(payload: {
  bookingId: number;
  equipmentId: number;
  rating: number;
  reviewTitle?: string;
  reviewComment?: string;
}): Promise<void> {
  await httpClient.post("/reviews", payload);
}
