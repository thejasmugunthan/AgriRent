import { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { ChartColumn, History } from "lucide-react";
import { PortalShell } from "@/components/PortalNavbar";
import { Badge } from "@/components/ui/Badge";
import { fetchBookings, fetchFarmerAnalytics } from "@/services/bookingsApi";
import { extractApiError } from "@/services/httpClient";
import { formatCurrencyINR } from "@/lib/utils";
import type { BookingRecord, FarmerAnalyticsData } from "@/types/marketplace";

const CHART_COLORS = ["#123C2A", "#315E40", "#6B8E54", "#C5DC83", "#A36A1A"];

// Render the farmer rental spending and category breakdown analytics page.
export default function RenterAnalytics() {
  const [analytics, setAnalytics] = useState<FarmerAnalyticsData>({
    totalSpent: 0,
    totalBookings: 0,
    completedBookings: 0,
    activeBookings: 0,
    monthlyMetrics: [],
    categoryBreakdown: [],
  });
  const [bookings, setBookings] = useState<BookingRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    setLoading(true);

    Promise.all([fetchFarmerAnalytics(), fetchBookings("farmer")])
      .then(([analyticsData, bookingList]) => {
        if (!active) return;
        setAnalytics(analyticsData);
        setBookings(bookingList);
      })
      .catch((err) => {
        if (active) {
          setError(extractApiError(err, "Unable to load farmer analytics."));
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, []);

  return (
    <PortalShell role="farmer">
      <div className="space-y-6">
        <div>
          <h1 className="flex items-center gap-2 font-display text-2xl font-extrabold text-agri-ink sm:text-3xl">
            <ChartColumn className="h-6 w-6 text-agri-forest" />
            Rental Analytics
          </h1>
          <p className="mt-1 text-sm text-agri-muted">
            Monitor your seasonal machinery spend and rental patterns
          </p>
        </div>

        {error ? (
          <div
            role="alert"
            className="rounded-md border border-[#a8322d]/30 bg-red-50 px-4 py-3 text-sm text-[#a8322d]"
          >
            {error}
          </div>
        ) : null}

        {/* KPI Cards */}
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div className="rounded-lg border border-agri-border bg-white p-5 shadow-subtle">
            <p className="text-xs font-semibold uppercase tracking-wider text-agri-muted">
              Total Spent
            </p>
            <p className="mt-2 font-display text-2xl font-extrabold text-agri-forest">
              {loading ? "—" : formatCurrencyINR(analytics.totalSpent)}
            </p>
          </div>
          <div className="rounded-lg border border-agri-border bg-white p-5 shadow-subtle">
            <p className="text-xs font-semibold uppercase tracking-wider text-agri-muted">
              Total Bookings
            </p>
            <p className="mt-2 font-display text-2xl font-extrabold text-agri-ink">
              {loading ? "—" : analytics.totalBookings}
            </p>
          </div>
          <div className="rounded-lg border border-agri-border bg-white p-5 shadow-subtle">
            <p className="text-xs font-semibold uppercase tracking-wider text-agri-muted">
              Active Bookings
            </p>
            <p className="mt-2 font-display text-2xl font-extrabold text-agri-secondary">
              {loading ? "—" : analytics.activeBookings}
            </p>
          </div>
          <div className="rounded-lg border border-agri-border bg-white p-5 shadow-subtle">
            <p className="text-xs font-semibold uppercase tracking-wider text-agri-muted">
              Completed
            </p>
            <p className="mt-2 font-display text-2xl font-extrabold text-agri-ink">
              {loading ? "—" : analytics.completedBookings}
            </p>
          </div>
        </div>

        {/* Charts */}
        <div className="grid gap-6 lg:grid-cols-2">
          <div className="rounded-xl border border-agri-border bg-white p-6 shadow-subtle">
            <h2 className="font-display text-base font-bold text-agri-ink">
              Monthly Rentals
            </h2>
            <div className="mt-4 h-64">
              {analytics.monthlyMetrics.length === 0 ? (
                <div className="flex h-full items-center justify-center text-sm text-agri-muted">
                  No monthly rental history yet.
                </div>
              ) : (
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={analytics.monthlyMetrics}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E4E8E0" />
                    <XAxis dataKey="month" tick={{ fontSize: 12 }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                    <Tooltip />
                    <Line
                      type="monotone"
                      dataKey="count"
                      name="Rentals"
                      stroke="#123C2A"
                      strokeWidth={2.5}
                    />
                  </LineChart>
                </ResponsiveContainer>
              )}
            </div>
          </div>

          <div className="rounded-xl border border-agri-border bg-white p-6 shadow-subtle">
            <h2 className="font-display text-base font-bold text-agri-ink">
              Monthly Spend (INR)
            </h2>
            <div className="mt-4 h-64">
              {analytics.monthlyMetrics.length === 0 ? (
                <div className="flex h-full items-center justify-center text-sm text-agri-muted">
                  No monthly spend data yet.
                </div>
              ) : (
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={analytics.monthlyMetrics}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E4E8E0" />
                    <XAxis dataKey="month" tick={{ fontSize: 12 }} />
                    <YAxis tick={{ fontSize: 12 }} />
                    <Tooltip />
                    <Bar
                      dataKey="amount"
                      name="Spent (₹)"
                      fill="#315E40"
                      radius={[4, 4, 0, 0]}
                    />
                  </BarChart>
                </ResponsiveContainer>
              )}
            </div>
          </div>
        </div>

        {/* Category Breakdown & History */}
        <div className="grid gap-6 lg:grid-cols-12">
          <div className="rounded-xl border border-agri-border bg-white p-6 shadow-subtle lg:col-span-5">
            <h2 className="font-display text-base font-bold text-agri-ink">
              Most Rented Categories
            </h2>
            <div className="mt-4 h-64">
              {analytics.categoryBreakdown.length === 0 ? (
                <div className="flex h-full items-center justify-center text-sm text-agri-muted">
                  No category breakdown yet.
                </div>
              ) : (
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={analytics.categoryBreakdown.map((c) => ({
                        name: c.categoryName,
                        value: c.count,
                      }))}
                      dataKey="value"
                      nameKey="name"
                      innerRadius={48}
                      outerRadius={84}
                    >
                      {analytics.categoryBreakdown.map((_, idx) => (
                        <Cell
                          key={idx}
                          fill={CHART_COLORS[idx % CHART_COLORS.length]}
                        />
                      ))}
                    </Pie>
                    <Tooltip />
                  </PieChart>
                </ResponsiveContainer>
              )}
            </div>
          </div>

          <div className="rounded-xl border border-agri-border bg-white p-6 shadow-subtle lg:col-span-7">
            <h2 className="flex items-center gap-2 font-display text-base font-bold text-agri-ink">
              <History className="h-4 w-4 text-agri-forest" />
              Recent Rental History
            </h2>
            {bookings.length === 0 ? (
              <p className="mt-6 text-center text-sm text-agri-muted">
                No rentals found.
              </p>
            ) : (
              <div className="mt-4 divide-y divide-agri-border">
                {bookings.slice(0, 8).map((b) => (
                  <div
                    key={b.bookingId}
                    className="flex flex-wrap items-center justify-between gap-3 py-3"
                  >
                    <div>
                      <p className="font-semibold text-agri-ink">
                        {b.equipmentName}
                      </p>
                      <p className="text-xs text-agri-muted">
                        {new Date(b.startAt).toLocaleDateString()} &rarr;{" "}
                        {new Date(b.endAt).toLocaleDateString()}
                      </p>
                    </div>
                    <div className="flex items-center gap-3">
                      <Badge variant="neutral">{b.status}</Badge>
                      <span className="font-display font-bold text-agri-forest">
                        {formatCurrencyINR(b.totalAmount)}
                      </span>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </PortalShell>
  );
}
