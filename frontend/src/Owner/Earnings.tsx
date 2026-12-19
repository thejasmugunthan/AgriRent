import { useEffect, useMemo, useState } from "react";
import { CheckCircle2, Filter, IndianRupee } from "lucide-react";
import { PortalShell } from "@/components/PortalNavbar";
import { fetchBookings, fetchOwnerAnalytics } from "@/services/bookingsApi";
import { extractApiError } from "@/services/httpClient";
import { formatCurrencyINR } from "@/lib/utils";
import type { BookingRecord, OwnerAnalyticsData } from "@/types/marketplace";

// Render the owner earnings history page with year, machine, and date filters.
export default function Earnings() {
  const [analytics, setAnalytics] = useState<OwnerAnalyticsData | null>(null);
  const [completedBookings, setCompletedBookings] = useState<BookingRecord[]>(
    []
  );
  const [yearFilter, setYearFilter] = useState<string>(
    String(new Date().getFullYear())
  );
  const [machineFilter, setMachineFilter] = useState("all");
  const [startFilter, setStartFilter] = useState("");
  const [endFilter, setEndFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    setLoading(true);

    Promise.all([fetchOwnerAnalytics(), fetchBookings("owner")])
      .then(([analyticsData, bookingList]) => {
        if (!active) return;
        setAnalytics(analyticsData);
        setCompletedBookings(
          bookingList.filter((b) => b.status === "COMPLETED")
        );
      })
      .catch((err) => {
        if (active) {
          setError(extractApiError(err, "Unable to load earnings history."));
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, []);

  const machineNames = useMemo(
    () => Array.from(new Set(completedBookings.map((b) => b.equipmentName))),
    [completedBookings]
  );

  const filteredCompleted = useMemo(() => {
    return completedBookings.filter((b) => {
      const d = new Date(b.endAt || b.startAt);
      if (yearFilter && d.getFullYear() !== Number(yearFilter)) return false;
      if (machineFilter !== "all" && b.equipmentName !== machineFilter)
        return false;
      if (startFilter && d < new Date(startFilter)) return false;
      if (endFilter && d > new Date(`${endFilter}T23:59:59`)) return false;
      return true;
    });
  }, [completedBookings, yearFilter, machineFilter, startFilter, endFilter]);

  const totalEarnings =
    analytics?.totalEarnings ??
    completedBookings.reduce((sum, b) => sum + b.totalAmount, 0);

  return (
    <PortalShell role="owner">
      <div className="space-y-6">
        <div>
          <h1 className="font-display text-2xl font-extrabold text-agri-ink sm:text-3xl">
            Earnings History
          </h1>
          <p className="mt-1 text-sm text-agri-muted">
            Completed equipment rentals and revenue breakdown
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

        <div className="flex items-center justify-between rounded-xl border border-agri-border-strong bg-agri-forest p-6 text-white shadow-card sm:p-8">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-agri-lime">
              Cumulative Revenue
            </p>
            <p className="mt-2 font-display text-4xl font-extrabold">
              {loading ? "—" : formatCurrencyINR(totalEarnings)}
            </p>
          </div>
          <IndianRupee className="h-12 w-12 text-agri-lime/30" />
        </div>

        {/* Filters */}
        <div className="rounded-xl border border-agri-border bg-white p-5 shadow-subtle">
          <h2 className="mb-3 flex items-center gap-2 font-display text-sm font-bold text-agri-ink">
            <Filter className="h-4 w-4 text-agri-secondary" />
            Filter Completed Rentals
          </h2>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <select
              value={yearFilter}
              onChange={(e) => setYearFilter(e.target.value)}
              className="h-10 rounded-md border border-agri-border bg-agri-ivory px-3 text-sm"
            >
              <option value="">All Years</option>
              <option value={String(new Date().getFullYear())}>
                {new Date().getFullYear()}
              </option>
              <option value={String(new Date().getFullYear() - 1)}>
                {new Date().getFullYear() - 1}
              </option>
            </select>

            <select
              value={machineFilter}
              onChange={(e) => setMachineFilter(e.target.value)}
              className="h-10 rounded-md border border-agri-border bg-agri-ivory px-3 text-sm"
            >
              <option value="all">All Equipment</option>
              {machineNames.map((name) => (
                <option key={name} value={name}>
                  {name}
                </option>
              ))}
            </select>

            <input
              type="date"
              value={startFilter}
              onChange={(e) => setStartFilter(e.target.value)}
              className="h-10 rounded-md border border-agri-border bg-agri-ivory px-3 text-sm"
            />
            <input
              type="date"
              value={endFilter}
              onChange={(e) => setEndFilter(e.target.value)}
              className="h-10 rounded-md border border-agri-border bg-agri-ivory px-3 text-sm"
            />
          </div>
        </div>

        {/* Completed List */}
        <div className="rounded-xl border border-agri-border bg-white p-6 shadow-subtle">
          <h2 className="flex items-center gap-2 font-display text-lg font-bold text-agri-ink">
            <CheckCircle2 className="h-5 w-5 text-agri-forest" />
            Completed Rentals ({filteredCompleted.length})
          </h2>

          {filteredCompleted.length === 0 ? (
            <p className="py-10 text-center text-sm text-agri-muted">
              No completed rentals match your filters.
            </p>
          ) : (
            <div className="mt-4 divide-y divide-agri-border">
              {filteredCompleted.map((r) => (
                <div
                  key={r.bookingId}
                  className="flex flex-wrap items-center justify-between gap-4 py-4"
                >
                  <div>
                    <p className="font-semibold text-agri-ink">
                      {r.equipmentName}
                    </p>
                    <p className="text-xs text-agri-muted">
                      Farmer: {r.renterName || "Renter"} &bull; Completed{" "}
                      {new Date(r.endAt).toLocaleDateString()} &bull;{" "}
                      {r.bookingNumber}
                    </p>
                  </div>
                  <span className="font-display text-lg font-extrabold text-agri-forest">
                    {formatCurrencyINR(r.totalAmount)}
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
