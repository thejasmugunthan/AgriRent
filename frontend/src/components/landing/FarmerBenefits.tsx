import React from "react";
import { useNavigate } from "react-router-dom";
import { ArrowRight, Check } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { landingMedia } from "@/assets/landing";
import { useScrollReveal } from "@/hooks/useScrollReveal";

const FARMER_BENEFITS = [
  "Discover nearby agricultural machinery.",
  "Find equipment for different farming operations.",
  "Compare rental pricing.",
  "Manage bookings.",
  "Access intelligent recommendations.",
] as const;

// Render the farmer value proposition and call-to-action section.
export const FarmerBenefits: React.FC = () => {
  const navigate = useNavigate();
  const { ref, isVisible } = useScrollReveal<HTMLElement>();

  return (
    <section
      id="for-farmers"
      ref={ref}
      data-visible={isVisible}
      className="reveal-section border-t border-agri-border bg-white py-16 lg:py-24"
    >
      <div className="agri-container">
        <div className="grid items-center gap-12 lg:grid-cols-12 lg:gap-16">
          <div className="relative lg:col-span-6">
            <div
              aria-hidden="true"
              className="pointer-events-none absolute -bottom-3 -left-3 hidden h-full w-full rounded-xl border border-agri-border-strong bg-agri-ivory lg:block"
            />
            <div className="relative overflow-hidden rounded-xl border border-agri-border-strong bg-agri-ivory-muted shadow-card">
              <div className="aspect-[4/3] w-full">
                <img
                  src={landingMedia.farmerOperating}
                  alt="Indian farmer operating a tractor beside lush green fields"
                  loading="lazy"
                  decoding="async"
                  className="h-full w-full object-cover"
                />
              </div>
              <div className="absolute bottom-4 left-4 rounded-md border border-white/40 bg-agri-forest/90 px-3.5 py-1.5 text-xs font-semibold tracking-wider text-agri-lime backdrop-blur-sm">
                FOR FARMERS &amp; RENTERS
              </div>
            </div>
          </div>

          <div className="lg:col-span-6">
            <p className="text-xs font-semibold uppercase tracking-[0.14em] text-agri-secondary">
              For Farmers
            </p>
            <h2 className="mt-3 font-display text-3xl font-bold leading-[1.14] tracking-tight text-agri-ink sm:text-4xl">
              Access the Equipment You Need. Without the Cost of Ownership.
            </h2>

            <ul className="mt-8 divide-y divide-agri-border border-y border-agri-border">
              {FARMER_BENEFITS.map((benefit) => (
                <li
                  key={benefit}
                  className="flex items-center gap-3.5 py-3.5 text-base font-medium text-agri-ink"
                >
                  <span className="inline-flex h-6 w-6 shrink-0 items-center justify-center rounded-sm bg-agri-lime/45 text-agri-forest">
                    <Check className="h-3.5 w-3.5" aria-hidden="true" />
                  </span>
                  <span>{benefit}</span>
                </li>
              ))}
            </ul>

            <div className="mt-9">
              <Button
                size="lg"
                variant="primary"
                onClick={() => navigate("/equipment")}
              >
                Start Renting
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Button>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
};
