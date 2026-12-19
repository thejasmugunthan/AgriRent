import React from "react";

interface BrandLogoProps {
  variant?: "dark" | "light";
  className?: string;
}

/**
 * Custom geometric AgriRent brand identity combining agricultural field contours
 * with a precision reticle / machinery emblem.
 */
// Render the geometric AgriRent SVG brand mark and wordmark.
export const BrandLogo: React.FC<BrandLogoProps> = ({
  variant = "dark",
  className = "",
}) => {
  const textColor =
    variant === "light" ? "text-white" : "text-[var(--color-forest-900)]";
  const badgeBg =
    variant === "light"
      ? "bg-white/10 border-white/20"
      : "bg-[var(--color-forest-900)] border-[var(--color-forest-900)]";
  const primaryStroke = variant === "light" ? "#C5DC83" : "#C5DC83";
  const secondaryStroke = variant === "light" ? "#FFFFFF" : "#FFFFFF";

  return (
    <span className={`inline-flex items-center gap-2.5 select-none ${className}`}>
      <span
        className={`inline-flex h-9 w-9 items-center justify-center rounded-md border ${badgeBg}`}
        aria-hidden="true"
      >
        <svg
          width="20"
          height="20"
          viewBox="0 0 24 24"
          fill="none"
          xmlns="http://www.w3.org/2000/svg"
        >
          {/* Precision A-frame / field boundary */}
          <path
            d="M4.5 18.5L12 4.5L19.5 18.5"
            stroke={secondaryStroke}
            strokeWidth="1.9"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
          {/* Contoured agricultural terrace rows */}
          <path
            d="M7.5 14.25C9.4 13.1 14.6 13.1 16.5 14.25"
            stroke={primaryStroke}
            strokeWidth="1.9"
            strokeLinecap="round"
          />
          <path
            d="M6 17.75C9.5 16.25 14.5 16.25 18 17.75"
            stroke={primaryStroke}
            strokeWidth="1.7"
            strokeLinecap="round"
          />
          {/* Precision node */}
          <circle cx="12" cy="9.75" r="1.4" fill={primaryStroke} />
        </svg>
      </span>
      <span
        className={`font-display text-xl font-extrabold tracking-tight ${textColor}`}
      >
        AgriRent
      </span>
    </span>
  );
};
