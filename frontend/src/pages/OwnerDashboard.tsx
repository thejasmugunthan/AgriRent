import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Check,
  CheckCircle2,
  MessageSquare,
  Play,
  PlusCircle,
  Tractor,
  X,
} from "lucide-react";
import { PortalShell } from "@/components/PortalNavbar";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import {
  cancelBooking,
  completeBooking,
  confirmBooking,
  fetchBookings,
  fetchOwnerAnalytics,
  startBooking,
} from "@/services/bookingsApi";
import { extractApiError } from "@/services/httpClient";
import { fetchOwnerEquipment } from "@/services/ownerApi";
import { formatCurrencyINR } from "@/lib/utils";
import type {
  BookingRecord,
  EquipmentListing,
  OwnerAnalyticsData,
} from "@/types/marketplace";

// Render the equipment owner dashboard with pending approvals, active rentals, and KPIs.
export default function OwnerDashboard() {
  const navigate = useNavigate();

  const [bookings, setBookings] = useState<BookingRecord[]>([]);
  const [equipment, setEquipment] = useState<EquipmentListing[]>([]);
  const [analytics, setAnalytics] = useState<OwnerAnalyticsData | null>(null);
  const [loading, setLoading] = useState(true);
  const [actionLoadingId, setActionLoadingId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);

  // Load owner bookings, fleet count, and analytics summary from FastAPI.
  const loadDashboard = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [bRes, eRes, aRes] = await Promise.allSettled([
        fetchBookings("owner"),
        fetchOwnerEquipment(),
        fetchOwnerAnalytics(),
      ]);
      if (bRes.status === "fulfilled") setBookings(bRes.value);
      if (eRes.status === "fulfilled") setEquipment(eRes.value);
      if (aRes.status === "fulfilled") setAnalytics(aRes.value);
    } catch (err) {
      setError(extractApiError(err, "Unable to load owner dashboard."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadDashboard();
  }, [loadDashboard]);

  const pendingBookings = bookings.filter((b) => b.status === "PENDING");
  const activeBookings = bookings.filter((b) =>
    ["CONFIRMED", "IN_PROGRESS", "ACTIVE"].includes(b.status)
  );

  // Execute a booking state transition action and refresh dashboard data.
  const handleBookingAction = async (
    bookingId: number,
    action: "confirm" | "cancel" | "start" | "complete"
  ) => {
    setActionLoadingId(bookingId);
    setError(null);
    try {
      if (action === "confirm") await confirmBooking(bookingId);
      else if (action === "cancel")
        await cancelBooking(bookingId, "Declined by owner");
      else if (action === "start") await startBooking(bookingId);
      else await completeBooking(bookingId);
      await loadDashboard();
    } catch (err) {
      setError(extractApiError(err, `Failed to ${action} booking.`));
    } finally {
      setActionLoadingId(null);
    }
  };

  return (
    <PortalShell role="owner">
      <div className="space-y-8">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <Badge variant="lime">Owner Portal</Badge>
            <h1 className="mt-2 font-display text-2xl font-extrabold text-agri-ink sm:text-3xl">
              Fleet & Booking Operations
            </h1>
            <p className="mt-1 text-sm text-agri-muted">
              Review booking requests, hand off machinery, and track revenue
            </p>
          </div>
          <Button size="sm" onClick={() => navigate("/add-machine")}>
            <PlusCircle className="h-4 w-4" />
            Add Equipment
          </Button>
        </div>

        {error ? (
          <div
            role="alert"
            className="rounded-md border border-[#a8322d]/30 bg-red-50 px-4 py-3 text-sm text-[#a8322d]"
          >
            {error}
          </div>
        ) : null}

        {/* KPI Grid */}
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div className="rounded-lg border border-agri-border bg-white p-5 shadow-subtle">
            <p className="text-xs font-semibold uppercase tracking-wider text-agri-muted">
              Pending Requests
            </p>
            <p className="mt-2 font-display text-3xl font-extrabold text-amber-700">
              {loading ? "—" : pendingBookings.length}
            </p>
          </div>
          <div className="rounded-lg border border-agri-border bg-white p-5 shadow-subtle">
            <p className="text-xs font-semibold uppercase tracking-wider text-agri-muted">
              Confirmed / Active
            </p>
            <p className="mt-2 font-display text-3xl font-extrabold text-agri-forest">
              {loading ? "—" : activeBookings.length}
            </p>
          </div>
          <div className="rounded-lg border border-agri-border bg-white p-5 shadow-subtle">
            <p className="text-xs font-semibold uppercase tracking-wider text-agri-muted">
              Listed Machinery
            </p>
            <p className="mt-2 font-display text-3xl font-extrabold text-agri-ink">
              {loading ? "—" : equipment.length}
            </p>
          </div>
          <div className="rounded-lg border border-agri-border bg-white p-5 shadow-subtle">
            <p className="text-xs font-semibold uppercase tracking-wider text-agri-muted">
              Total Earnings
            </p>
            <p className="mt-2 font-display text-3xl font-extrabold text-agri-forest">
              {loading
                ? "—"
                : formatCurrencyINR(analytics?.totalEarnings ?? 0)}
            </p>
          </div>
        </div>

        {/* Pending & Active Columns */}
        <div className="grid gap-6 lg:grid-cols-2">
          {/* Pending Requests */}
          <section className="rounded-xl border border-agri-border bg-white p-6 shadow-subtle">
            <h2 className="font-display text-lg font-bold text-agri-ink">
              Pending Requests ({pendingBookings.length})
            </h2>
            {pendingBookings.length === 0 ? (
              <div className="flex flex-col items-center py-10 text-center">
                <CheckCircle2 className="h-10 w-10 text-agri-secondary" />
                <p className="mt-2 text-sm font-medium text-agri-muted">
                  All booking requests have been processed.
                </p>
              </div>
            ) : (
              <div className="mt-4 space-y-3">
                {pendingBookings.map((req) => (
                  <div
                    key={req.bookingId}
                    className="rounded-lg border border-agri-border bg-agri-ivory p-4"
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <p className="font-semibold text-agri-ink">
                          {req.equipmentName}
                        </p>
                        <p className="text-xs text-agri-muted">
                          Requested by{" "}
                          <span className="font-semibold text-agri-ink">
                            {req.renterName || "Farmer"}
                          </span>{" "}
                          &bull; {new Date(req.startAt).toLocaleDateString()}{" "}
                          &ndash; {new Date(req.endAt).toLocaleDateString()}
                        </p>
                      </div>
                      <span className="font-display font-bold text-agri-forest">
                        {formatCurrencyINR(req.totalAmount)}
                      </span>
                    </div>

                    <div className="mt-3 flex gap-2.5">
                      <Button
                        size="sm"
                        className="flex-1"
                        disabled={actionLoadingId === req.bookingId}
                        onClick={() =>
                          handleBookingAction(req.bookingId, "confirm")
                        }
                      >
                        <Check className="h-3.5 w-3.5" />
                        Confirm
                      </Button>
                      <Button
                        size="sm"
                        variant="secondary"
                        className="flex-1 text-[#a8322d]"
                        disabled={actionLoadingId === req.bookingId}
                        onClick={() =>
                          handleBookingAction(req.bookingId, "cancel")
                        }
                      >
                        <X className="h-3.5 w-3.5" />
                        Decline
                      </Button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>

          {/* Active Rentals */}
          <section className="rounded-xl border border-agri-border bg-white p-6 shadow-subtle">
            <h2 className="font-display text-lg font-bold text-agri-ink">
              Confirmed & Active Rentals ({activeBookings.length})
            </h2>
            {activeBookings.length === 0 ? (
              <div className="flex flex-col items-center py-10 text-center">
                <Tractor className="h-10 w-10 text-agri-muted/40" />
                <p className="mt-2 text-sm font-medium text-agri-muted">
                  No active rentals right now.
                </p>
              </div>
            ) : (
              <div className="mt-4 space-y-3">
                {activeBookings.map((r) => (
                  <div
                    key={r.bookingId}
                    className="rounded-lg border border-agri-border bg-agri-ivory p-4"
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <div className="flex items-center gap-2">
                          <p className="font-semibold text-agri-ink">
                            {r.equipmentName}
                          </p>
                          <Badge variant="available">{r.status}</Badge>
                        </div>
                        <p className="mt-0.5 text-xs text-agri-muted">
                          Farmer: {r.renterName || "Renter"} &bull; Return by{" "}
                          {new Date(r.endAt).toLocaleDateString()}
                        </p>
                      </div>
                      <span className="font-display font-bold text-agri-forest">
                        {formatCurrencyINR(r.totalAmount)}
                      </span>
                    </div>

                    <div className="mt-3 flex flex-wrap gap-2">
                      <Button
                        size="sm"
                        variant="secondary"
                        onClick={() =>
                          navigate(
                            `/chat?bookingId=${r.bookingId}&otherName=${encodeURIComponent(
                              r.renterName || "Farmer"
                            )}`
                          )
                        }
                      >
                        <MessageSquare className="h-3.5 w-3.5" />
                        Chat
                      </Button>

                      {r.status === "CONFIRMED" ? (
                        <Button
                          size="sm"
                          variant="secondary"
                          disabled={actionLoadingId === r.bookingId}
                          onClick={() =>
                            handleBookingAction(r.bookingId, "start")
                          }
                        >
                          <Play className="h-3.5 w-3.5" />
                          Start Rental
                        </Button>
                      ) : null}

                      <Button
                        size="sm"
                        disabled={actionLoadingId === r.bookingId}
                        onClick={() =>
                          handleBookingAction(r.bookingId, "complete")
                        }
                      >
                        <CheckCircle2 className="h-3.5 w-3.5" />
                        Complete
                      </Button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>
        </div>
      </div>
    </PortalShell>
  );
}
