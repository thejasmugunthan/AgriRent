import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  ArrowRight,
  Calculator,
  CalendarCheck,
  Search,
  Sparkles,
  Tractor,
} from "lucide-react";
import { PortalShell } from "@/components/PortalNavbar";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { landingMedia } from "@/assets/landing";
import { useAuth } from "@/hooks/useAuth";
import { formatUserName } from "@/services/authApi";
import { fetchBookings, fetchFarmerAnalytics } from "@/services/bookingsApi";
import { formatCurrencyINR } from "@/lib/utils";
import type { BookingRecord, FarmerAnalyticsData } from "@/types/marketplace";

// Render the farmer/renter dashboard overview with live booking summary and quick actions.
export default function RenterDashboard() {
  const navigate = useNavigate();
  const { user, isAuthenticated } = useAuth();
  const [bookings, setBookings] = useState<BookingRecord[]>([]);
  const [analytics, setAnalytics] = useState<FarmerAnalyticsData | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    if (!isAuthenticated) {
      setLoading(false);
      return;
    }

    Promise.allSettled([fetchBookings("farmer"), fetchFarmerAnalytics()])
      .then(([bRes, aRes]) => {
        if (!active) return;
        if (bRes.status === "fulfilled") setBookings(bRes.value);
        if (aRes.status === "fulfilled") setAnalytics(aRes.value);
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [isAuthenticated]);

  const activeCount =
    analytics?.activeBookings ??
    bookings.filter((b) =>
      ["CONFIRMED", "IN_PROGRESS", "ACTIVE"].includes(b.status)
    ).length;
  const completedCount =
    analytics?.completedBookings ??
    bookings.filter((b) => b.status === "COMPLETED").length;
  const totalSpent =
    analytics?.totalSpent ??
    bookings
      .filter((b) => b.status === "COMPLETED")
      .reduce((acc, b) => acc + b.totalAmount, 0);

  return (
    <PortalShell role="farmer">
      <div className="space-y-8">
        {/* Welcome Banner */}
        <section className="overflow-hidden rounded-xl border border-agri-border-strong bg-agri-forest text-white shadow-card">
          <div className="grid items-center gap-6 p-6 sm:p-8 lg:grid-cols-12">
            <div className="lg:col-span-8">
              <Badge variant="lime">Farmer Dashboard</Badge>
              <h1 className="mt-3 font-display text-2xl font-extrabold tracking-tight sm:text-3xl">
                Welcome back, {formatUserName(user)}
              </h1>
              <p className="mt-2 max-w-2xl text-sm text-white/80 sm:text-base">
                Discover nearby tractors, harvesters, and field implements,
                estimate transparent daily costs, and track active equipment
                bookings in one place.
              </p>
              <div className="mt-5 flex flex-wrap gap-3">
                <Button
                  variant="accent"
                  size="md"
                  onClick={() => navigate("/browse-machines")}
                >
                  <Search className="h-4 w-4" />
                  Browse Equipment
                </Button>
                <Button
                  variant="secondary"
                  size="md"
                  onClick={() => navigate("/intelligent-search")}
                >
                  <Sparkles className="h-4 w-4 text-agri-olive" />
                  Intelligent Search
                </Button>
              </div>
            </div>
            <div className="hidden overflow-hidden rounded-lg border border-white/15 lg:col-span-4 lg:block">
              <img
                src={landingMedia.farmerOperating}
                alt="Farmer operating modern agricultural machinery"
                className="h-44 w-full object-cover"
              />
            </div>
          </div>
        </section>

        {/* Summary KPIs */}
        <section className="grid gap-4 sm:grid-cols-3">
          <div className="rounded-lg border border-agri-border bg-white p-5 shadow-subtle">
            <p className="text-xs font-semibold uppercase tracking-wider text-agri-muted">
              Active & Confirmed Rentals
            </p>
            <p className="mt-2 font-display text-3xl font-extrabold text-agri-forest">
              {loading ? "—" : activeCount}
            </p>
            <p className="mt-1 text-xs text-agri-muted">
              Current scheduled field machinery
            </p>
          </div>
          <div className="rounded-lg border border-agri-border bg-white p-5 shadow-subtle">
            <p className="text-xs font-semibold uppercase tracking-wider text-agri-muted">
              Completed Rentals
            </p>
            <p className="mt-2 font-display text-3xl font-extrabold text-agri-ink">
              {loading ? "—" : completedCount}
            </p>
            <p className="mt-1 text-xs text-agri-muted">
              Eligible for verified farmer reviews
            </p>
          </div>
          <div className="rounded-lg border border-agri-border bg-white p-5 shadow-subtle">
            <p className="text-xs font-semibold uppercase tracking-wider text-agri-muted">
              Total Rental Spend
            </p>
            <p className="mt-2 font-display text-3xl font-extrabold text-agri-forest">
              {loading ? "—" : formatCurrencyINR(totalSpent)}
            </p>
            <p className="mt-1 text-xs text-agri-muted">
              Across completed bookings
            </p>
          </div>
        </section>

        {/* Quick Actions */}
        <section className="grid gap-4 md:grid-cols-3">
          <button
            type="button"
            onClick={() => navigate("/browse-machines")}
            className="flex flex-col justify-between rounded-lg border border-agri-border bg-white p-5 text-left shadow-subtle transition-colors hover:border-agri-forest"
          >
            <div>
              <Search className="h-6 w-6 text-agri-forest" />
              <h2 className="mt-3 font-display text-lg font-bold text-agri-ink">
                Find Nearby Machinery
              </h2>
              <p className="mt-1 text-sm text-agri-muted">
                Filter equipment by category, district, and rental dates.
              </p>
            </div>
            <span className="mt-4 inline-flex items-center gap-1 text-xs font-semibold text-agri-forest">
              Open catalog <ArrowRight className="h-3.5 w-3.5" />
            </span>
          </button>

          <button
            type="button"
            onClick={() => navigate("/price-predictor")}
            className="flex flex-col justify-between rounded-lg border border-agri-border bg-white p-5 text-left shadow-subtle transition-colors hover:border-agri-forest"
          >
            <div>
              <Calculator className="h-6 w-6 text-agri-forest" />
              <h2 className="mt-3 font-display text-lg font-bold text-agri-ink">
                Rental Cost Estimator
              </h2>
              <p className="mt-1 text-sm text-agri-muted">
                Preview deterministic daily pricing, taxes, and crop operation
                matches.
              </p>
            </div>
            <span className="mt-4 inline-flex items-center gap-1 text-xs font-semibold text-agri-forest">
              Estimate cost <ArrowRight className="h-3.5 w-3.5" />
            </span>
          </button>

          <button
            type="button"
            onClick={() => navigate("/my-rentals")}
            className="flex flex-col justify-between rounded-lg border border-agri-border bg-white p-5 text-left shadow-subtle transition-colors hover:border-agri-forest"
          >
            <div>
              <CalendarCheck className="h-6 w-6 text-agri-forest" />
              <h2 className="mt-3 font-display text-lg font-bold text-agri-ink">
                Manage My Rentals
              </h2>
              <p className="mt-1 text-sm text-agri-muted">
                Chat with owners, check return dates, or submit a review.
              </p>
            </div>
            <span className="mt-4 inline-flex items-center gap-1 text-xs font-semibold text-agri-forest">
              View bookings <ArrowRight className="h-3.5 w-3.5" />
            </span>
          </button>
        </section>

        {/* Recent Bookings Preview */}
        <section className="rounded-lg border border-agri-border bg-white p-6 shadow-subtle">
          <div className="mb-4 flex items-center justify-between">
            <h2 className="font-display text-lg font-bold text-agri-ink">
              Recent Bookings
            </h2>
            <Button
              variant="ghost"
              size="sm"
              onClick={() => navigate("/my-rentals")}
            >
              View All
            </Button>
          </div>
          {bookings.length === 0 ? (
            <div className="flex flex-col items-center py-8 text-center">
              <Tractor className="h-10 w-10 text-agri-muted/50" />
              <p className="mt-2 text-sm text-agri-muted">
                {isAuthenticated
                  ? "No bookings placed yet. Browse available machinery to book your first rental."
                  : "Sign in to view your active and past equipment bookings."}
              </p>
            </div>
          ) : (
            <div className="divide-y divide-agri-border">
              {bookings.slice(0, 4).map((b) => (
                <div
                  key={b.bookingId}
                  className="flex flex-wrap items-center justify-between gap-4 py-3.5"
                >
                  <div>
                    <p className="font-semibold text-agri-ink">
                      {b.equipmentName}
                    </p>
                    <p className="text-xs text-agri-muted">
                      {new Date(b.startAt).toLocaleDateString()} &rarr;{" "}
                      {new Date(b.endAt).toLocaleDateString()} &bull;{" "}
                      {b.bookingNumber}
                    </p>
                  </div>
                  <div className="flex items-center gap-3">
                    <Badge
                      variant={
                        b.status === "CONFIRMED" || b.status === "COMPLETED"
                          ? "available"
                          : "neutral"
                      }
                    >
                      {b.status}
                    </Badge>
                    <span className="font-display font-bold text-agri-forest">
                      {formatCurrencyINR(b.totalAmount)}
                    </span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>
      </div>
    </PortalShell>
  );
}
