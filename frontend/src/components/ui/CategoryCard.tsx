import React from "react";
import { ArrowUpRight } from "lucide-react";
import { cn } from "@/lib/utils";

interface CategoryCardProps {
  title: string;
  description: string;
  imageUrl: string;
  imageAlt: string;
  equipmentCount?: number | null;
  onSelect: () => void;
  className?: string;
}

// Render an interactive equipment category card with image and listing count.
export const CategoryCard: React.FC<CategoryCardProps> = ({
  title,
  description,
  imageUrl,
  imageAlt,
  equipmentCount,
  onSelect,
  className,
}) => {
  return (
    <button
      type="button"
      onClick={onSelect}
      className={cn(
        "group relative flex w-full flex-col overflow-hidden rounded-lg border border-agri-border bg-white text-left transition-all duration-200 hover:-translate-y-0.5 hover:border-agri-border-strong hover:shadow-card focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-agri-forest",
        className
      )}
    >
      <div className="aspect-[4/3] w-full overflow-hidden bg-agri-ivory-muted">
        <img
          src={imageUrl}
          alt={imageAlt}
          loading="lazy"
          decoding="async"
          className="h-full w-full object-cover transition-transform duration-500 ease-out group-hover:scale-105"
        />
      </div>
      <div className="flex flex-1 flex-col justify-between p-5">
        <div>
          <div className="flex items-start justify-between gap-3">
            <h3 className="font-display text-lg font-bold text-agri-ink group-hover:text-agri-forest">
              {title}
            </h3>
            <span
              className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-md border border-agri-border text-agri-secondary transition-colors group-hover:border-agri-forest group-hover:bg-agri-forest group-hover:text-white"
              aria-hidden="true"
            >
              <ArrowUpRight className="h-4 w-4" />
            </span>
          </div>
          <p className="mt-2 text-sm leading-relaxed text-agri-muted">
            {description}
          </p>
        </div>

        {typeof equipmentCount === "number" ? (
          <p className="mt-4 border-t border-agri-border pt-3 text-xs font-semibold uppercase tracking-wider text-agri-secondary">
            {equipmentCount} {equipmentCount === 1 ? "machine" : "machines"} listed
          </p>
        ) : (
          <p className="mt-4 border-t border-agri-border pt-3 text-xs font-semibold uppercase tracking-wider text-agri-secondary">
            Explore category
          </p>
        )}
      </div>
    </button>
  );
};
