import React from "react";
import { useNavigate } from "react-router-dom";
import { ArrowRight } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { landingMedia } from "@/assets/landing";
import { useScrollReveal } from "@/hooks/useScrollReveal";

// Render the bottom conversion banner encouraging farmers and owners to join.
export const FinalCTA: React.FC = () => {
  const navigate = useNavigate();
  const { ref, isVisible } = useScrollReveal<HTMLElement>();

  return (
    <section
      ref={ref}
      data-visible={isVisible}
      className="reveal-section relative overflow-hidden bg-agri-forest py-20 text-white lg:py-28"
    >
      <img
        src={landingMedia.ctaFields}
        alt=""
        aria-hidden="true"
        loading="lazy"
        decoding="async"
        className="pointer-events-none absolute inset-0 h-full w-full object-cover opacity-25"
      />
      <div
        className="pointer-events-none absolute inset-0 bg-gradient-to-r from-agri-forest via-agri-forest/90 to-agri-forest/80"
        aria-hidden="true"
      />

      <div className="agri-container relative z-10">
        <div className="mx-auto max-w-3xl rounded-2xl border border-white/15 bg-agri-forest/65 p-8 text-center backdrop-blur-md sm:p-12">
          <p className="text-xs font-semibold uppercase tracking-[0.14em] text-agri-lime">
            Start With AgriRent
          </p>
          <h2 className="mt-4 font-display text-3xl font-extrabold leading-[1.12] tracking-tight text-white sm:text-5xl">
            Make Every Farming Decision Count.
          </h2>
          <p className="mx-auto mt-5 max-w-2xl text-base leading-relaxed text-white/80 sm:text-lg">
            Discover agricultural equipment, connect with trusted owners and
            experience a smarter way to manage equipment rentals.
          </p>

          <div className="mt-9 flex flex-wrap items-center justify-center gap-4">
            <Button
              variant="accent"
              size="lg"
              onClick={() => navigate("/equipment")}
            >
              Explore Equipment
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Button>
            <Button
              variant="outlineLight"
              size="lg"
              onClick={() => navigate("/register")}
            >
              Join AgriRent
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Button>
          </div>
        </div>
      </div>
    </section>
  );
};
