import { useCallback, useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  CalendarCheck,
  Eye,
  MessageSquare,
  Star,
  Tractor,
  XCircle,
} from "lucide-react";
import { PortalShell } from "@/components/PortalNavbar";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { EmptyState } from "@/components/ui/EmptyState";
import { cancelBooking, fetchBookings } from "@/services/bookingsApi";
import { extractApiError } from "@/services/httpClient";
import { formatCurrencyINR } from "@/lib/utils";
import type { BookingRecord } from "@/types/marketplace";

type TabKey = "ALL" | "PENDING" | "ACTIVE" | "COMPLETED" | "CANCELLED";

const TABS: { key: TabKey; label: string }[] = [
  { key: "ALL", label: "All" },
  { key: "PENDING", label: "Pending" },
  { key: "ACTIVE", label: "Confirmed / Active" },
  { key: "COMPLETED", label: "Completed" },
  { key: "CANCELLED", label: "Cancelled" },
];

// Render the farmer's bookings list with status tabs, chat, cancel, and review actions.
export default function MyRentals() {
  const navigate = useNavigate();
  const [bookings, setBookings] = useState<BookingRecord[]>([]);
  const [activeTab, setActiveTab] = useState<TabKey>("ALL");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [cancellingId, setCancellingId] = useState<number | null>(null);

  // Load farmer-scoped bookings from FastAPI /api/v1/bookings?scope=farmer.
  const loadRentals = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const list = await fetchBookings("farmer");
      setBookings(list);
    } catch (err) {
      setError(extractApiError(err, "Unable to load your rentals."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadRentals();
  }, [loadRentals]);

  const filteredBookings = useMemo(() => {
    if (activeTab === "ALL") return bookings;
    if (activeTab === "ACTIVE") {
      return bookings.filter((b) =>
        ["CONFIRMED", "IN_PROGRESS", "ACTIVE"].includes(b.status)
      );
    }
    return bookings.filter((b) => b.status === activeTab);
  }, [bookings, activeTab]);

  // Cancel a pending or confirmed booking and refresh the list.
  const handleCancel = async (bookingId: number) => {
    setCancellingId(bookingId);
    setError(null);
    try {
      await cancelBooking(bookingId, "Cancelled by farmer");
      await loadRentals();
    } catch (err) {
      setError(extractApiError(err, "Failed to cancel booking."));
    } finally {
      setCancellingId(null);
    }
  };

  // Open the booking conversation in /chat.
  const handleOpenChat = (booking: BookingRecord) => {
    const params = new URLSearchParams({
      bookingId: String(booking.bookingId),
      otherName: booking.ownerName || "Owner",
    });
    navigate(`/chat?${params.toString()}`);
  };

  return (
    <PortalShell role="farmer">
      <div className="space-y-6">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <h1 className="font-display text-2xl font-extrabold text-agri-ink sm:text-3xl">
              My Rentals
            </h1>
            <p className="mt-1 text-sm text-agri-muted">
              Track booking approvals, communicate with owners, and rate
              completed rentals
            </p>
          </div>
          <Button size="sm" onClick={() => navigate("/browse-machines")}>
            Browse More Equipment
          </Button>
        </div>

        {/* Status Tabs */}
        <div className="flex flex-wrap gap-2">
          {TABS.map((tab) => (
            <button
              key={tab.key}
              type="button"
              onClick={() => setActiveTab(tab.key)}
              className={`rounded-md px-4 py-2 text-xs font-semibold transition-colors ${
                activeTab === tab.key
                  ? "bg-agri-forest text-white"
                  : "border border-agri-border bg-white text-agri-ink hover:bg-agri-ivory-muted"
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>

        {error ? (
          <div
            role="alert"
            className="rounded-md border border-[#a8322d]/30 bg-red-50 px-4 py-3 text-sm text-[#a8322d]"
          >
            {error}
          </div>
        ) : null}

        {loading ? (
          <div className="rounded-xl border border-agri-border bg-white p-10 text-center text-sm text-agri-muted">
            Loading your bookings...
          </div>
        ) : filteredBookings.length === 0 ? (
          <EmptyState
            icon={<CalendarCheck className="h-6 w-6" />}
            title="No bookings in this view"
            description="When you book equipment on AgriRent, your rental requests and active bookings appear here."
            actionLabel="Explore Equipment"
            onAction={() => navigate("/browse-machines")}
          />
        ) : (
          <div className="space-y-4">
            {filteredBookings.map((booking) => {
              const canCancel = ["PENDING", "CONFIRMED"].includes(
                booking.status
              );
              const canChat = [
                "PENDING",
                "CONFIRMED",
                "IN_PROGRESS",
                "ACTIVE",
              ].includes(booking.status);
              const canRate = booking.status === "COMPLETED";

              return (
                <article
                  key={booking.bookingId}
                  className="overflow-hidden rounded-xl border border-agri-border bg-white shadow-subtle"
                >
                  <div className="grid gap-6 p-5 sm:p-6 lg:grid-cols-12">
                    <div className="flex flex-col gap-4 sm:flex-row lg:col-span-8">
                      <div className="h-24 w-full shrink-0 overflow-hidden rounded-lg bg-agri-ivory-muted sm:w-28">
                        {booking.equipmentImageUrl ? (
                          <img
                            src={booking.equipmentImageUrl}
                            alt={booking.equipmentName}
                            className="h-full w-full object-cover"
                          />
                        ) : (
                          <div className="flex h-full items-center justify-center text-agri-muted/40">
                            <Tractor className="h-8 w-8" />
                          </div>
                        )}
                      </div>

                      <div className="flex-1 space-y-2">
                        <div className="flex flex-wrap items-center gap-2">
                          <Badge
                            variant={
                              booking.status === "COMPLETED" ||
                              booking.status === "CONFIRMED" ||
                              booking.status === "IN_PROGRESS"
                                ? "available"
                                : booking.status === "CANCELLED"
                                  ? "unavailable"
                                  : "neutral"
                            }
                          >
                            {booking.status}
                          </Badge>
                          <span className="text-xs font-medium text-agri-muted">
                            {booking.bookingNumber}
                          </span>
                        </div>

                        <h2 className="font-display text-lg font-bold text-agri-ink">
                          {booking.equipmentName}
                        </h2>

                        <div className="grid gap-2 text-xs text-agri-muted sm:grid-cols-3">
                          <div>
                            <span className="block font-semibold text-agri-ink">
                              Owner
                            </span>
                            {booking.ownerName || "Assigned Owner"}
                          </div>
                          <div>
                            <span className="block font-semibold text-agri-ink">
                              Schedule
                            </span>
                            {new Date(booking.startAt).toLocaleDateString()}{" "}
                            &ndash;{" "}
                            {new Date(booking.endAt).toLocaleDateString()}
                          </div>
                          <div>
                            <span className="block font-semibold text-agri-ink">
                              Total Amount
                            </span>
                            <span className="font-display text-sm font-bold text-agri-forest">
                              {formatCurrencyINR(booking.totalAmount)}
                            </span>
                          </div>
                        </div>
                      </div>
                    </div>

                    <div className="flex flex-wrap items-center justify-end gap-2.5 border-t border-agri-border pt-4 lg:col-span-4 lg:border-l lg:border-t-0 lg:pl-6 lg:pt-0">
                      <Button
                        variant="secondary"
                        size="sm"
                        onClick={() =>
                          navigate(`/machine/${booking.equipmentId}`)
                        }
                      >
                        <Eye className="h-3.5 w-3.5" />
                        View
                      </Button>

                      {canChat ? (
                        <Button
                          variant="secondary"
                          size="sm"
                          onClick={() => handleOpenChat(booking)}
                        >
                          <MessageSquare className="h-3.5 w-3.5" />
                          Chat
                        </Button>
                      ) : null}

                      {canRate ? (
                        <Button
                          variant="accent"
                          size="sm"
                          onClick={() =>
                            navigate(
                              `/rate-machine/${booking.equipmentId}?bookingId=${booking.bookingId}`
                            )
                          }
                        >
                          <Star className="h-3.5 w-3.5" />
                          Rate
                        </Button>
                      ) : null}

                      {canCancel ? (
                        <Button
                          variant="ghost"
                          size="sm"
                          disabled={cancellingId === booking.bookingId}
                          onClick={() => handleCancel(booking.bookingId)}
                          className="text-[#a8322d] hover:bg-red-50"
                        >
                          <XCircle className="h-3.5 w-3.5" />
                          {cancellingId === booking.bookingId
                            ? "Cancelling..."
                            : "Cancel"}
                        </Button>
                      ) : null}
                    </div>
                  </div>
                </article>
              );
            })}
          </div>
        )}
      </div>
    </PortalShell>
  );
}
