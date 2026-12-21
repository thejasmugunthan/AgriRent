import React, { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  ArrowDownUp,
  LocateFixed,
  MapPin,
  Search,
  Tag,
  Tractor,
} from "lucide-react";
import { PortalShell } from "@/components/PortalNavbar";
import { Button } from "@/components/ui/Button";
import { EmptyState } from "@/components/ui/EmptyState";
import { EquipmentCard } from "@/components/ui/EquipmentCard";
import { LoadingSkeleton } from "@/components/ui/LoadingSkeleton";
import {
  fetchCategories,
  fetchEquipmentListings,
} from "@/services/marketplaceApi";
import type {
  EquipmentCategory,
  EquipmentListing,
} from "@/types/marketplace";

// Render the farmer portal equipment browser with category, location, and price sorting.
export default function BrowseMachines() {
  const navigate = useNavigate();

  const [listings, setListings] = useState<EquipmentListing[]>([]);
  const [categories, setCategories] = useState<EquipmentCategory[]>([]);
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState("");
  const [location, setLocation] = useState("");
  const [minPrice, setMinPrice] = useState("");
  const [maxPrice, setMaxPrice] = useState("");
  const [rentalModelFilter, setRentalModelFilter] = useState<"" | "HOURLY" | "DAILY">("");
  const [driverFilter, setDriverFilter] = useState<"" | "WITH_DRIVER" | "WITHOUT_DRIVER">("");
  const [sortOrder, setSortOrder] = useState<"asc" | "desc">("asc");
  const [loading, setLoading] = useState(true);
  const [gpsLoading, setGpsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [geoNotice, setGeoNotice] = useState<string | null>(null);

  // Load categories and published equipment listings from FastAPI /api/v1.
  const loadMarketplace = async (filters?: {
    query?: string;
    category?: string;
    location?: string;
  }) => {
    setLoading(true);
    setError(null);
    const [catRes, eqRes] = await Promise.all([
      fetchCategories(),
      fetchEquipmentListings({
        query: filters?.query ?? query,
        category: filters?.category ?? category,
        location: filters?.location ?? location,
      }),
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
    loadMarketplace({});
  }, []);

  // Detect approximate district or postal code via browser geolocation.
  const detectLocation = () => {
    if (!navigator.geolocation) {
      setGeoNotice("Geolocation is not supported in this browser.");
      return;
    }
    setGpsLoading(true);
    setGeoNotice(null);
    navigator.geolocation.getCurrentPosition(
      async ({ coords }) => {
        try {
          const res = await fetch(
            `https://nominatim.openstreetmap.org/reverse?format=json&lat=${coords.latitude}&lon=${coords.longitude}`
          );
          const data = await res.json();
          const detected =
            data?.address?.city ||
            data?.address?.state_district ||
            data?.address?.postcode ||
            "";
          if (detected) {
            setLocation(String(detected));
            loadMarketplace({ location: String(detected) });
          } else {
            setGeoNotice("Unable to determine your district from coordinates.");
          }
        } catch {
          setGeoNotice("Could not reverse-geocode your current location.");
        } finally {
          setGpsLoading(false);
        }
      },
      () => {
        setGeoNotice("Location permission denied.");
        setGpsLoading(false);
      }
    );
  };

  const filteredListings = useMemo(() => {
    return listings
      .filter((item) => {
        if (minPrice && item.rentalPrice < Number(minPrice)) return false;
        if (maxPrice && item.rentalPrice > Number(maxPrice)) return false;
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
      })
      .sort((a, b) =>
        sortOrder === "asc"
          ? a.rentalPrice - b.rentalPrice
          : b.rentalPrice - a.rentalPrice
      );
  }, [listings, minPrice, maxPrice, rentalModelFilter, driverFilter, sortOrder]);

  // Apply search filters against FastAPI /api/v1/equipment.
  const handleFilterSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    loadMarketplace({ query, category, location });
  };

  // Clear all active filters and reload default listings.
  const handleClear = () => {
    setQuery("");
    setCategory("");
    setLocation("");
    setMinPrice("");
    setMaxPrice("");
    setRentalModelFilter("");
    setDriverFilter("");
    setGeoNotice(null);
    loadMarketplace({ query: "", category: "", location: "" });
  };

  return (
    <PortalShell role="farmer">
      <div className="space-y-6">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <h1 className="font-display text-2xl font-extrabold text-agri-ink sm:text-3xl">
              Browse Equipment
            </h1>
            <p className="mt-1 text-sm text-agri-muted">
              Search verified agricultural machinery with hourly and daily rental options
            </p>
          </div>
          <Button
            variant="secondary"
            size="sm"
            onClick={() =>
              setSortOrder((prev) => (prev === "asc" ? "desc" : "asc"))
            }
          >
            <ArrowDownUp className="h-4 w-4" />
            Price: {sortOrder === "asc" ? "Low to High" : "High to Low"}
          </Button>
        </div>

        {/* Filters */}
        <form
          onSubmit={handleFilterSubmit}
          className="rounded-lg border border-agri-border bg-white p-4 shadow-subtle"
        >
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-6">
            <div className="relative lg:col-span-2">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-agri-muted" />
              <input
                type="text"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Search tractor, harvester, sprayer..."
                className="h-10 w-full rounded-md border border-agri-border bg-agri-ivory pl-9 pr-3 text-sm focus:border-agri-forest focus:bg-white focus:outline-none"
              />
            </div>

            <div className="relative">
              <Tag className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-agri-muted" />
              <select
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                className="h-10 w-full rounded-md border border-agri-border bg-agri-ivory pl-9 pr-3 text-sm focus:border-agri-forest focus:bg-white focus:outline-none"
              >
                <option value="">All Categories</option>
                {categories.map((c) => (
                  <option key={c.categorySlug} value={c.categorySlug}>
                    {c.categoryName}
                  </option>
                ))}
              </select>
            </div>

            <div className="relative">
              <MapPin className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-agri-muted" />
              <input
                type="text"
                value={location}
                onChange={(e) => setLocation(e.target.value)}
                placeholder="District or pincode"
                className="h-10 w-full rounded-md border border-agri-border bg-agri-ivory pl-9 pr-3 text-sm focus:border-agri-forest focus:bg-white focus:outline-none"
              />
            </div>

            <div className="flex gap-2">
              <input
                type="number"
                min={0}
                value={minPrice}
                onChange={(e) => setMinPrice(e.target.value)}
                placeholder="Min ₹"
                className="h-10 w-1/2 rounded-md border border-agri-border bg-agri-ivory px-2.5 text-sm focus:border-agri-forest focus:bg-white focus:outline-none"
              />
              <input
                type="number"
                min={0}
                value={maxPrice}
                onChange={(e) => setMaxPrice(e.target.value)}
                placeholder="Max ₹"
                className="h-10 w-1/2 rounded-md border border-agri-border bg-agri-ivory px-2.5 text-sm focus:border-agri-forest focus:bg-white focus:outline-none"
              />
            </div>

            <div className="flex gap-2">
              <Button type="submit" size="sm" className="h-10 flex-1">
                Filter
              </Button>
              <Button
                type="button"
                variant="secondary"
                size="sm"
                onClick={detectLocation}
                disabled={gpsLoading}
                title="Detect my location"
                className="h-10 px-3"
              >
                <LocateFixed className="h-4 w-4" />
              </Button>
            </div>
          </div>
          <div className="mt-3 flex flex-wrap items-center gap-2 border-t border-agri-border pt-3">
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
          {geoNotice ? (
            <p className="mt-2 text-xs text-agri-muted">{geoNotice}</p>
          ) : null}
        </form>

        {/* Results */}
        {loading ? (
          <LoadingSkeleton count={6} variant="equipment" />
        ) : error ? (
          <EmptyState
            icon={<Tractor className="h-6 w-6" />}
            title="Unable to load listings"
            description={error}
            actionLabel="Retry"
            onAction={() => loadMarketplace()}
          />
        ) : filteredListings.length === 0 ? (
          <EmptyState
            icon={<Tractor className="h-6 w-6" />}
            title="No equipment matched your filters"
            description="Adjust your price bounds, location, or category to view more available listings."
            actionLabel="Reset Filters"
            onAction={handleClear}
          />
        ) : (
          <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {filteredListings.map((item) => (
              <EquipmentCard
                key={item.id}
                equipment={item}
                onViewDetails={(id) => navigate(`/machine/${id}`)}
              />
            ))}
          </div>
        )}
      </div>
    </PortalShell>
  );
}
