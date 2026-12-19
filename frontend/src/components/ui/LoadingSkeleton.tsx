import React from "react";
import { cn } from "@/lib/utils";

interface LoadingSkeletonProps {
  count?: number;
  variant?: "equipment" | "category" | "card";
  className?: string;
}

// Render animated loading skeleton cards for equipment and category grids.
export const LoadingSkeleton: React.FC<LoadingSkeletonProps> = ({
  count = 4,
  variant = "equipment",
  className,
}) => {
  return (
    <div
      className={cn(
        variant === "equipment"
          ? "grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-4"
          : "grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-3",
        className
      )}
      aria-busy="true"
      aria-label="Loading content"
    >
      {Array.from({ length: count }).map((_, idx) => (
        <div
          key={idx}
          className="overflow-hidden rounded-lg border border-agri-border bg-white"
        >
          <div className="aspect-[4/3] w-full animate-pulse bg-agri-ivory-muted" />
          <div className="space-y-3 p-5">
            <div className="h-3 w-24 animate-pulse rounded bg-agri-ivory-muted" />
            <div className="h-5 w-3/4 animate-pulse rounded bg-agri-ivory-muted" />
            <div className="h-4 w-1/2 animate-pulse rounded bg-agri-ivory-muted" />
            <div className="mt-4 flex items-center justify-between border-t border-agri-border pt-4">
              <div className="h-6 w-20 animate-pulse rounded bg-agri-ivory-muted" />
              <div className="h-9 w-24 animate-pulse rounded bg-agri-ivory-muted" />
            </div>
          </div>
        </div>
      ))}
    </div>
  );
};
