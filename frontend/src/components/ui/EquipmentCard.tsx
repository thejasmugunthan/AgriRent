import React from "react";
import { Heart, MapPin, ShieldCheck, Star, Tractor } from "lucide-react";
import { Badge } from "./Badge";
import { Button } from "./Button";
import { cn, formatCurrencyINR } from "@/lib/utils";
import type { EquipmentListing } from "@/types/marketplace";

interface EquipmentCardProps {
  equipment: EquipmentListing;
  isSaved?: boolean;
  onToggleSave?: (id: string) => void;
  onViewDetails: (id: string) => void;
  className?: string;
}

// Render an equipment listing card with image, pricing, rating, and save toggle.
export const EquipmentCard: React.FC<EquipmentCardProps> = ({
  equipment,
  isSaved = false,
  onToggleSave,
  onViewDetails,
  className,
}) => {
  const brandModel = [equipment.brand, equipment.model]
    .filter(Boolean)
    .join(" ");

  return (
    <article
      className={cn(
        "group flex flex-col overflow-hidden rounded-lg border border-agri-border bg-white transition-all duration-200 hover:-translate-y-0.5 hover:border-agri-border-strong hover:shadow-card",
        className
      )}
    >
      <div className="relative aspect-[4/3] w-full overflow-hidden bg-agri-ivory-muted">
        {equipment.imageUrl ? (
          <img
            src={equipment.imageUrl}
            alt={equipment.name}
            loading="lazy"
            decoding="async"
            className="h-full w-full object-cover transition-transform duration-500 ease-out group-hover:scale-105"
          />
        ) : (
          <div className="flex h-full w-full flex-col items-center justify-center gap-2 text-agri-muted">
            <Tractor className="h-8 w-8 text-agri-olive" aria-hidden="true" />
            <span className="text-xs font-medium">No image provided</span>
          </div>
        )}

        <div className="absolute left-3 top-3">
          <Badge variant={equipment.isAvailable ? "available" : "unavailable"}>
            {equipment.isAvailable ? "Available" : "Unavailable"}
          </Badge>
        </div>

        {onToggleSave ? (
          <button
            type="button"
            onClick={(e) => {
              e.stopPropagation();
              onToggleSave(equipment.id);
            }}
            aria-label={
              isSaved
                ? `Remove ${equipment.name} from saved equipment`
                : `Save ${equipment.name}`
            }
            aria-pressed={isSaved}
            className="absolute right-3 top-3 inline-flex h-9 w-9 items-center justify-center rounded-md border border-agri-border bg-white/95 text-agri-ink shadow-subtle transition-colors hover:bg-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-agri-forest"
          >
            <Heart
              className={cn(
                "h-4 w-4 transition-colors",
                isSaved
                  ? "fill-agri-forest text-agri-forest"
                  : "text-agri-muted"
              )}
            />
          </button>
        ) : null}
      </div>

      <div className="flex flex-1 flex-col justify-between p-5">
        <div>
          <div className="flex items-center justify-between gap-2 text-xs font-medium text-agri-secondary">
            <span className="truncate uppercase tracking-wider">
              {equipment.categoryName}
            </span>
            {equipment.averageRating !== null &&
            equipment.averageRating !== undefined &&
            equipment.reviewCount &&
            equipment.reviewCount > 0 ? (
              <span className="inline-flex shrink-0 items-center gap-1 text-agri-ink">
                <Star className="h-3.5 w-3.5 fill-amber-500 text-amber-500" />
                {equipment.averageRating.toFixed(1)} ({equipment.reviewCount})
              </span>
            ) : null}
          </div>

          <h3 className="mt-1.5 line-clamp-1 font-display text-lg font-bold text-agri-ink">
            {equipment.name}
          </h3>

          {brandModel ? (
            <p className="mt-0.5 line-clamp-1 text-xs font-medium text-agri-muted">
              {brandModel}
            </p>
          ) : null}

          <div className="mt-3 space-y-1.5 text-sm text-agri-muted">
            <p className="flex items-center gap-1.5">
              <MapPin className="h-3.5 w-3.5 shrink-0 text-agri-olive" />
              <span className="truncate">{equipment.locationLabel}</span>
            </p>
            <p className="flex items-center gap-1.5">
              <ShieldCheck className="h-3.5 w-3.5 shrink-0 text-agri-olive" />
              <span className="truncate">
                Owner: {equipment.ownerName}
                {equipment.ownerVerified ? " (Verified)" : ""}
              </span>
            </p>
          </div>
        </div>

        <div className="mt-5 flex items-end justify-between gap-3 border-t border-agri-border pt-4">
          <div>
            <p className="font-display text-xl font-bold text-agri-forest">
              {equipment.rentalPrice > 0
                ? formatCurrencyINR(equipment.rentalPrice)
                : "Price on request"}
            </p>
            {equipment.rentalPrice > 0 ? (
              <p className="text-xs text-agri-muted">{equipment.pricingUnit}</p>
            ) : null}
          </div>

          <Button
            size="sm"
            variant="secondary"
            onClick={() => onViewDetails(equipment.id)}
          >
            View Details
          </Button>
        </div>
      </div>
    </article>
  );
};
