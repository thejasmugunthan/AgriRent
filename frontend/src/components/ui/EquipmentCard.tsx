import React from "react";
import {
  Clock,
  Heart,
  MapPin,
  ShieldCheck,
  Star,
  Tractor,
  UserCheck,
} from "lucide-react";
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

// Render an equipment listing card with rental model badges, driver status, pricing, and rating.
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

  const rentalModel = equipment.rentalModel ?? (equipment.pricingUnit === "per hour" ? "HOURLY" : "DAILY");
  const supportsHourly = rentalModel === "HOURLY" || rentalModel === "BOTH";
  const supportsDaily = rentalModel === "DAILY" || rentalModel === "BOTH";

  const hourlyPrice =
    supportsHourly &&
    equipment.rentalPricePerHour !== null &&
    equipment.rentalPricePerHour !== undefined &&
    equipment.rentalPricePerHour > 0
      ? equipment.rentalPricePerHour
      : supportsHourly && equipment.pricingUnit === "per hour" && equipment.rentalPrice > 0
        ? equipment.rentalPrice
        : null;

  const dailyPriceCandidate =
    equipment.rentalPricePerDay !== undefined && equipment.rentalPricePerDay > 0
      ? equipment.rentalPricePerDay
      : equipment.pricingUnit === "per day" && equipment.rentalPrice > 0
        ? equipment.rentalPrice
        : 0;
  const dailyPrice =
    supportsDaily && dailyPriceCandidate > 0 ? dailyPriceCandidate : null;

  const hasRating =
    equipment.averageRating !== null &&
    equipment.averageRating !== undefined &&
    typeof equipment.reviewCount === "number" &&
    equipment.reviewCount > 0;

  return (
    <article
      className={cn(
        "group flex flex-col overflow-hidden rounded-xl border border-agri-border bg-white transition-all duration-200 hover:-translate-y-0.5 hover:border-agri-border-strong hover:shadow-card",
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

        <div className="absolute left-3 top-3 flex flex-wrap items-center gap-1.5">
          <Badge variant={equipment.isAvailable ? "available" : "unavailable"}>
            {equipment.isAvailable ? "Available" : "Unavailable"}
          </Badge>
          {equipment.condition ? (
            <Badge variant="neutral" className="bg-white/95 backdrop-blur-sm">
              {equipment.condition}
            </Badge>
          ) : null}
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
            {hasRating ? (
              <span className="inline-flex shrink-0 items-center gap-1 font-semibold text-agri-ink">
                <Star className="h-3.5 w-3.5 fill-amber-500 text-amber-500" />
                {equipment.averageRating!.toFixed(1)} ({equipment.reviewCount})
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

          <div className="mt-3 flex flex-wrap gap-1.5">
            {supportsHourly ? (
              <Badge variant="lime" className="text-[11px]">
                <Clock className="h-3 w-3" aria-hidden="true" />
                Hourly Rental
              </Badge>
            ) : null}
            {supportsDaily ? (
              <Badge variant="forest" className="text-[11px]">
                Daily Rental
              </Badge>
            ) : null}
            <Badge
              variant={equipment.driverIncluded ? "available" : "neutral"}
              className="text-[11px]"
            >
              <UserCheck className="h-3 w-3" aria-hidden="true" />
              {equipment.driverIncluded ? "With Driver" : "Without Driver"}
            </Badge>
          </div>

          <div className="mt-3 space-y-1.5 text-sm text-agri-muted">
            <p className="flex items-center gap-1.5">
              <MapPin className="h-3.5 w-3.5 shrink-0 text-agri-olive" />
              <span className="truncate">{equipment.locationLabel}</span>
            </p>
            <p className="flex items-center gap-1.5">
              <ShieldCheck
                className={cn(
                  "h-3.5 w-3.5 shrink-0",
                  equipment.ownerVerified
                    ? "text-emerald-700"
                    : "text-agri-olive"
                )}
              />
              <span className="truncate">
                Owner: {equipment.ownerName}
                {equipment.ownerVerified ? " (Verified)" : ""}
              </span>
            </p>
          </div>
        </div>

        <div className="mt-5 flex items-end justify-between gap-3 border-t border-agri-border pt-4">
          <div className="space-y-0.5">
            {hourlyPrice !== null && dailyPrice !== null ? (
              <>
                <p className="font-display text-lg font-bold text-agri-forest">
                  {formatCurrencyINR(hourlyPrice)}
                  <span className="ml-1 text-xs font-normal text-agri-muted">
                    / hr
                  </span>
                </p>
                <p className="text-xs font-medium text-agri-muted">
                  {formatCurrencyINR(dailyPrice)} / day
                </p>
              </>
            ) : hourlyPrice !== null ? (
              <>
                <p className="font-display text-xl font-bold text-agri-forest">
                  {formatCurrencyINR(hourlyPrice)}
                </p>
                <p className="text-xs text-agri-muted">per hour</p>
              </>
            ) : dailyPrice !== null ? (
              <>
                <p className="font-display text-xl font-bold text-agri-forest">
                  {formatCurrencyINR(dailyPrice)}
                </p>
                <p className="text-xs text-agri-muted">per day</p>
              </>
            ) : (
              <p className="font-display text-base font-bold text-agri-forest">
                Price on request
              </p>
            )}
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
