import React from "react";
import { useNavigate } from "react-router-dom";
import { ArrowRight, Check } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { landingMedia } from "@/assets/landing";
import { useAuth } from "@/hooks/useAuth";
import { useScrollReveal } from "@/hooks/useScrollReveal";

const OWNER_BENEFITS = [
  "List multiple machines.",
  "Set rental prices.",
  "Manage availability.",
  "Approve booking requests.",
  "Monitor rental activity.",
  "Track earnings.",
] as const;

// Render the owner value proposition section with dashboard or registration CTA.
export const OwnerBenefits: React.FC = () => {
  const navigate = useNavigate();
  const { ref, isVisible } = useScrollReveal<HTMLElement>();
  const { isOwner } = useAuth();

  const handleOwnerAction = () => {
    if (isOwner) {
      navigate("/owner-dashboard");
    } else {
      navigate("/register?role=owner");
    }
  };

  return (
    <section
      id="for-owners"
      ref={ref}
      data-visible={isVisible}
      className="reveal-section border-b border-agri-border bg-agri-ivory py-16 lg:py-24"
    >
      <div className="agri-container">
        <div className="grid items-center gap-12 lg:grid-cols-12 lg:gap-16">
          <div className="order-2 lg:order-1 lg:col-span-6">
            <p className="text-xs font-semibold uppercase tracking-[0.14em] text-agri-secondary">
              For Equipment Owners
            </p>
            <h2 className="mt-3 font-display text-3xl font-bold leading-[1.14] tracking-tight text-agri-ink sm:text-4xl">
              Your Equipment Can Do More. Put It to Work.
            </h2>
            <p className="mt-4 text-base leading-relaxed text-agri-muted sm:text-lg">
              Connect your agricultural machinery with farmers looking for
              reliable rental equipment.
            </p>

            <ul className="mt-8 grid grid-cols-1 border-t border-agri-border sm:grid-cols-2 sm:gap-x-6">
              {OWNER_BENEFITS.map((benefit) => (
                <li
                  key={benefit}
                  className="flex items-center gap-3 border-b border-agri-border py-3.5 text-base font-medium text-agri-ink"
                >
                  <span className="inline-flex h-6 w-6 shrink-0 items-center justify-center rounded-sm bg-agri-forest text-white">
                    <Check className="h-3.5 w-3.5" aria-hidden="true" />
                  </span>
                  <span>{benefit}</span>
                </li>
              ))}
            </ul>

            <div className="mt-9">
              <Button size="lg" variant="primary" onClick={handleOwnerAction}>
                Become an Equipment Owner
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Button>
            </div>
          </div>

          <div className="order-1 relative lg:order-2 lg:col-span-6">
            <div
              aria-hidden="true"
              className="pointer-events-none absolute -bottom-3 -right-3 hidden h-full w-full rounded-xl border border-agri-olive/35 bg-agri-lime/25 lg:block"
            />
            <div className="relative overflow-hidden rounded-xl border border-agri-border-strong bg-white shadow-card">
              <div className="aspect-[4/3] w-full">
                <img
                  src={landingMedia.ownerDepot}
                  alt="Modern tractor and attached seed drill parked at a clean rural equipment depot"
                  loading="lazy"
                  decoding="async"
                  className="h-full w-full object-cover"
                />
              </div>
              <div className="absolute bottom-4 right-4 rounded-md border border-white/40 bg-agri-forest/90 px-3.5 py-1.5 text-xs font-semibold tracking-wider text-agri-lime backdrop-blur-sm">
                FOR MACHINERY OWNERS
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
};
