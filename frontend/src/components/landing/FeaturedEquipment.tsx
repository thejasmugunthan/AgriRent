import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { AlertCircle, ArrowRight, RefreshCw, Tractor } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { EmptyState } from "@/components/ui/EmptyState";
import { EquipmentCard } from "@/components/ui/EquipmentCard";
import { LoadingSkeleton } from "@/components/ui/LoadingSkeleton";
import { SectionHeading } from "@/components/ui/SectionHeading";
import { fetchEquipmentListings } from "@/services/marketplaceApi";
import type { EquipmentListing } from "@/types/marketplace";
import { useScrollReveal } from "@/hooks/useScrollReveal";

// Render featured published equipment cards fetched from the marketplace API.
export const FeaturedEquipment: React.FC = () => {
  const navigate = useNavigate();
  const { ref, isVisible } = useScrollReveal<HTMLElement>();
  const [listings, setListings] = useState<EquipmentListing[]>([]);
  const [savedIds, setSavedIds] = useState<Set<string>>(() => {
    try {
      const raw = localStorage.getItem("agrirent_saved_equipment");
      return raw ? new Set(JSON.parse(raw)) : new Set();
    } catch {
      return new Set();
    }
  });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadListings = async () => {
    setLoading(true);
    setError(null);
    const res = await fetchEquipmentListings();
    if (res.error) {
      setError(res.error);
      setListings([]);
    } else {
      setListings(res.data.slice(0, 8));
    }
    setLoading(false);
  };

  useEffect(() => {
    loadListings();
  }, []);

  const toggleSave = (id: string) => {
    setSavedIds((prev) => {
      const next = new Set(prev);
      if (next.has(id)) {
        next.delete(id);
      } else {
        next.add(id);
      }
      try {
        localStorage.setItem(
          "agrirent_saved_equipment",
          JSON.stringify(Array.from(next))
        );
      } catch {
        // ignore storage quota failures
      }
      return next;
    });
  };

  return (
    <section
      id="featured-equipment"
      ref={ref}
      data-visible={isVisible}
      className="reveal-section border-y border-agri-border bg-white py-16 lg:py-24"
    >
      <div className="agri-container">
        <div className="flex flex-col justify-between gap-6 sm:flex-row sm:items-end">
          <SectionHeading
            eyebrow="Marketplace Listings"
            title="Find Equipment Ready for Work."
            description="Discover agricultural machinery available from equipment owners."
          />
          <Button
            variant="secondary"
            size="md"
            onClick={() => navigate("/equipment")}
            className="self-start sm:self-auto"
          >
            Explore All Equipment
            <ArrowRight className="h-4 w-4" aria-hidden="true" />
          </Button>
        </div>

        <div className="mt-10">
          {loading ? (
            <LoadingSkeleton count={4} variant="equipment" />
          ) : error ? (
            <EmptyState
              icon={<AlertCircle className="h-6 w-6" />}
              title="Live equipment listings are currently unavailable"
              description="We could not reach the marketplace API right now. Listings are never fabricated when the backend service is offline."
              actionLabel="Retry Connection"
              onAction={loadListings}
              secondaryLabel="Open Marketplace"
              onSecondaryAction={() => navigate("/equipment")}
            />
          ) : listings.length === 0 ? (
            <EmptyState
              icon={<Tractor className="h-6 w-6" />}
              title="No published equipment listings yet"
              description="Equipment owners can publish verified tractors, harvesters, and implements to appear here for immediate farmer discovery."
              actionLabel="List Your Equipment"
              onAction={() => navigate("/register?role=owner")}
              secondaryLabel="Refresh Listings"
              onSecondaryAction={loadListings}
            />
          ) : (
            <>
              <div className="grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-4">
                {listings.map((item) => (
                  <EquipmentCard
                    key={item.id}
                    equipment={item}
                    isSaved={savedIds.has(item.id)}
                    onToggleSave={toggleSave}
                    onViewDetails={(id) => navigate(`/machine/${id}`)}
                  />
                ))}
              </div>
              <div className="mt-8 flex justify-end">
                <button
                  type="button"
                  onClick={loadListings}
                  className="inline-flex items-center gap-1.5 text-xs font-medium text-agri-muted transition-colors hover:text-agri-forest"
                >
                  <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                  Refresh live listings
                </button>
              </div>
            </>
          )}
        </div>
      </div>
    </section>
  );
};
