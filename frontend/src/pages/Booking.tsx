import { useCallback, useEffect, useMemo, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import Calendar from "react-calendar";
import "react-calendar/dist/Calendar.css";
import {
  AlertTriangle,
  ArrowLeft,
  Calendar as CalendarIcon,
  CheckCircle2,
  Clock,
  Info,
  MapPin,
  Receipt,
  UserCheck,
} from "lucide-react";
import { Navbar } from "@/components/landing/Navbar";
import { Footer } from "@/components/landing/Footer";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { useAuth } from "@/hooks/useAuth";
import { fetchMyAddresses } from "@/services/authApi";
import { BookingConflictError, createBooking } from "@/services/bookingsApi";
import { extractApiError } from "@/services/httpClient";
import {
  estimatePricing,
  fetchEquipmentAvailability,
  fetchEquipmentDetail,
} from "@/services/marketplaceApi";
import { formatCurrencyINR } from "@/lib/utils";
import type {
  AvailabilityBlock,
  AvailabilitySlotsResponse,
  EquipmentDetail,
  PricingBreakdown,
  RentalType,
  TimeSlot,
  UserAddress,
} from "@/types/marketplace";

// Format a Date into YYYY-MM-DD in local time.
function toDateInputValue(d: Date): string {
  const year = d.getFullYear();
  const month = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

// Check if two date intervals overlap.
function intervalsOverlap(
  aStart: Date,
  aEnd: Date,
  bStart: Date,
  bEnd: Date
): boolean {
  return aStart < bEnd && aEnd > bStart;
}

// Render the 5-step equipment booking page supporting hourly slots and daily rentals.
export default function Booking() {
  const { machineId } = useParams<{ machineId: string }>();
  const navigate = useNavigate();
  const { isAuthenticated } = useAuth();

  const [equipment, setEquipment] = useState<EquipmentDetail | null>(null);
  const [blocks, setBlocks] = useState<AvailabilityBlock[]>([]);
  const [addresses, setAddresses] = useState<UserAddress[]>([]);
  const [deliveryAddressId, setDeliveryAddressId] = useState<string>("");
  const [renterNotes, setRenterNotes] = useState("");

  // Step 1: Rental Model
  const [rentalType, setRentalType] = useState<RentalType>("daily");

  // Step 2: Date & Duration
  const todayStr = useMemo(() => toDateInputValue(new Date()), []);
  const [startDate, setStartDate] = useState(todayStr);
  const [endDate, setEndDate] = useState(() => {
    const d = new Date();
    d.setDate(d.getDate() + 1);
    return toDateInputValue(d);
  });
  const [durationHours, setDurationHours] = useState<number>(2);

  // Step 3: Hourly Time Slot Selection
  const [slotsResponse, setSlotsResponse] =
    useState<AvailabilitySlotsResponse | null>(null);
  const [slotsLoading, setSlotsLoading] = useState(false);
  const [slotsError, setSlotsError] = useState<string | null>(null);
  const [selectedSlot, setSelectedSlot] = useState<TimeSlot | null>(null);
  const [slotRefreshTick, setSlotRefreshTick] = useState(0);

  // Step 4 & 5: Pricing & Submission
  const [pricing, setPricing] = useState<PricingBreakdown | null>(null);
  const [pricingLoading, setPricingLoading] = useState(false);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [conflictError, setConflictError] = useState<string | null>(null);

  useEffect(() => {
    if (!machineId) {
      setError("Equipment ID is missing.");
      setLoading(false);
      return;
    }
    let active = true;
    setLoading(true);
    setError(null);

    Promise.all([
      fetchEquipmentDetail(machineId),
      fetchEquipmentAvailability(machineId).catch(() => [] as AvailabilityBlock[]),
      isAuthenticated
        ? fetchMyAddresses().catch(() => [] as UserAddress[])
        : Promise.resolve([] as UserAddress[]),
    ])
      .then(([detail, availability, userAddresses]) => {
        if (!active) return;
        setEquipment(detail);
        setBlocks(availability);
        setAddresses(userAddresses);
        const def = userAddresses.find((a) => a.isDefault) || userAddresses[0];
        if (def) setDeliveryAddressId(String(def.addressId));

        // Default rentalType based on equipment rentalModel
        const model = detail.rentalModel ?? "DAILY";
        if (model === "HOURLY") {
          setRentalType("hourly");
        } else {
          setRentalType("daily");
        }
        const minHours = detail.minimumRentalHours ?? 1;
        setDurationHours((prev) => Math.max(minHours, prev));
      })
      .catch((err) => {
        if (active) {
          setError(extractApiError(err, "Failed to load equipment details."));
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [machineId, isAuthenticated]);

  const supportsHourly =
    equipment?.rentalModel === "HOURLY" || equipment?.rentalModel === "BOTH";
  const supportsDaily =
    !equipment?.rentalModel ||
    equipment?.rentalModel === "DAILY" ||
    equipment?.rentalModel === "BOTH";

  // Fetch live hourly slots when rentalType is hourly
  useEffect(() => {
    if (!machineId || !equipment || rentalType !== "hourly" || !startDate) {
      setSlotsResponse(null);
      setSelectedSlot(null);
      return;
    }

    const controller = new AbortController();
    setSlotsLoading(true);
    setSlotsError(null);
    setSelectedSlot(null);

    fetchEquipmentAvailability(
      machineId,
      {
        date: startDate,
        rentalType: "hourly",
        durationHours,
      },
      controller.signal
    )
      .then((res) => {
        if (!controller.signal.aborted) {
          setSlotsResponse(res);
        }
      })
      .catch((err) => {
        if (
          !controller.signal.aborted &&
          (err as { name?: string })?.name !== "CanceledError" &&
          (err as { name?: string })?.name !== "AbortError"
        ) {
          setSlotsError(
            extractApiError(err, "Unable to load hourly time slots for this date.")
          );
          setSlotsResponse(null);
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setSlotsLoading(false);
        }
      });

    return () => {
      controller.abort();
    };
  }, [machineId, equipment, rentalType, startDate, durationHours, slotRefreshTick]);

  const rentalDays = useMemo(() => {
    if (rentalType === "hourly") return 1;
    if (!startDate || !endDate) return 0;
    const s = new Date(`${startDate}T00:00:00`);
    const e = new Date(`${endDate}T00:00:00`);
    const diff = Math.round((e.getTime() - s.getTime()) / 86400000) + 1;
    return diff > 0 ? diff : 0;
  }, [rentalType, startDate, endDate]);

  const startAtIso = useMemo(() => {
    if (rentalType === "hourly") {
      return selectedSlot?.startAt ?? "";
    }
    return startDate ? `${startDate}T00:00:00Z` : "";
  }, [rentalType, selectedSlot, startDate]);

  const endAtIso = useMemo(() => {
    if (rentalType === "hourly") {
      return selectedSlot?.endAt ?? "";
    }
    return endDate ? `${endDate}T23:59:59Z` : "";
  }, [rentalType, selectedSlot, endDate]);

  const hasDailyOverlap = useMemo(() => {
    if (rentalType !== "daily" || !startDate || !endDate || rentalDays <= 0) {
      return false;
    }
    const s = new Date(`${startDate}T00:00:00`);
    const e = new Date(`${endDate}T23:59:59`);
    return blocks.some((b) =>
      intervalsOverlap(s, e, new Date(b.startAt), new Date(b.endAt))
    );
  }, [rentalType, startDate, endDate, rentalDays, blocks]);

  const durationViolation = useMemo(() => {
    if (!equipment) return null;
    if (rentalType === "hourly") {
      const minH = equipment.minimumRentalHours ?? 1;
      const maxH = equipment.maximumRentalHours;
      if (durationHours < minH) {
        return `Minimum hourly rental is ${minH} hour(s).`;
      }
      if (maxH && durationHours > maxH) {
        return `Maximum hourly rental is ${maxH} hour(s).`;
      }
      return null;
    }
    if (rentalDays <= 0) return "End date must be on or after start date.";
    const min = equipment.minimumRentalDays ?? 1;
    const max = equipment.maximumRentalDays;
    if (rentalDays < min) {
      return `Minimum rental period is ${min} day(s).`;
    }
    if (max && rentalDays > max) {
      return `Maximum rental period is ${max} day(s).`;
    }
    return null;
  }, [equipment, rentalType, rentalDays, durationHours]);

  // Step 4: Real-time deterministic pricing estimate
  useEffect(() => {
    if (!equipment || durationViolation) {
      setPricing(null);
      return;
    }
    if (rentalType === "daily" && rentalDays <= 0) {
      setPricing(null);
      return;
    }

    let active = true;
    setPricingLoading(true);
    estimatePricing({
      equipmentId: Number(equipment.id),
      rentalType,
      rentalDays: rentalType === "daily" ? rentalDays : 1,
      rentalHours: rentalType === "hourly" ? durationHours : undefined,
      startAt: startAtIso || undefined,
      endAt: endAtIso || undefined,
      includeTax: true,
    })
      .then((res) => {
        if (active) setPricing(res);
      })
      .catch(() => {
        if (active) setPricing(null);
      })
      .finally(() => {
        if (active) setPricingLoading(false);
      });

    return () => {
      active = false;
    };
  }, [
    equipment,
    rentalType,
    rentalDays,
    durationHours,
    startAtIso,
    endAtIso,
    durationViolation,
  ]);

  // Determine whether a calendar day falls inside any availability block (for daily mode).
  const isDateBlocked = useCallback(
    (date: Date): boolean => {
      if (rentalType === "hourly") return false;
      const dayStart = new Date(date);
      dayStart.setHours(0, 0, 0, 0);
      const dayEnd = new Date(date);
      dayEnd.setHours(23, 59, 59, 999);
      return blocks.some((b) =>
        intervalsOverlap(dayStart, dayEnd, new Date(b.startAt), new Date(b.endAt))
      );
    },
    [blocks, rentalType]
  );

  // Merge available and unavailable slots sorted chronologically
  const allSlots = useMemo(() => {
    if (!slotsResponse) return [];
    const combined = [
      ...slotsResponse.availableSlots.map((s) => ({ ...s, available: true })),
      ...slotsResponse.unavailableSlots.map((s) => ({ ...s, available: false })),
    ];
    return combined.sort((a, b) => a.startTime.localeCompare(b.startTime));
  }, [slotsResponse]);

  const hourlyRate =
    equipment?.rentalPricePerHour && equipment.rentalPricePerHour > 0
      ? equipment.rentalPricePerHour
      : equipment?.rentalPrice ?? 0;
  const dailyRate =
    equipment?.rentalPricePerDay && equipment.rentalPricePerDay > 0
      ? equipment.rentalPricePerDay
      : equipment?.rentalPrice ?? 0;

  const fallbackBase =
    rentalType === "hourly"
      ? hourlyRate * durationHours
      : dailyRate * Math.max(1, rentalDays);
  const fallbackTransport = equipment?.transportationIncluded
    ? 0
    : equipment?.transportationCharge ?? 0;
  const fallbackFuel = equipment?.fuelIncluded
    ? 0
    : equipment?.fuelCharge ?? 0;
  const fallbackTotal =
    fallbackBase +
    fallbackTransport +
    fallbackFuel +
    (equipment?.securityDeposit ?? 0);

  const canConfirm =
    !submitting &&
    !durationViolation &&
    (rentalType === "hourly"
      ? Boolean(selectedSlot && selectedSlot.available)
      : !hasDailyOverlap && rentalDays > 0);

  // Step 5: Submit a new booking request to FastAPI /api/v1/bookings.
  const handleConfirmBooking = async () => {
    if (!equipment) return;
    if (!isAuthenticated) {
      navigate(`/login?redirect=/rent-machine/${equipment.id}`);
      return;
    }
    if (rentalType === "hourly" && !selectedSlot) {
      setError("Please select an available time slot.");
      return;
    }
    if (rentalType === "daily" && (hasDailyOverlap || rentalDays <= 0)) {
      setError("Please select a valid available date range.");
      return;
    }
    if (durationViolation) {
      setError(durationViolation);
      return;
    }

    setSubmitting(true);
    setError(null);
    setConflictError(null);
    try {
      await createBooking({
        equipmentId: Number(equipment.id),
        rentalType,
        rentalHours: rentalType === "hourly" ? durationHours : undefined,
        startAt: startAtIso,
        endAt: endAtIso,
        deliveryAddressId: deliveryAddressId
          ? Number(deliveryAddressId)
          : undefined,
        renterNotes: renterNotes.trim() || undefined,
        includeTax: true,
      });
      navigate("/my-rentals");
    } catch (err) {
      if (err instanceof BookingConflictError) {
        setConflictError(err.message);
        setSelectedSlot(null);
        setSlotRefreshTick((t) => t + 1);
      } else {
        setError(
          extractApiError(
            err,
            "Booking could not be completed. Please check your selection and try again."
          )
        );
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-agri-ivory text-agri-ink">
      <Navbar />
      <main className="agri-container py-8 lg:py-12">
        <button
          type="button"
          onClick={() => navigate(-1)}
          className="mb-6 inline-flex items-center gap-2 rounded-md border border-agri-border bg-white px-3.5 py-2 text-sm font-medium text-agri-ink hover:bg-agri-ivory-muted"
        >
          <ArrowLeft className="h-4 w-4" />
          Back
        </button>

        {loading ? (
          <div className="rounded-xl border border-agri-border bg-white p-12 text-center text-sm text-agri-muted">
            Loading equipment availability...
          </div>
        ) : !equipment ? (
          <div className="rounded-xl border border-agri-border bg-white p-8 text-center">
            <p className="font-semibold text-[#a8322d]">
              {error || "Equipment not found."}
            </p>
          </div>
        ) : (
          <div className="grid gap-8 lg:grid-cols-12">
            {/* Left Column: Steps 1, 2 & 3 */}
            <div className="space-y-6 lg:col-span-7">
              {/* Equipment Header */}
              <div className="rounded-xl border border-agri-border-strong bg-white p-6 shadow-card">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge variant="lime">{equipment.categoryName}</Badge>
                  <Badge
                    variant={equipment.driverIncluded ? "available" : "neutral"}
                  >
                    <UserCheck className="h-3 w-3" />
                    {equipment.driverIncluded ? "With Driver" : "Without Driver"}
                  </Badge>
                </div>
                <h1 className="mt-2 font-display text-2xl font-extrabold text-agri-ink">
                  Book {equipment.name}
                </h1>
                <p className="mt-1 inline-flex items-center gap-1.5 text-sm text-agri-muted">
                  <MapPin className="h-4 w-4 text-agri-olive" />
                  {equipment.locationLabel}
                </p>
              </div>

              {/* Step 1: Select Rental Model */}
              <section className="rounded-xl border border-agri-border-strong bg-white p-6 shadow-subtle">
                <div className="flex items-center gap-2">
                  <span className="inline-flex h-6 w-6 items-center justify-center rounded-full bg-agri-forest text-xs font-bold text-white">
                    1
                  </span>
                  <h2 className="font-display text-base font-bold text-agri-ink">
                    Select Rental Model
                  </h2>
                </div>

                <div className="mt-4 grid gap-3 sm:grid-cols-2">
                  {supportsHourly ? (
                    <button
                      type="button"
                      onClick={() => {
                        setRentalType("hourly");
                        setConflictError(null);
                      }}
                      className={`flex flex-col items-start rounded-lg border p-4 text-left transition-all ${
                        rentalType === "hourly"
                          ? "border-agri-forest bg-agri-forest/5 ring-1 ring-agri-forest"
                          : "border-agri-border bg-agri-ivory hover:bg-white"
                      }`}
                    >
                      <div className="flex w-full items-center justify-between">
                        <span className="inline-flex items-center gap-1.5 text-sm font-bold text-agri-ink">
                          <Clock className="h-4 w-4 text-agri-forest" />
                          Hourly Rental
                        </span>
                        <span className="font-display text-base font-extrabold text-agri-forest">
                          {formatCurrencyINR(hourlyRate)}/hr
                        </span>
                      </div>
                      <p className="mt-1 text-xs text-agri-muted">
                        Book specific time slots ({equipment.operatingHoursStart || "06:00"} &ndash;{" "}
                        {equipment.operatingHoursEnd || "20:00"})
                      </p>
                    </button>
                  ) : null}

                  {supportsDaily ? (
                    <button
                      type="button"
                      onClick={() => {
                        setRentalType("daily");
                        setConflictError(null);
                      }}
                      className={`flex flex-col items-start rounded-lg border p-4 text-left transition-all ${
                        rentalType === "daily"
                          ? "border-agri-forest bg-agri-forest/5 ring-1 ring-agri-forest"
                          : "border-agri-border bg-agri-ivory hover:bg-white"
                      }`}
                    >
                      <div className="flex w-full items-center justify-between">
                        <span className="inline-flex items-center gap-1.5 text-sm font-bold text-agri-ink">
                          <CalendarIcon className="h-4 w-4 text-agri-forest" />
                          Daily Rental
                        </span>
                        <span className="font-display text-base font-extrabold text-agri-forest">
                          {formatCurrencyINR(dailyRate)}/day
                        </span>
                      </div>
                      <p className="mt-1 text-xs text-agri-muted">
                        Full-day booking (Min {equipment.minimumRentalDays ?? 1} day)
                      </p>
                    </button>
                  ) : null}
                </div>
              </section>

              {/* Step 2: Select Date & Duration */}
              <section className="rounded-xl border border-agri-border-strong bg-white p-6 shadow-subtle">
                <div className="flex items-center gap-2">
                  <span className="inline-flex h-6 w-6 items-center justify-center rounded-full bg-agri-forest text-xs font-bold text-white">
                    2
                  </span>
                  <h2 className="font-display text-base font-bold text-agri-ink">
                    {rentalType === "hourly"
                      ? "Select Date & Duration (Hours)"
                      : "Select Start & End Dates"}
                  </h2>
                </div>

                {rentalType === "hourly" ? (
                  <div className="mt-4 grid gap-4 sm:grid-cols-2">
                    <div>
                      <label
                        htmlFor="bk-hourly-date"
                        className="mb-1 block text-xs font-semibold uppercase tracking-wider text-agri-secondary"
                      >
                        Rental Date
                      </label>
                      <input
                        id="bk-hourly-date"
                        type="date"
                        min={todayStr}
                        value={startDate}
                        onChange={(e) => setStartDate(e.target.value)}
                        className="h-10 w-full rounded-md border border-agri-border bg-agri-ivory px-3 text-sm"
                      />
                    </div>
                    <div>
                      <label
                        htmlFor="bk-duration-hours"
                        className="mb-1 block text-xs font-semibold uppercase tracking-wider text-agri-secondary"
                      >
                        Duration (Hours)
                      </label>
                      <input
                        id="bk-duration-hours"
                        type="number"
                        min={equipment.minimumRentalHours ?? 1}
                        max={equipment.maximumRentalHours ?? 12}
                        value={durationHours}
                        onChange={(e) =>
                          setDurationHours(Math.max(1, Number(e.target.value) || 1))
                        }
                        className="h-10 w-full rounded-md border border-agri-border bg-agri-ivory px-3 text-sm"
                      />
                    </div>
                  </div>
                ) : (
                  <div className="mt-4 space-y-4">
                    <div className="grid gap-4 sm:grid-cols-2">
                      <div>
                        <label
                          htmlFor="bk-start"
                          className="mb-1 block text-xs font-semibold uppercase tracking-wider text-agri-secondary"
                        >
                          Start Date
                        </label>
                        <input
                          id="bk-start"
                          type="date"
                          min={todayStr}
                          value={startDate}
                          onChange={(e) => setStartDate(e.target.value)}
                          className="h-10 w-full rounded-md border border-agri-border bg-agri-ivory px-3 text-sm"
                        />
                      </div>
                      <div>
                        <label
                          htmlFor="bk-end"
                          className="mb-1 block text-xs font-semibold uppercase tracking-wider text-agri-secondary"
                        >
                          End Date
                        </label>
                        <input
                          id="bk-end"
                          type="date"
                          min={startDate || todayStr}
                          value={endDate}
                          onChange={(e) => setEndDate(e.target.value)}
                          className="h-10 w-full rounded-md border border-agri-border bg-agri-ivory px-3 text-sm"
                        />
                      </div>
                    </div>

                    <div className="overflow-x-auto rounded-lg border border-agri-border bg-agri-ivory p-4">
                      <Calendar
                        minDate={new Date()}
                        value={
                          startDate ? new Date(`${startDate}T00:00:00`) : new Date()
                        }
                        onChange={(val) => {
                          const picked = Array.isArray(val) ? val[0] : val;
                          if (picked instanceof Date) {
                            const iso = toDateInputValue(picked);
                            setStartDate(iso);
                            if (!endDate || endDate < iso) {
                              setEndDate(iso);
                            }
                          }
                        }}
                        tileDisabled={({ date, view }) =>
                          view === "month" && isDateBlocked(date)
                        }
                        className="!w-full !border-0 !bg-transparent !font-sans"
                      />
                    </div>
                  </div>
                )}
              </section>

              {/* Step 3: Select Available Time Slot (Hourly) or Availability Status (Daily) */}
              <section className="rounded-xl border border-agri-border-strong bg-white p-6 shadow-subtle">
                <div className="flex items-center gap-2">
                  <span className="inline-flex h-6 w-6 items-center justify-center rounded-full bg-agri-forest text-xs font-bold text-white">
                    3
                  </span>
                  <h2 className="font-display text-base font-bold text-agri-ink">
                    {rentalType === "hourly"
                      ? "Select Available Time Slot"
                      : "Availability Check"}
                  </h2>
                </div>

                {rentalType === "hourly" ? (
                  <div className="mt-4">
                    {slotsLoading ? (
                      <p className="text-sm text-agri-muted">
                        Checking live slot availability...
                      </p>
                    ) : slotsError ? (
                      <div className="rounded-md border border-[#a8322d]/30 bg-red-50 p-3 text-xs text-[#a8322d]">
                        {slotsError}
                      </div>
                    ) : allSlots.length === 0 ? (
                      <p className="text-sm text-agri-muted">
                        No time slots available for {startDate} with a{" "}
                        {durationHours}-hour duration. Try another date or shorter
                        duration.
                      </p>
                    ) : (
                      <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-3">
                        {allSlots.map((slot) => {
                          const isSelected =
                            selectedSlot?.startAt === slot.startAt &&
                            selectedSlot?.endAt === slot.endAt;
                          return (
                            <button
                              key={`${slot.startAt}-${slot.endAt}`}
                              type="button"
                              disabled={!slot.available}
                              onClick={() => {
                                setSelectedSlot(slot);
                                setConflictError(null);
                              }}
                              title={slot.reason || undefined}
                              className={`flex flex-col items-start rounded-lg border px-3 py-2.5 text-left text-xs transition-all ${
                                !slot.available
                                  ? "cursor-not-allowed border-stone-200 bg-stone-100 text-stone-400 line-through"
                                  : isSelected
                                    ? "border-agri-forest bg-agri-forest text-white shadow-subtle"
                                    : "border-agri-border bg-agri-ivory text-agri-ink hover:border-agri-forest hover:bg-white"
                              }`}
                            >
                              <span className="font-semibold">
                                {slot.startTime} &ndash; {slot.endTime}
                              </span>
                              {!slot.available ? (
                                <span className="mt-0.5 text-[10px] no-underline">
                                  {slot.reason || "Booked / Blocked"}
                                </span>
                              ) : null}
                            </button>
                          );
                        })}
                      </div>
                    )}
                  </div>
                ) : (
                  <div className="mt-4">
                    {hasDailyOverlap ? (
                      <div
                        role="alert"
                        className="flex items-start gap-2 rounded-md border border-[#a8322d]/30 bg-red-50 p-3 text-xs font-medium text-[#a8322d]"
                      >
                        <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
                        <span>
                          Selected dates overlap with an existing reservation or
                          maintenance block.
                        </span>
                      </div>
                    ) : (
                      <div className="flex items-center gap-2 rounded-md border border-emerald-200 bg-emerald-50 p-3 text-xs font-medium text-emerald-800">
                        <CheckCircle2 className="h-4 w-4 shrink-0" />
                        <span>
                          {rentalDays} day(s) selected ({startDate} &rarr; {endDate})
                          are available for booking.
                        </span>
                      </div>
                    )}
                  </div>
                )}
              </section>
            </div>

            {/* Right Column: Steps 4 & 5 (Price Breakdown & Confirm) */}
            <div className="lg:col-span-5">
              <div className="sticky top-24 rounded-xl border border-agri-border-strong bg-white p-6 shadow-card">
                <div className="flex items-center gap-2">
                  <span className="inline-flex h-6 w-6 items-center justify-center rounded-full bg-agri-forest text-xs font-bold text-white">
                    4
                  </span>
                  <h2 className="flex items-center gap-2 font-display text-lg font-bold text-agri-ink">
                    <Receipt className="h-5 w-5 text-agri-forest" />
                    Price Breakdown & Confirm
                  </h2>
                </div>

                {addresses.length > 0 ? (
                  <div className="mt-4">
                    <label
                      htmlFor="bk-address"
                      className="mb-1 block text-xs font-semibold uppercase tracking-wider text-agri-secondary"
                    >
                      Delivery / Farm Address
                    </label>
                    <select
                      id="bk-address"
                      value={deliveryAddressId}
                      onChange={(e) => setDeliveryAddressId(e.target.value)}
                      className="h-10 w-full rounded-md border border-agri-border bg-agri-ivory px-3 text-sm"
                    >
                      <option value="">Pickup from owner location</option>
                      {addresses.map((addr) => (
                        <option key={addr.addressId} value={addr.addressId}>
                          {addr.addressLine1} ({addr.postalCode})
                        </option>
                      ))}
                    </select>
                  </div>
                ) : null}

                <div className="mt-4">
                  <label
                    htmlFor="bk-notes"
                    className="mb-1 block text-xs font-semibold uppercase tracking-wider text-agri-secondary"
                  >
                    Notes for Owner (Optional)
                  </label>
                  <textarea
                    id="bk-notes"
                    rows={2}
                    value={renterNotes}
                    onChange={(e) => setRenterNotes(e.target.value)}
                    placeholder="Field location details, implement attachments needed..."
                    className="w-full rounded-md border border-agri-border bg-agri-ivory p-2.5 text-sm focus:border-agri-forest focus:bg-white focus:outline-none"
                  />
                </div>

                {durationViolation ? (
                  <div
                    role="alert"
                    className="mt-4 flex items-start gap-2 rounded-md border border-[#a8322d]/30 bg-red-50 p-3 text-xs font-medium text-[#a8322d]"
                  >
                    <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
                    <span>{durationViolation}</span>
                  </div>
                ) : null}

                {conflictError ? (
                  <div
                    role="alert"
                    className="mt-4 flex items-start gap-2 rounded-md border border-amber-300 bg-amber-50 p-3 text-xs font-medium text-amber-900"
                  >
                    <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
                    <div>
                      <p className="font-bold">Slot Conflict Detected (409)</p>
                      <p className="mt-0.5">{conflictError}</p>
                    </div>
                  </div>
                ) : null}

                {error ? (
                  <div
                    role="alert"
                    className="mt-4 rounded-md border border-[#a8322d]/30 bg-red-50 p-3 text-xs font-medium text-[#a8322d]"
                  >
                    {error}
                  </div>
                ) : null}

                {/* Real-time Deterministic Pricing Breakdown */}
                <div className="mt-5 space-y-2.5 border-t border-agri-border pt-4 text-sm">
                  <div className="flex justify-between text-agri-muted">
                    <span>
                      {rentalType === "hourly"
                        ? `Base rental (${durationHours} hr(s) × ${formatCurrencyINR(hourlyRate)})`
                        : `Base rental (${Math.max(0, rentalDays)} day(s) × ${formatCurrencyINR(dailyRate)})`}
                    </span>
                    <span className="font-medium text-agri-ink">
                      {pricingLoading
                        ? "..."
                        : formatCurrencyINR(
                            pricing?.baseRentalAmount ?? fallbackBase
                          )}
                    </span>
                  </div>

                  <div className="flex justify-between text-agri-muted">
                    <span>Transport</span>
                    <span className="font-medium text-agri-ink">
                      {equipment.transportationIncluded
                        ? "Included"
                        : formatCurrencyINR(
                            pricing?.transportationCharge ?? fallbackTransport
                          )}
                    </span>
                  </div>

                  <div className="flex justify-between text-agri-muted">
                    <span>Fuel</span>
                    <span className="font-medium text-agri-ink">
                      {equipment.fuelIncluded
                        ? "Included"
                        : formatCurrencyINR(pricing?.fuelCharge ?? fallbackFuel)}
                    </span>
                  </div>

                  {pricing && pricing.serviceFeeAmount > 0 ? (
                    <div className="flex justify-between text-agri-muted">
                      <span>Platform service fee</span>
                      <span className="font-medium text-agri-ink">
                        {formatCurrencyINR(pricing.serviceFeeAmount)}
                      </span>
                    </div>
                  ) : null}

                  {pricing && pricing.taxAmount > 0 ? (
                    <div className="flex justify-between text-agri-muted">
                      <span>GST ({pricing.taxRateBps / 100}%)</span>
                      <span className="font-medium text-agri-ink">
                        {formatCurrencyINR(pricing.taxAmount)}
                      </span>
                    </div>
                  ) : null}

                  <div className="flex justify-between text-agri-muted">
                    <span>Refundable security deposit</span>
                    <span className="font-medium text-agri-ink">
                      {formatCurrencyINR(
                        pricing?.securityDeposit ??
                          equipment.securityDeposit ??
                          0
                      )}
                    </span>
                  </div>

                  <div className="flex items-baseline justify-between border-t border-agri-border pt-3">
                    <span className="font-display text-base font-bold text-agri-ink">
                      Total Payable
                    </span>
                    <span className="font-display text-2xl font-extrabold text-agri-forest">
                      {formatCurrencyINR(
                        pricing?.totalPayable ?? fallbackTotal
                      )}
                    </span>
                  </div>

                  <p className="flex items-start gap-1.5 rounded-md bg-agri-ivory p-2.5 text-[11px] text-agri-muted">
                    <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-agri-olive" />
                    <span>
                      Calculated deterministically from owner-listed rates and
                      configured tax policy. Security deposit is refundable upon
                      safe equipment return.
                    </span>
                  </p>
                </div>

                {/* Step 5: Confirm Booking */}
                <Button
                  size="lg"
                  className="mt-6 w-full"
                  disabled={!canConfirm}
                  onClick={handleConfirmBooking}
                >
                  <CheckCircle2 className="h-4 w-4" />
                  {submitting
                    ? "Submitting Booking..."
                    : isAuthenticated
                      ? "5. Confirm Booking Request"
                      : "Sign In to Book"}
                </Button>
              </div>
            </div>
          </div>
        )}
      </main>
      <Footer />
    </div>
  );
}
