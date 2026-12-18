import React from "react";
import { useNavigate } from "react-router-dom";
import { ArrowRight, Check } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { landingMedia } from "@/assets/landing";
import { getCurrentUser } from "@/utils/auth";
import { useScrollReveal } from "@/hooks/useScrollReveal";

const OWNER_BENEFITS = [
  "List multiple machines.",
  "Set rental prices.",
  "Manage availability.",
  "Approve booking requests.",
  "Monitor rental activity.",
  "Track earnings.",
] as const;

export const OwnerBenefits: React.FC = () => {
  const navigate = useNavigate();
  const { ref, isVisible } = useScrollReveal<HTMLElement>();
  const user = getCurrentUser();

  const handleOwnerAction = () => {
    if (user?.role === "owner") {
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
        <div className="grid items-center gap-10 lg:grid-cols-12 lg:gap-14">
          <div className="order-2 lg:order-1 lg:col-span-6">
            <p className="text-xs font-semibold uppercase tracking-[0.14em] text-agri-secondary">
              For Equipment Owners
            </p>
            <h2 className="mt-3 font-display text-3xl font-bold leading-[1.15] tracking-tight text-agri-ink sm:text-4xl">
              Your Equipment Can Do More. Put It to Work.
            </h2>
            <p className="mt-4 text-base leading-relaxed text-agri-muted sm:text-lg">
              Connect your agricultural machinery with farmers looking for
              reliable rental equipment.
            </p>

            <ul className="mt-8 grid grid-cols-1 gap-3.5 sm:grid-cols-2">
              {OWNER_BENEFITS.map((benefit) => (
                <li
                  key={benefit}
                  className="flex items-start gap-3 text-base text-agri-ink"
                >
                  <span className="mt-0.5 inline-flex h-5 w-5 shrink-0 items-center justify-center rounded-sm bg-agri-forest text-white">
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

          <div className="order-1 lg:order-2 lg:col-span-6">
            <div className="overflow-hidden rounded-xl border border-agri-border-strong bg-white shadow-card">
              <div className="aspect-[4/3] w-full">
                <img
                  src={landingMedia.ownerDepot}
                  alt="Modern tractor and attached seed drill parked at a clean rural equipment depot"
                  loading="lazy"
                  decoding="async"
                  className="h-full w-full object-cover"
                />
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
};
