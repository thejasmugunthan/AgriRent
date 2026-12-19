import React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

const badgeVariants = cva(
  "inline-flex items-center gap-1.5 rounded-sm px-2.5 py-1 text-xs font-semibold tracking-wide uppercase",
  {
    variants: {
      variant: {
        neutral: "bg-agri-ivory-muted text-agri-ink border border-agri-border",
        forest: "bg-agri-forest/10 text-agri-forest border border-agri-forest/15",
        lime: "bg-agri-lime/25 text-agri-forest border border-agri-olive/30",
        darkLime: "bg-agri-lime/15 text-agri-lime border border-agri-lime/25",
        available: "bg-emerald-50 text-emerald-800 border border-emerald-200",
        unavailable: "bg-stone-100 text-stone-600 border border-stone-200",
      },
    },
    defaultVariants: {
      variant: "neutral",
    },
  }
);

export interface BadgeProps
  extends React.HTMLAttributes<HTMLSpanElement>,
    VariantProps<typeof badgeVariants> {}

// Render a styled status or category badge pill.
export const Badge: React.FC<BadgeProps> = ({
  className,
  variant,
  ...props
}) => <span className={cn(badgeVariants({ variant }), className)} {...props} />;
