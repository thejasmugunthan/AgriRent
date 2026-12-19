import { useEffect, useMemo, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import Calendar from "react-calendar";
import "react-calendar/dist/Calendar.css";
import {
  AlertTriangle,
  ArrowLeft,
  Calendar as CalendarIcon,
  CheckCircle2,
  MapPin,
  Receipt,
} from "lucide-react";
import { Navbar } from "@/components/landing/Navbar";
import { Footer } from "@/components/landing/Footer";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { useAuth } from "@/hooks/useAuth";
import { fetchMyAddresses } from "@/services/authApi";
import { createBooking } from "@/services/bookingsApi";
import { extractApiError } from "@/services/httpClient";
import {
  estimatePricing,
  fetchEquipmentAvailability,
  fetchEquipmentDetail,
} from "@/services/marketplaceApi";
import { formatCurrencyINR } from "@/lib/utils";
import type {
  AvailabilityBlock,
  EquipmentDetail,
  PricingBreakdown,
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

// Render the equipment booking page with calendar availability and deterministic cost breakdown.
export default function Booking() {
  const { machineId } = useParams<{ machineId: string }>();
  const navigate = useNavigate();
  const { isAuthenticated } = useAuth();

  const [equipment, setEquipment] = useState<EquipmentDetail | null>(null);
  const [blocks, setBlocks] = useState<AvailabilityBlock[]>([]);
  const [addresses, setAddresses] = useState<UserAddress[]>([]);
  const [deliveryAddressId, setDeliveryAddressId] = useState<string>("");
  const [renterNotes, setRenterNotes] = useState("");

  const todayStr = useMemo(() => toDateInputValue(new Date()), []);
  const [startDate, setStartDate] = useState(todayStr);
  const [endDate, setEndDate] = useState(() => {
    const d = new Date();
    d.setDate(d.getDate() + 1);
    return toDateInputValue(d);
  });

  const [pricing, setPricing] = useState<PricingBreakdown | null>(null);
  const [pricingLoading, setPricingLoading] = useState(false);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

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

  const startAtIso = useMemo(
    () => (startDate ? `${startDate}T00:00:00Z` : ""),
    [startDate]
  );
  const endAtIso = useMemo(
    () => (endDate ? `${endDate}T23:59:59Z` : ""),
    [endDate]
  );

  const rentalDays = useMemo(() => {
    if (!startDate || !endDate) return 0;
    const s = new Date(`${startDate}T00:00:00`);
    const e = new Date(`${endDate}T00:00:00`);
    const diff = Math.round((e.getTime() - s.getTime()) / 86400000) + 1;
    return diff > 0 ? diff : 0;
  }, [startDate, endDate]);

  const hasOverlap = useMemo(() => {
    if (!startDate || !endDate || rentalDays <= 0) return false;
    const s = new Date(`${startDate}T00:00:00`);
    const e = new Date(`${endDate}T23:59:59`);
    return blocks.some((b) =>
      intervalsOverlap(s, e, new Date(b.startAt), new Date(b.endAt))
    );
  }, [startDate, endDate, rentalDays, blocks]);

  const durationViolation = useMemo(() => {
    if (!equipment || rentalDays <= 0) return null;
    const min = equipment.minimumRentalDays ?? 1;
    const max = equipment.maximumRentalDays;
    if (rentalDays < min) {
      return `Minimum rental period is ${min} day(s).`;
    }
    if (max && rentalDays > max) {
      return `Maximum rental period is ${max} day(s).`;
    }
    return null;
  }, [equipment, rentalDays]);

  useEffect(() => {
    if (!equipment || rentalDays <= 0 || durationViolation) {
      setPricing(null);
      return;
    }

    let active = true;
    setPricingLoading(true);
    estimatePricing({
      equipmentId: Number(equipment.id),
      rentalDays,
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
  }, [equipment, rentalDays, durationViolation]);

  // Determine whether a calendar day falls inside any availability block.
  const isDateBlocked = (date: Date): boolean => {
    const dayStart = new Date(date);
    dayStart.setHours(0, 0, 0, 0);
    const dayEnd = new Date(date);
    dayEnd.setHours(23, 59, 59, 999);
    return blocks.some((b) =>
      intervalsOverlap(dayStart, dayEnd, new Date(b.startAt), new Date(b.endAt))
    );
  };

  // Submit a new booking request to FastAPI /api/v1/bookings.
  const handleConfirmBooking = async () => {
    if (!equipment) return;
    if (!isAuthenticated) {
      navigate(`/login?redirect=/rent-machine/${equipment.id}`);
      return;
    }
    if (hasOverlap || durationViolation || rentalDays <= 0) {
      setError("Please select a valid available date range.");
      return;
    }

    setSubmitting(true);
    setError(null);
    try {
      await createBooking({
        equipmentId: Number(equipment.id),
        startAt: startAtIso,
        endAt: endAtIso,
        deliveryAddressId: deliveryAddressId
          ? Number(deliveryAddressId)
          : undefined,
        renterNotes: renterNotes.trim() || undefined,
      });
      navigate("/my-rentals");
    } catch (err) {
      setError(
        extractApiError(
          err,
          "Booking could not be completed. The dates may already be reserved."
        )
      );
    } finally {
      setSubmitting(false);
    }
  };

  const fallbackTotal = equipment
    ? equipment.rentalPrice * Math.max(1, rentalDays) +
      (equipment.securityDeposit ?? 0)
    : 0;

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
            {/* Left: Calendar & Availability */}
            <div className="space-y-6 lg:col-span-7">
              <div className="rounded-xl border border-agri-border-strong bg-white p-6 shadow-card">
                <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <Badge variant="lime">Availability Calendar</Badge>
                    <h1 className="mt-2 font-display text-2xl font-extrabold text-agri-ink">
                      Book {equipment.name}
                    </h1>
                    <p className="mt-1 inline-flex items-center gap-1.5 text-sm text-agri-muted">
                      <MapPin className="h-4 w-4 text-agri-olive" />
                      {equipment.locationLabel}
                    </p>
                  </div>
                </div>

                <div className="mt-4 overflow-x-auto rounded-lg border border-agri-border bg-agri-ivory p-4">
                  <Calendar
                    minDate={new Date()}
                    value={startDate ? new Date(`${startDate}T00:00:00`) : new Date()}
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

                <div className="mt-4 flex flex-wrap items-center gap-4 text-xs text-agri-muted">
                  <span className="inline-flex items-center gap-1.5">
                    <span className="h-2.5 w-2.5 rounded-full bg-agri-forest" />
                    Selected Start
                  </span>
                  <span className="inline-flex items-center gap-1.5">
                    <span className="h-2.5 w-2.5 rounded-full bg-gray-300" />
                    Unavailable / Booked
                  </span>
                </div>
              </div>

              {blocks.length > 0 ? (
                <div className="rounded-xl border border-agri-border bg-white p-5 shadow-subtle">
                  <h2 className="flex items-center gap-2 font-display text-base font-bold text-agri-ink">
                    <CalendarIcon className="h-4 w-4 text-agri-secondary" />
                    Existing Booked & Blocked Ranges
                  </h2>
                  <ul className="mt-3 space-y-2">
                    {blocks.map((b) => (
                      <li
                        key={b.availabilityBlockId}
                        className="flex items-center justify-between rounded-md bg-agri-ivory px-3 py-2 text-xs"
                      >
                        <span>
                          {new Date(b.startAt).toLocaleDateString()} &rarr;{" "}
                          {new Date(b.endAt).toLocaleDateString()}
                        </span>
                        <Badge variant="unavailable">{b.blockType}</Badge>
                      </li>
                    ))}
                  </ul>
                </div>
              ) : null}
            </div>

            {/* Right: Booking Form & Cost Breakdown */}
            <div className="lg:col-span-5">
              <div className="sticky top-24 rounded-xl border border-agri-border-strong bg-white p-6 shadow-card">
                <h2 className="flex items-center gap-2 font-display text-lg font-bold text-agri-ink">
                  <Receipt className="h-5 w-5 text-agri-forest" />
                  Booking Summary
                </h2>

                <div className="mt-5 grid gap-4 sm:grid-cols-2">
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

                {(hasOverlap || durationViolation) ? (
                  <div
                    role="alert"
                    className="mt-4 flex items-start gap-2 rounded-md border border-[#a8322d]/30 bg-red-50 p-3 text-xs font-medium text-[#a8322d]"
                  >
                    <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
                    <span>
                      {hasOverlap
                        ? "Selected dates overlap with an existing reservation or block."
                        : durationViolation}
                    </span>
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

                {/* Deterministic Pricing Breakdown */}
                <div className="mt-5 space-y-2.5 border-t border-agri-border pt-4 text-sm">
                  <div className="flex justify-between text-agri-muted">
                    <span>
                      Base rental ({Math.max(0, rentalDays)} day(s) &times;{" "}
                      {formatCurrencyINR(equipment.rentalPrice)})
                    </span>
                    <span className="font-medium text-agri-ink">
                      {pricingLoading
                        ? "..."
                        : formatCurrencyINR(
                            pricing?.baseRentalAmount ??
                              equipment.rentalPrice * Math.max(0, rentalDays)
                          )}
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
                </div>

                <Button
                  size="lg"
                  className="mt-6 w-full"
                  disabled={
                    submitting ||
                    hasOverlap ||
                    Boolean(durationViolation) ||
                    rentalDays <= 0
                  }
                  onClick={handleConfirmBooking}
                >
                  <CheckCircle2 className="h-4 w-4" />
                  {submitting
                    ? "Submitting Booking..."
                    : isAuthenticated
                      ? "Confirm Booking Request"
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
