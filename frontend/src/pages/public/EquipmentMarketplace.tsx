import React, { useEffect, useMemo, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import {
  AlertCircle,
  Calendar,
  MapPin,
  Search,
  Sparkles,
  Tag,
  Tractor,
} from "lucide-react";
import { Navbar } from "@/components/landing/Navbar";
import { Footer } from "@/components/landing/Footer";
import { Button } from "@/components/ui/Button";
import { EmptyState } from "@/components/ui/EmptyState";
import { EquipmentCard } from "@/components/ui/EquipmentCard";
import { LoadingSkeleton } from "@/components/ui/LoadingSkeleton";
import { SearchField } from "@/components/ui/SearchField";
import {
  fetchCategories,
  fetchEquipmentListings,
} from "@/services/marketplaceApi";
import type {
  EquipmentCategory,
  EquipmentListing,
} from "@/types/marketplace";

const FALLBACK_FILTERS = [
  { label: "Tractors", slug: "tractors" },
  { label: "Harvesters", slug: "harvesters" },
  { label: "Cultivators", slug: "cultivators" },
  { label: "Seeders", slug: "seed-drills-planters" },
  { label: "Sprayers", slug: "sprayers" },
  { label: "Irrigation Equipment", slug: "irrigation-pumps" },
];

// Render the searchable and filterable public equipment marketplace page.
export const EquipmentMarketplace: React.FC = () => {
  const [searchParams, setSearchParams] = useSearchParams();
  const navigate = useNavigate();

  const [query, setQuery] = useState(searchParams.get("q") || "");
  const [category, setCategory] = useState(searchParams.get("category") || "");
  const [location, setLocation] = useState(searchParams.get("location") || "");
  const [startDate, setStartDate] = useState(
    searchParams.get("startDate") || ""
  );
  const [endDate, setEndDate] = useState(searchParams.get("endDate") || "");
  const [validationError, setValidationError] = useState("");
  const [rentalModelFilter, setRentalModelFilter] = useState<"" | "HOURLY" | "DAILY">("");
  const [driverFilter, setDriverFilter] = useState<"" | "WITH_DRIVER" | "WITHOUT_DRIVER">("");

  const [categories, setCategories] = useState<EquipmentCategory[]>([]);
  const [listings, setListings] = useState<EquipmentListing[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [savedIds, setSavedIds] = useState<Set<string>>(() => {
    try {
      const raw = localStorage.getItem("agrirent_saved_equipment");
      return raw ? new Set(JSON.parse(raw)) : new Set();
    } catch {
      return new Set();
    }
  });

  const loadData = async (filters: {
    query?: string;
    category?: string;
    location?: string;
    startDate?: string;
    endDate?: string;
  }) => {
    setLoading(true);
    setError(null);
    const [catRes, eqRes] = await Promise.all([
      fetchCategories(),
      fetchEquipmentListings(filters),
    ]);
    if (catRes.data.length > 0) setCategories(catRes.data);
    if (eqRes.error) {
      setError(eqRes.error);
      setListings([]);
    } else {
      setListings(eqRes.data);
    }
    setLoading(false);
  };

  useEffect(() => {
    const q = searchParams.get("q") || "";
    const cat = searchParams.get("category") || "";
    const loc = searchParams.get("location") || "";
    const s = searchParams.get("startDate") || "";
    const e = searchParams.get("endDate") || "";
    setQuery(q);
    setCategory(cat);
    setLocation(loc);
    setStartDate(s);
    setEndDate(e);
    loadData({ query: q, category: cat, location: loc, startDate: s, endDate: e });
  }, [searchParams]);

  const handleApplyFilters = (e: React.FormEvent) => {
    e.preventDefault();
    setValidationError("");
    if (startDate && endDate && endDate < startDate) {
      setValidationError("End date must be on or after the start date.");
      return;
    }
    const next = new URLSearchParams();
    if (query.trim()) next.set("q", query.trim());
    if (category) next.set("category", category);
    if (location.trim()) next.set("location", location.trim());
    if (startDate) next.set("startDate", startDate);
    if (endDate) next.set("endDate", endDate);
    setSearchParams(next);
  };

  const clearFilters = () => {
    setQuery("");
    setCategory("");
    setLocation("");
    setStartDate("");
    setEndDate("");
    setRentalModelFilter("");
    setDriverFilter("");
    setValidationError("");
    setSearchParams({});
  };

  const visibleListings = useMemo(() => {
    return listings.filter((item) => {
      if (rentalModelFilter) {
        const model = item.rentalModel ?? "DAILY";
        if (rentalModelFilter === "HOURLY" && model !== "HOURLY" && model !== "BOTH") {
          return false;
        }
        if (rentalModelFilter === "DAILY" && model !== "DAILY" && model !== "BOTH") {
          return false;
        }
      }
      if (driverFilter === "WITH_DRIVER" && !item.driverIncluded) return false;
      if (driverFilter === "WITHOUT_DRIVER" && item.driverIncluded) return false;
      return true;
    });
  }, [listings, rentalModelFilter, driverFilter]);

  const toggleSave = (id: string) => {
    setSavedIds((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      try {
        localStorage.setItem(
          "agrirent_saved_equipment",
          JSON.stringify(Array.from(next))
        );
      } catch {
        // ignore storage quota
      }
      return next;
    });
  };

  const categoryOptions =
    categories.length > 0
      ? categories.map((c) => ({ label: c.categoryName, slug: c.categorySlug }))
      : FALLBACK_FILTERS;

  return (
    <div className="min-h-screen bg-agri-ivory text-agri-ink">
      <Navbar />
      <main className="agri-container py-10 lg:py-14">
        <div className="flex flex-col justify-between gap-4 border-b border-agri-border pb-8 md:flex-row md:items-end">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.14em] text-agri-secondary">
              Equipment Marketplace
            </p>
            <h1 className="mt-2 font-display text-3xl font-extrabold tracking-tight text-agri-ink sm:text-4xl">
              Explore Agricultural Machinery
            </h1>
            <p className="mt-2 max-w-2xl text-sm text-agri-muted sm:text-base">
              Filter verified listings by category, location, and rental dates.
            </p>
          </div>
          <Button
            variant="secondary"
            size="sm"
            onClick={() => navigate("/intelligent-search")}
          >
            <Sparkles className="h-4 w-4 text-agri-olive" aria-hidden="true" />
            Try Intelligent Search
          </Button>
        </div>

        <form
          onSubmit={handleApplyFilters}
          className="mt-8 rounded-xl border border-agri-border-strong bg-white p-5 shadow-subtle"
        >
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-12 lg:items-end">
            <SearchField
              id="mp-query"
              label="Equipment"
              icon={<Search className="h-3.5 w-3.5" />}
              className="lg:col-span-3"
            >
              <input
                id="mp-query"
                type="text"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Search tractor, harvester..."
                className="h-10 w-full rounded-md border border-agri-border bg-agri-ivory px-3 text-sm"
              />
            </SearchField>

            <SearchField
              id="mp-category"
              label="Category"
              icon={<Tag className="h-3.5 w-3.5" />}
              className="lg:col-span-2"
            >
              <select
                id="mp-category"
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                className="h-10 w-full rounded-md border border-agri-border bg-agri-ivory px-3 text-sm"
              >
                <option value="">All Categories</option>
                {categoryOptions.map((c) => (
                  <option key={c.slug} value={c.slug}>
                    {c.label}
                  </option>
                ))}
              </select>
            </SearchField>

            <SearchField
              id="mp-location"
              label="Location"
              icon={<MapPin className="h-3.5 w-3.5" />}
              className="lg:col-span-2"
            >
              <input
                id="mp-location"
                type="text"
                value={location}
                onChange={(e) => setLocation(e.target.value)}
                placeholder="District or pincode"
                className="h-10 w-full rounded-md border border-agri-border bg-agri-ivory px-3 text-sm"
              />
            </SearchField>

            <SearchField
              id="mp-start"
              label="Start Date"
              icon={<Calendar className="h-3.5 w-3.5" />}
              className="lg:col-span-2"
            >
              <input
                id="mp-start"
                type="date"
                value={startDate}
                onChange={(e) => setStartDate(e.target.value)}
                className="h-10 w-full rounded-md border border-agri-border bg-agri-ivory px-3 text-sm"
              />
            </SearchField>

            <SearchField
              id="mp-end"
              label="End Date"
              icon={<Calendar className="h-3.5 w-3.5" />}
              className="lg:col-span-2"
            >
              <input
                id="mp-end"
                type="date"
                value={endDate}
                onChange={(e) => setEndDate(e.target.value)}
                className="h-10 w-full rounded-md border border-agri-border bg-agri-ivory px-3 text-sm"
              />
            </SearchField>

            <div className="flex gap-2 lg:col-span-1">
              <Button type="submit" size="sm" className="h-10 w-full">
                Apply
              </Button>
            </div>
          </div>

          <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-agri-border pt-4">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-xs font-semibold uppercase tracking-wider text-agri-secondary">
                Rental Mode:
              </span>
              {(
                [
                  { value: "", label: "All Modes" },
                  { value: "HOURLY", label: "Hourly" },
                  { value: "DAILY", label: "Daily" },
                ] as const
              ).map((opt) => (
                <button
                  key={opt.label}
                  type="button"
                  onClick={() => setRentalModelFilter(opt.value)}
                  className={`rounded-full border px-3 py-1 text-xs font-medium transition-colors ${
                    rentalModelFilter === opt.value
                      ? "border-agri-forest bg-agri-forest text-white"
                      : "border-agri-border bg-agri-ivory text-agri-ink hover:bg-agri-ivory-muted"
                  }`}
                >
                  {opt.label}
                </button>
              ))}

              <span className="ml-2 text-xs font-semibold uppercase tracking-wider text-agri-secondary">
                Operator:
              </span>
              {(
                [
                  { value: "", label: "Any" },
                  { value: "WITH_DRIVER", label: "With Driver" },
                  { value: "WITHOUT_DRIVER", label: "Without Driver" },
                ] as const
              ).map((opt) => (
                <button
                  key={opt.label}
                  type="button"
                  onClick={() => setDriverFilter(opt.value)}
                  className={`rounded-full border px-3 py-1 text-xs font-medium transition-colors ${
                    driverFilter === opt.value
                      ? "border-agri-forest bg-agri-forest text-white"
                      : "border-agri-border bg-agri-ivory text-agri-ink hover:bg-agri-ivory-muted"
                  }`}
                >
                  {opt.label}
                </button>
              ))}
            </div>
            {!loading && !error ? (
              <span className="text-xs font-medium text-agri-muted">
                Showing {visibleListings.length} listing{visibleListings.length === 1 ? "" : "s"}
              </span>
            ) : null}
          </div>

          {validationError ? (
            <p className="mt-3 text-xs font-medium text-[#a8322d]" role="alert">
              {validationError}
            </p>
          ) : null}
        </form>

        <div className="mt-8">
          {loading ? (
            <LoadingSkeleton count={8} variant="equipment" />
          ) : error ? (
            <EmptyState
              icon={<AlertCircle className="h-6 w-6" />}
              title="Marketplace backend is not connected"
              description="Live listings could not be retrieved right now. Start the backend server or retry once the API is available."
              actionLabel="Retry"
              onAction={() =>
                loadData({ query, category, location, startDate, endDate })
              }
              secondaryLabel="Clear Filters"
              onSecondaryAction={clearFilters}
            />
          ) : visibleListings.length === 0 ? (
            <EmptyState
              icon={<Tractor className="h-6 w-6" />}
              title="No matching equipment found"
              description="No published machines matched your current search criteria. Try clearing filters or describing your task in Intelligent Search."
              actionLabel="Clear Filters"
              onAction={clearFilters}
              secondaryLabel="Try Intelligent Search"
              onSecondaryAction={() => navigate("/intelligent-search")}
            />
          ) : (
            <div className="grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-4">
              {visibleListings.map((item) => (
                <EquipmentCard
                  key={item.id}
                  equipment={item}
                  isSaved={savedIds.has(item.id)}
                  onToggleSave={toggleSave}
                  onViewDetails={(id) => navigate(`/machine/${id}`)}
                />
              ))}
            </div>
          )}
        </div>
      </main>
      <Footer />
    </div>
  );
};

export default EquipmentMarketplace;
