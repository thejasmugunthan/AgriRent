import React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

export const buttonVariants = cva(
  "inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-md font-medium transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-agri-forest focus-visible:ring-offset-2 focus-visible:ring-offset-agri-ivory disabled:pointer-events-none disabled:opacity-50",
  {
    variants: {
      variant: {
        primary:
          "bg-agri-forest text-white hover:bg-agri-secondary border border-transparent shadow-subtle",
        secondary:
          "bg-white text-agri-forest border border-agri-border-strong hover:bg-agri-ivory-muted",
        accent:
          "bg-agri-lime text-agri-forest font-semibold hover:bg-[#d2e695] border border-transparent",
        ghost:
          "bg-transparent text-agri-ink hover:bg-agri-ivory-muted border border-transparent",
        outlineLight:
          "bg-transparent text-white border border-white/35 hover:bg-white/10",
      },
      size: {
        sm: "h-9 px-3.5 text-sm",
        md: "h-11 px-5 text-sm",
        lg: "h-12 px-6 text-base",
      },
    },
    defaultVariants: {
      variant: "primary",
      size: "md",
    },
  }
);

export interface ButtonProps
  extends React.ButtonHTMLAttributes<HTMLButtonElement>,
    VariantProps<typeof buttonVariants> {}

// Render a themed button supporting primary, secondary, accent, ghost, and outline variants.
export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant, size, type = "button", ...props }, ref) => (
    <button
      ref={ref}
      type={type}
      className={cn(buttonVariants({ variant, size }), className)}
      {...props}
    />
  )
);
Button.displayName = "Button";
