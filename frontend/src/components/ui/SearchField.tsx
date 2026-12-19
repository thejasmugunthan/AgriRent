import React from "react";
import { cn } from "@/lib/utils";

interface SearchFieldProps {
  id: string;
  label: string;
  icon?: React.ReactNode;
  children: React.ReactNode;
  error?: string;
  className?: string;
}

// Render a labeled search input wrapper with optional icon and validation error.
export const SearchField: React.FC<SearchFieldProps> = ({
  id,
  label,
  icon,
  children,
  error,
  className,
}) => {
  return (
    <div className={cn("flex flex-col gap-1.5", className)}>
      <label
        htmlFor={id}
        className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-[0.08em] text-agri-muted"
      >
        {icon ? <span className="text-agri-secondary">{icon}</span> : null}
        <span>{label}</span>
      </label>
      {children}
      {error ? (
        <p className="text-xs font-medium text-[#a8322d]" role="alert">
          {error}
        </p>
      ) : null}
    </div>
  );
};
