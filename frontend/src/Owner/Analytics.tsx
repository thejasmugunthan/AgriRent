import { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { ChartColumn, Trophy } from "lucide-react";
import { PortalShell } from "@/components/PortalNavbar";
import { fetchOwnerAnalytics } from "@/services/bookingsApi";
import { extractApiError } from "@/services/httpClient";
import { formatCurrencyINR } from "@/lib/utils";
import type { OwnerAnalyticsData } from "@/types/marketplace";

// Render the owner fleet performance analytics page.
export default function Analytics() {
  const [analytics, setAnalytics] = useState<OwnerAnalyticsData>({
    totalEarnings: 0,
    totalBookings: 0,
    completedBookings: 0,
    activeBookings: 0,
    pendingBookings: 0,
    monthlyMetrics: [],
    topMachines: [],
  });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    setLoading(true);
    fetchOwnerAnalytics()
      .then((res) => {
        if (active) setAnalytics(res);
      })
      .catch((err) => {
        if (active) {
          setError(extractApiError(err, "Unable to load owner analytics."));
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
    <PortalShell role="owner">
      <div className="space-y-6">
        <div>
          <h1 className="flex items-center gap-2 font-display text-2xl font-extrabold text-agri-ink sm:text-3xl">
            <ChartColumn className="h-6 w-6 text-agri-forest" />
            Owner Performance Analytics
          </h1>
          <p className="mt-1 text-sm text-agri-muted">
            Track monthly fleet revenue, rental volume, and top-performing
            machinery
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

        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div className="rounded-lg border border-agri-border bg-white p-5 shadow-subtle">
            <p className="text-xs font-semibold uppercase tracking-wider text-agri-muted">
              Total Revenue
            </p>
            <p className="mt-2 font-display text-2xl font-extrabold text-agri-forest">
              {loading ? "—" : formatCurrencyINR(analytics.totalEarnings)}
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
              Completed Rentals
            </p>
            <p className="mt-2 font-display text-2xl font-extrabold text-agri-ink">
              {loading ? "—" : analytics.completedBookings}
            </p>
          </div>
        </div>

        <div className="grid gap-6 lg:grid-cols-2">
          <div className="rounded-xl border border-agri-border bg-white p-6 shadow-subtle">
            <h2 className="font-display text-base font-bold text-agri-ink">
              Monthly Earnings (INR)
            </h2>
            <div className="mt-4 h-64">
              {analytics.monthlyMetrics.length === 0 ? (
                <div className="flex h-full items-center justify-center text-sm text-agri-muted">
                  No monthly earnings data yet.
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
                      name="Earnings (₹)"
                      fill="#123C2A"
                      radius={[4, 4, 0, 0]}
                    />
                  </BarChart>
                </ResponsiveContainer>
              )}
            </div>
          </div>

          <div className="rounded-xl border border-agri-border bg-white p-6 shadow-subtle">
            <h2 className="font-display text-base font-bold text-agri-ink">
              Rentals Per Month
            </h2>
            <div className="mt-4 h-64">
              {analytics.monthlyMetrics.length === 0 ? (
                <div className="flex h-full items-center justify-center text-sm text-agri-muted">
                  No monthly booking trend yet.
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
                      stroke="#315E40"
                      strokeWidth={2.5}
                    />
                  </LineChart>
                </ResponsiveContainer>
              )}
            </div>
          </div>
        </div>

        {/* Top Performing Machines */}
        <div className="rounded-xl border border-agri-border bg-white p-6 shadow-subtle">
          <h2 className="flex items-center gap-2 font-display text-lg font-bold text-agri-ink">
            <Trophy className="h-5 w-5 text-amber-500" />
            Top Performing Equipment
          </h2>
          {analytics.topMachines.length === 0 ? (
            <p className="mt-4 text-center text-sm text-agri-muted">
              No completed rental revenue recorded yet.
            </p>
          ) : (
            <div className="mt-4 divide-y divide-agri-border">
              {analytics.topMachines.map((m) => (
                <div
                  key={m.equipmentId}
                  className="flex items-center justify-between py-3"
                >
                  <div>
                    <p className="font-semibold text-agri-ink">
                      {m.equipmentName}
                    </p>
                    <p className="text-xs text-agri-muted">
                      {m.bookingsCount} completed booking(s)
                    </p>
                  </div>
                  <span className="font-display font-bold text-agri-forest">
                    {formatCurrencyINR(m.totalEarnings)}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </PortalShell>
  );
}
