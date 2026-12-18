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
        <div className="grid items-center gap-10 lg:grid-cols-12 lg:gap-14">
          <div className="lg:col-span-6">
            <div className="overflow-hidden rounded-xl border border-agri-border bg-agri-ivory-muted shadow-card">
              <div className="aspect-[4/3] w-full">
                <img
                  src={landingMedia.farmerOperating}
                  alt="Indian farmer operating a tractor beside lush green fields"
                  loading="lazy"
                  decoding="async"
                  className="h-full w-full object-cover"
                />
              </div>
            </div>
          </div>

          <div className="lg:col-span-6">
            <p className="text-xs font-semibold uppercase tracking-[0.14em] text-agri-secondary">
              For Farmers
            </p>
            <h2 className="mt-3 font-display text-3xl font-bold leading-[1.15] tracking-tight text-agri-ink sm:text-4xl">
              Access the Equipment You Need. Without the Cost of Ownership.
            </h2>

            <ul className="mt-8 space-y-3.5">
              {FARMER_BENEFITS.map((benefit) => (
                <li
                  key={benefit}
                  className="flex items-start gap-3 text-base text-agri-ink"
                >
                  <span className="mt-0.5 inline-flex h-5 w-5 shrink-0 items-center justify-center rounded-sm bg-agri-lime/40 text-agri-forest">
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
