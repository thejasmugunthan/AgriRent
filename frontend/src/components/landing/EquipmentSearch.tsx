import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  ArrowRight,
  Calendar,
  MapPin,
  Search,
  Sparkles,
  Tag,
} from "lucide-react";
import { Button } from "@/components/ui/Button";
import { SearchField } from "@/components/ui/SearchField";
import { fetchCategories } from "@/services/marketplaceApi";
import type { EquipmentCategory } from "@/types/marketplace";

const FALLBACK_CATEGORY_OPTIONS = [
  { label: "Tractors", slug: "tractors" },
  { label: "Harvesters", slug: "harvesters" },
  { label: "Cultivators", slug: "cultivators" },
  { label: "Seeders", slug: "seed-drills-planters" },
  { label: "Sprayers", slug: "sprayers" },
  { label: "Irrigation Equipment", slug: "irrigation-pumps" },
];

const EXAMPLE_PROMPT =
  "I need a tractor for preparing my paddy field near Coimbatore.";

// Render the landing search bar for keyword, category, location, and rental dates.
export const EquipmentSearch: React.FC = () => {
  const navigate = useNavigate();
  const [categories, setCategories] = useState<EquipmentCategory[]>([]);
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState("");
  const [location, setLocation] = useState("");
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [dateError, setDateError] = useState("");

  const [intelligentOpen, setIntelligentOpen] = useState(false);
  const [intelligentPrompt, setIntelligentPrompt] = useState("");
  const [intelligentError, setIntelligentError] = useState("");

  useEffect(() => {
    let active = true;
    fetchCategories().then((res) => {
      if (active && res.data.length > 0) {
        setCategories(res.data);
      }
    });
    return () => {
      active = false;
    };
  }, []);

  const todayISO = new Date().toISOString().split("T")[0];

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setDateError("");

    if (startDate && startDate < todayISO) {
      setDateError("Start date cannot be in the past.");
      return;
    }
    if (startDate && endDate && endDate < startDate) {
      setDateError("End date must be on or after the start date.");
      return;
    }
    if (endDate && !startDate) {
      setDateError("Select a rental start date first.");
      return;
    }

    const params = new URLSearchParams();
    if (query.trim()) params.set("q", query.trim());
    if (category) params.set("category", category);
    if (location.trim()) params.set("location", location.trim());
    if (startDate) params.set("startDate", startDate);
    if (endDate) params.set("endDate", endDate);

    const qs = params.toString();
    navigate(qs ? `/equipment?${qs}` : "/equipment");
  };

  const handleIntelligentSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = intelligentPrompt.trim();
    if (trimmed.length < 5) {
      setIntelligentError(
        "Please describe your crop, farming task, or location (at least 5 characters)."
      );
      return;
    }
    setIntelligentError("");
    navigate(`/intelligent-search?q=${encodeURIComponent(trimmed)}`);
  };

  const categoryOptions =
    categories.length > 0
      ? categories.map((c) => ({
          label: c.categoryName,
          slug: c.categorySlug,
        }))
      : FALLBACK_CATEGORY_OPTIONS;

  return (
    <section
      aria-label="Search agricultural equipment"
      className="relative z-20 -mt-8 pb-12 lg:-mt-12"
    >
      <div className="agri-container">
        <div className="overflow-hidden rounded-xl border border-agri-border-strong bg-white shadow-elevated">
          {/* Top Forest Hairline Accent & Dock Header */}
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-agri-border bg-agri-ivory/70 px-5 py-3 sm:px-6">
            <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.12em] text-agri-forest">
              <span className="h-2 w-2 rounded-full bg-agri-olive" aria-hidden="true" />
              <span>Marketplace Availability Search</span>
            </div>
            <button
              type="button"
              onClick={() => setIntelligentOpen((prev) => !prev)}
              aria-expanded={intelligentOpen}
              className="inline-flex items-center gap-1.5 rounded-md border border-agri-border-strong bg-white px-3 py-1.5 text-xs font-semibold text-agri-forest transition-colors hover:border-agri-forest hover:bg-agri-ivory focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-agri-forest"
            >
              <Sparkles className="h-3.5 w-3.5 text-agri-olive" aria-hidden="true" />
              <span>Not sure what equipment you need?</span>
              <ArrowRight className="h-3 w-3" aria-hidden="true" />
            </button>
          </div>

          <div className="p-5 sm:p-6">
            <form onSubmit={handleSubmit} noValidate>
              <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-12 lg:items-end lg:gap-3">
                <SearchField
                  id="search-equipment"
                  label="Equipment Search"
                  icon={<Search className="h-3.5 w-3.5" />}
                  className="lg:col-span-3"
                >
                  <input
                    id="search-equipment"
                    type="text"
                    value={query}
                    onChange={(e) => setQuery(e.target.value)}
                    placeholder="Tractor, harvester, rotavator..."
                    className="h-11 w-full rounded-md border border-agri-border bg-agri-ivory px-3.5 text-sm text-agri-ink placeholder:text-agri-muted/75 focus:border-agri-forest focus:bg-white focus:outline-none focus:ring-2 focus:ring-agri-forest/20"
                  />
                </SearchField>

                <SearchField
                  id="search-category"
                  label="Equipment Category"
                  icon={<Tag className="h-3.5 w-3.5" />}
                  className="lg:col-span-2"
                >
                  <select
                    id="search-category"
                    value={category}
                    onChange={(e) => setCategory(e.target.value)}
                    className="h-11 w-full rounded-md border border-agri-border bg-agri-ivory px-3 text-sm text-agri-ink focus:border-agri-forest focus:bg-white focus:outline-none focus:ring-2 focus:ring-agri-forest/20"
                  >
                    <option value="">All Categories</option>
                    {categoryOptions.map((opt) => (
                      <option key={opt.slug} value={opt.slug}>
                        {opt.label}
                      </option>
                    ))}
                  </select>
                </SearchField>

                <SearchField
                  id="search-location"
                  label="Location"
                  icon={<MapPin className="h-3.5 w-3.5" />}
                  className="lg:col-span-2"
                >
                  <input
                    id="search-location"
                    type="text"
                    value={location}
                    onChange={(e) => setLocation(e.target.value)}
                    placeholder="District, town, or pincode"
                    className="h-11 w-full rounded-md border border-agri-border bg-agri-ivory px-3.5 text-sm text-agri-ink placeholder:text-agri-muted/75 focus:border-agri-forest focus:bg-white focus:outline-none focus:ring-2 focus:ring-agri-forest/20"
                  />
                </SearchField>

                <SearchField
                  id="search-start-date"
                  label="Rental Start Date"
                  icon={<Calendar className="h-3.5 w-3.5" />}
                  className="lg:col-span-2"
                >
                  <input
                    id="search-start-date"
                    type="date"
                    min={todayISO}
                    value={startDate}
                    onChange={(e) => {
                      setStartDate(e.target.value);
                      setDateError("");
                    }}
                    className="h-11 w-full rounded-md border border-agri-border bg-agri-ivory px-3 text-sm text-agri-ink focus:border-agri-forest focus:bg-white focus:outline-none focus:ring-2 focus:ring-agri-forest/20"
                  />
                </SearchField>

                <SearchField
                  id="search-end-date"
                  label="Rental End Date"
                  icon={<Calendar className="h-3.5 w-3.5" />}
                  className="lg:col-span-2"
                >
                  <input
                    id="search-end-date"
                    type="date"
                    min={startDate || todayISO}
                    value={endDate}
                    onChange={(e) => {
                      setEndDate(e.target.value);
                      setDateError("");
                    }}
                    className="h-11 w-full rounded-md border border-agri-border bg-agri-ivory px-3 text-sm text-agri-ink focus:border-agri-forest focus:bg-white focus:outline-none focus:ring-2 focus:ring-agri-forest/20"
                  />
                </SearchField>

                <div className="md:col-span-2 lg:col-span-1">
                  <Button type="submit" className="h-11 w-full px-3">
                    Find Equipment
                  </Button>
                </div>
              </div>

              {dateError ? (
                <p
                  className="mt-3 text-sm font-medium text-[#a8322d]"
                  role="alert"
                >
                  {dateError}
                </p>
              ) : null}
            </form>

            {/* Quick Example Hint */}
            {!intelligentOpen ? (
              <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-agri-border pt-3.5 text-xs text-agri-muted">
                <span>
                  Search by machine type or describe your crop operation to
                  discover matching equipment.
                </span>
                <button
                  type="button"
                  onClick={() =>
                    navigate(
                      `/intelligent-search?q=${encodeURIComponent(EXAMPLE_PROMPT)}`
                    )
                  }
                  className="font-medium text-agri-forest transition-colors hover:text-agri-secondary"
                >
                  Try: &ldquo;{EXAMPLE_PROMPT}&rdquo;
                </button>
              </div>
            ) : (
              <form
                onSubmit={handleIntelligentSubmit}
                className="mt-4 rounded-lg border border-agri-forest/20 bg-agri-ivory p-4"
              >
                <label
                  htmlFor="intelligent-search-input"
                  className="block text-xs font-semibold uppercase tracking-wider text-agri-secondary"
                >
                  Intelligent Farming Search
                </label>
                <div className="mt-2 flex flex-col gap-3 sm:flex-row">
                  <input
                    id="intelligent-search-input"
                    type="text"
                    value={intelligentPrompt}
                    onChange={(e) => {
                      setIntelligentPrompt(e.target.value);
                      setIntelligentError("");
                    }}
                    placeholder="Describe your farming requirement..."
                    className="h-11 flex-1 rounded-md border border-agri-border bg-white px-4 text-sm text-agri-ink placeholder:text-agri-muted focus:border-agri-forest focus:outline-none focus:ring-2 focus:ring-agri-forest/20"
                  />
                  <Button type="submit" variant="primary" size="md">
                    Open Intelligent Search
                    <ArrowRight className="h-4 w-4" aria-hidden="true" />
                  </Button>
                </div>
                {intelligentError ? (
                  <p
                    className="mt-2 text-xs font-medium text-[#a8322d]"
                    role="alert"
                  >
                    {intelligentError}
                  </p>
                ) : (
                  <p className="mt-2 text-xs text-agri-muted">
                    Example: &ldquo;{EXAMPLE_PROMPT}&rdquo;
                  </p>
                )}
              </form>
            )}
          </div>
        </div>
      </div>
    </section>
  );
};
