import React from "react";
import { cn } from "@/lib/utils";
import { Button } from "./Button";

interface EmptyStateProps {
  icon?: React.ReactNode;
  title: string;
  description: string;
  actionLabel?: string;
  onAction?: () => void;
  secondaryLabel?: string;
  onSecondaryAction?: () => void;
  className?: string;
}

// Render an empty-state placeholder card with optional primary and secondary actions.
export const EmptyState: React.FC<EmptyStateProps> = ({
  icon,
  title,
  description,
  actionLabel,
  onAction,
  secondaryLabel,
  onSecondaryAction,
  className,
}) => {
  return (
    <div
      className={cn(
        "flex flex-col items-center justify-center rounded-lg border border-agri-border bg-white px-6 py-12 text-center",
        className
      )}
    >
      {icon ? (
        <div className="mb-4 inline-flex h-12 w-12 items-center justify-center rounded-lg border border-agri-border bg-agri-ivory text-agri-forest">
          {icon}
        </div>
      ) : null}
      <h3 className="font-display text-lg font-bold text-agri-ink">{title}</h3>
      <p className="mt-2 max-w-md text-sm leading-relaxed text-agri-muted">
        {description}
      </p>
      {(actionLabel || secondaryLabel) && (
        <div className="mt-6 flex flex-wrap items-center justify-center gap-3">
          {actionLabel && onAction ? (
            <Button size="sm" onClick={onAction}>
              {actionLabel}
            </Button>
          ) : null}
          {secondaryLabel && onSecondaryAction ? (
            <Button
              size="sm"
              variant="secondary"
              onClick={onSecondaryAction}
            >
              {secondaryLabel}
            </Button>
          ) : null}
        </div>
      )}
    </div>
  );
};
