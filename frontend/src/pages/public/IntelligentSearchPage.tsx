import React, { useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { AlertCircle, ArrowRight, MapPin, Sparkles } from "lucide-react";
import { Navbar } from "@/components/landing/Navbar";
import { Footer } from "@/components/landing/Footer";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { EmptyState } from "@/components/ui/EmptyState";
import { queryIntelligentSearch } from "@/services/marketplaceApi";
import type { IntelligenceRecommendation } from "@/types/marketplace";
import { formatCurrencyINR } from "@/lib/utils";

const SAMPLE_PROMPTS = [
  "I need a tractor for preparing my paddy field near Coimbatore.",
  "Show available harvesters for paddy cultivation in Thanjavur.",
  "I need a cultivator for five days near Mysuru.",
];

// Render the natural-language equipment search and recommendation page.
export const IntelligentSearchPage: React.FC = () => {
  const [searchParams, setSearchParams] = useSearchParams();
  const navigate = useNavigate();

  const [prompt, setPrompt] = useState(searchParams.get("q") || "");
  const [location, setLocation] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [hasSearched, setHasSearched] = useState(false);
  const [interpreted, setInterpreted] = useState<{
    crop?: string;
    operation?: string;
    category?: string;
    location?: string;
  }>({});
  const [recommendations, setRecommendations] = useState<
    IntelligenceRecommendation[]
  >([]);

  const runSearch = async (text: string, loc?: string) => {
    const trimmed = text.trim();
    if (trimmed.length < 5) {
      setError("Please describe your farming requirement in at least 5 characters.");
      return;
    }
    setLoading(true);
    setError(null);
    setHasSearched(true);
    const res = await queryIntelligentSearch(trimmed, loc);
    if (res.error) {
      setError(res.error);
      setRecommendations([]);
      setInterpreted({});
    } else {
      setInterpreted(res.data.interpretedQuery);
      setRecommendations(res.data.recommendations);
    }
    setLoading(false);
  };

  useEffect(() => {
    const initial = searchParams.get("q");
    if (initial && initial.trim().length >= 5) {
      setPrompt(initial);
      runSearch(initial);
    }
  }, [searchParams]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (prompt.trim().length >= 5) {
      setSearchParams({ q: prompt.trim() });
    } else {
      runSearch(prompt, location);
    }
  };

  return (
    <div className="min-h-screen bg-agri-ivory text-agri-ink">
      <Navbar />
      <main className="agri-container py-12 lg:py-16">
        <div className="mx-auto max-w-4xl">
          <Badge variant="lime">AgriRent Intelligence</Badge>
          <h1 className="mt-4 font-display text-3xl font-extrabold tracking-tight text-agri-ink sm:text-4xl">
            Describe Your Farming Requirement
          </h1>
          <p className="mt-3 text-base text-agri-muted">
            Explain your crop, field task, location, or rental duration in plain
            language. AgriRent maps your requirement to agricultural operations
            and searches real marketplace availability.
          </p>

          <form
            onSubmit={handleSubmit}
            className="mt-8 rounded-xl border border-agri-border-strong bg-white p-6 shadow-card"
          >
            <label
              htmlFor="intel-query"
              className="block text-xs font-semibold uppercase tracking-wider text-agri-secondary"
            >
              Farming Requirement
            </label>
            <textarea
              id="intel-query"
              rows={3}
              value={prompt}
              onChange={(e) => setPrompt(e.target.value)}
              placeholder="Describe your farming requirement..."
              className="mt-2 w-full rounded-md border border-agri-border bg-agri-ivory p-3.5 text-sm text-agri-ink focus:border-agri-forest focus:bg-white focus:outline-none focus:ring-2 focus:ring-agri-forest/20"
            />

            <div className="mt-4 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <div className="flex flex-1 items-center gap-2 rounded-md border border-agri-border bg-agri-ivory px-3 py-2">
                <MapPin className="h-4 w-4 shrink-0 text-agri-olive" aria-hidden="true" />
                <input
                  type="text"
                  value={location}
                  onChange={(e) => setLocation(e.target.value)}
                  placeholder="Optional district or town (e.g. Coimbatore)"
                  aria-label="Optional location"
                  className="w-full bg-transparent text-sm text-agri-ink focus:outline-none"
                />
              </div>
              <Button type="submit" disabled={loading}>
                <Sparkles className="h-4 w-4" aria-hidden="true" />
                {loading ? "Analyzing..." : "Find Recommended Equipment"}
              </Button>
            </div>

            <div className="mt-4 flex flex-wrap gap-2 border-t border-agri-border pt-4">
              {SAMPLE_PROMPTS.map((sample) => (
                <button
                  key={sample}
                  type="button"
                  onClick={() => {
                    setPrompt(sample);
                    setSearchParams({ q: sample });
                  }}
                  className="rounded-md border border-agri-border bg-agri-ivory px-3 py-1.5 text-left text-xs font-medium text-agri-ink transition-colors hover:border-agri-forest hover:bg-white"
                >
                  {sample}
                </button>
              ))}
            </div>
          </form>

          <div className="mt-8">
            {error ? (
              <EmptyState
                icon={<AlertCircle className="h-6 w-6" />}
                title="Intelligent recommendation service is not connected yet"
                description={`${error}. Once the /api/v1/intelligence/search backend is online, matching crop operations and live equipment recommendations will appear here.`}
                actionLabel="Browse Marketplace Directly"
                onAction={() => navigate("/equipment")}
              />
            ) : hasSearched && !loading && recommendations.length === 0 ? (
              <EmptyState
                icon={<Sparkles className="h-6 w-6" />}
                title="No matching recommendations returned"
                description="Try specifying your crop, farming operation, and district, or browse all listed equipment directly."
                actionLabel="Browse All Equipment"
                onAction={() => navigate("/equipment")}
              />
            ) : recommendations.length > 0 ? (
              <div className="space-y-4">
                {(interpreted.crop || interpreted.operation || interpreted.category) && (
                  <div className="rounded-lg border border-agri-border bg-white p-4 text-sm">
                    <span className="font-semibold text-agri-forest">
                      Interpreted requirement:
                    </span>{" "}
                    {[
                      interpreted.crop && `Crop: ${interpreted.crop}`,
                      interpreted.operation &&
                        `Operation: ${interpreted.operation}`,
                      interpreted.category &&
                        `Category: ${interpreted.category}`,
                      interpreted.location &&
                        `Location: ${interpreted.location}`,
                    ]
                      .filter(Boolean)
                      .join(" • ")}
                  </div>
                )}

                {recommendations.map((rec) => (
                  <article
                    key={rec.equipmentId}
                    className="rounded-lg border border-agri-border bg-white p-6 shadow-subtle"
                  >
                    <div className="flex flex-wrap items-start justify-between gap-4">
                      <div>
                        <Badge variant={rec.isBookable ? "available" : "unavailable"}>
                          {rec.availabilityStatus}
                        </Badge>
                        <h2 className="mt-2 font-display text-xl font-bold text-agri-ink">
                          {rec.equipmentName}
                        </h2>
                        <p className="mt-1 text-sm text-agri-muted">
                          {rec.categoryName} &bull; Operation: {rec.operationName} &bull;{" "}
                          {rec.locationLabel}
                        </p>
                      </div>
                      <div className="text-right">
                        <p className="font-display text-xl font-bold text-agri-forest">
                          {formatCurrencyINR(rec.rentalPricePerDay)} / day
                        </p>
                        <Button
                          size="sm"
                          variant="secondary"
                          className="mt-2"
                          onClick={() => navigate(`/machine/${rec.equipmentId}`)}
                        >
                          View Details
                          <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                        </Button>
                      </div>
                    </div>
                    <p className="mt-4 rounded-md border border-agri-border bg-agri-ivory p-3.5 text-sm text-agri-ink">
                      <span className="font-semibold">Why recommended: </span>
                      {rec.reason}
                    </p>
                  </article>
                ))}
              </div>
            ) : null}
          </div>
        </div>
      </main>
      <Footer />
    </div>
  );
};

export default IntelligentSearchPage;
