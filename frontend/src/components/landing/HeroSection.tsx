import React from "react";
import { useNavigate } from "react-router-dom";
import { ArrowRight, CheckCircle2, Sparkles, Tractor } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { landingMedia } from "@/assets/landing";
import { getCurrentUser } from "@/utils/auth";

const HERO_BENEFITS = [
  "Easy Equipment Discovery",
  "Transparent Rental Pricing",
  "Intelligent Recommendations",
] as const;

export const HeroSection: React.FC = () => {
  const navigate = useNavigate();
  const user = getCurrentUser();

  const handleListEquipment = () => {
    if (user?.role === "owner") {
      navigate("/add-machine");
    } else {
      navigate("/register?role=owner");
    }
  };

  return (
    <section
      id="hero"
      className="relative overflow-hidden border-b border-agri-border bg-agri-ivory pb-16 pt-10 lg:flex lg:min-h-[80vh] lg:items-center lg:pb-24 lg:pt-14"
    >
      <div className="agri-container">
        <div className="grid items-center gap-10 lg:grid-cols-12 lg:gap-12">
          {/* Left Column */}
          <div className="animate-hero-in lg:col-span-6">
            <Badge variant="lime" className="mb-6">
              THE SMARTER WAY TO ACCESS FARM EQUIPMENT
            </Badge>

            <h1 className="font-display text-4xl font-extrabold leading-[1.08] tracking-tight text-agri-ink sm:text-5xl lg:text-[3.5rem]">
              The Right Equipment.
              <br />
              The Right Time.
              <br />
              <span className="text-agri-forest">Better Farming.</span>
            </h1>

            <p className="mt-6 max-w-xl text-base leading-relaxed text-agri-muted sm:text-lg">
              Access reliable agricultural machinery, connect with equipment
              owners and make informed rental decisions through one intelligent
              platform.
            </p>

            <div className="mt-8 flex flex-wrap items-center gap-3.5">
              <Button
                size="lg"
                variant="primary"
                onClick={() => navigate("/equipment")}
              >
                Explore Equipment
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Button>
              <Button
                size="lg"
                variant="secondary"
                onClick={handleListEquipment}
              >
                List Your Equipment
              </Button>
            </div>

            <ul className="mt-9 grid grid-cols-1 gap-3 border-t border-agri-border pt-6 sm:grid-cols-3">
              {HERO_BENEFITS.map((benefit) => (
                <li
                  key={benefit}
                  className="flex items-center gap-2 text-sm font-medium text-agri-ink"
                >
                  <CheckCircle2
                    className="h-4 w-4 shrink-0 text-agri-secondary"
                    aria-hidden="true"
                  />
                  <span>{benefit}</span>
                </li>
              ))}
            </ul>
          </div>

          {/* Right Column: Editorial Photography + Integrated Interface Cards */}
          <div
            className="animate-hero-in relative lg:col-span-6"
            style={{ animationDelay: "90ms" }}
          >
            <div className="relative overflow-hidden rounded-xl border border-agri-border-strong bg-agri-forest shadow-elevated">
              <div className="aspect-[16/11] w-full sm:aspect-[4/3]">
                <img
                  src={landingMedia.heroMachinery}
                  alt="Modern green agricultural tractor with cultivator operating across a terraced green farm field at morning light"
                  fetchPriority="high"
                  decoding="async"
                  className="h-full w-full object-cover object-center"
                />
              </div>
              <div
                className="pointer-events-none absolute inset-0 bg-gradient-to-t from-agri-forest/55 via-transparent to-agri-forest/10"
                aria-hidden="true"
              />

              {/* Floating Card 1: Equipment Availability */}
              <div className="absolute left-4 top-4 max-w-[230px] rounded-lg border border-white/25 bg-white/95 p-3.5 shadow-card backdrop-blur-sm sm:left-5 sm:top-5">
                <div className="flex items-center gap-2 text-[11px] font-semibold uppercase tracking-wider text-agri-secondary">
                  <Tractor className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Equipment Availability</span>
                </div>
                <p className="mt-1.5 font-display text-sm font-bold text-agri-ink">
                  Tractor
                </p>
                <p className="mt-0.5 flex items-center gap-1.5 text-xs font-medium text-emerald-800">
                  <span
                    className="h-2 w-2 rounded-full bg-emerald-600"
                    aria-hidden="true"
                  />
                  Available for rental.
                </p>
              </div>

              {/* Floating Card 2: AgriRent Intelligence */}
              <div className="mt-3 border-t border-white/15 bg-agri-forest/95 p-4 text-white backdrop-blur-md sm:absolute sm:bottom-5 sm:right-5 sm:mt-0 sm:max-w-[285px] sm:rounded-lg sm:border sm:border-white/20">
                <div className="flex items-center gap-2 text-[11px] font-semibold uppercase tracking-wider text-agri-lime">
                  <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>AgriRent Intelligence</span>
                </div>
                <p className="mt-1.5 text-sm font-medium leading-snug text-white">
                  Find equipment for your farming operation.
                </p>
                <button
                  type="button"
                  onClick={() => navigate("/intelligent-search")}
                  className="mt-2.5 inline-flex items-center gap-1.5 text-xs font-semibold text-agri-lime transition-colors hover:text-white focus-visible:outline-none focus-visible:underline"
                >
                  Describe your crop &amp; field
                  <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                </button>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
};
