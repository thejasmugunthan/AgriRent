import React from "react";
import { useNavigate } from "react-router-dom";
import {
  ArrowRight,
  CheckCircle2,
  Compass,
  Sparkles,
  Tractor,
} from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { landingMedia } from "@/assets/landing";
import { useAuth } from "@/hooks/useAuth";

const HERO_BENEFITS = [
  "Easy Equipment Discovery",
  "Transparent Rental Pricing",
  "Intelligent Recommendations",
] as const;

const FIELD_OPERATIONS_BAND = [
  "Primary Tillage",
  "Wetland Puddling",
  "Precision Seeding",
  "Crop Protection",
  "Combine Harvesting",
  "Irrigation Delivery",
] as const;

// Render the landing page hero section with role-aware listing CTA.
export const HeroSection: React.FC = () => {
  const navigate = useNavigate();
  const { isOwner } = useAuth();

  const handleListEquipment = () => {
    if (isOwner) {
      navigate("/add-machine");
    } else {
      navigate("/register?role=owner");
    }
  };

  return (
    <section
      id="hero"
      className="agri-topo-ivory relative overflow-hidden border-b border-agri-border bg-agri-ivory pb-16 pt-10 lg:flex lg:min-h-[84vh] lg:flex-col lg:justify-center lg:pb-24 lg:pt-14"
    >
      <div className="agri-container">
        <div className="grid items-center gap-10 lg:grid-cols-12 lg:gap-12">
          {/* Left Column */}
          <div className="animate-hero-in lg:col-span-6">
            <div className="mb-6 flex flex-wrap items-center gap-3">
              <Badge variant="lime">
                THE SMARTER WAY TO ACCESS FARM EQUIPMENT
              </Badge>
              <span className="hidden items-center gap-1.5 text-xs font-medium text-agri-muted sm:inline-flex">
                <Compass className="h-3.5 w-3.5 text-agri-olive" aria-hidden="true" />
                KA &bull; TN &bull; KL Regional Context
              </span>
            </div>

            <h1 className="font-display text-4xl font-extrabold leading-[1.06] tracking-tight text-agri-ink sm:text-5xl lg:text-[3.7rem]">
              The Right Equipment.
              <br />
              The Right Time.
              <br />
              <span className="relative inline-block text-agri-forest">
                Better Farming.
                <span
                  aria-hidden="true"
                  className="absolute -bottom-1 left-0 h-2 w-full bg-agri-lime/60 -z-10"
                />
              </span>
            </h1>

            <p className="mt-7 max-w-xl text-base leading-relaxed text-agri-muted sm:text-lg">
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

          {/* Right Column: Editorial Photo Frame + Precision Floating Interfaces */}
          <div
            className="animate-hero-in relative lg:col-span-6"
            style={{ animationDelay: "90ms" }}
          >
            {/* Architectural offset accent frame */}
            <div
              aria-hidden="true"
              className="pointer-events-none absolute -bottom-3 -right-3 hidden h-full w-full rounded-xl border border-agri-olive/35 bg-agri-lime/25 lg:block"
            />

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
                className="pointer-events-none absolute inset-0 bg-gradient-to-t from-agri-forest/60 via-transparent to-agri-forest/15"
                aria-hidden="true"
              />

              {/* Floating Card 1: Equipment Availability */}
              <div className="absolute left-4 top-4 max-w-[235px] rounded-lg border border-white/60 bg-white/95 p-3.5 shadow-elevated backdrop-blur-md sm:left-5 sm:top-5">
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

              {/* Subtle Top-Right Operation Tag */}
              <div className="absolute right-4 top-4 hidden rounded-md border border-white/25 bg-agri-forest/80 px-3 py-1.5 text-[11px] font-semibold tracking-wider text-agri-lime backdrop-blur-md sm:block">
                PRIMARY TILLAGE &bull; READY
              </div>

              {/* Floating Card 2: AgriRent Intelligence */}
              <div className="border-t border-white/15 bg-agri-forest/95 p-4 text-white backdrop-blur-md sm:absolute sm:bottom-5 sm:right-5 sm:max-w-[300px] sm:rounded-lg sm:border sm:border-white/20 sm:shadow-elevated">
                <div className="flex items-center justify-between gap-2">
                  <span className="inline-flex items-center gap-2 text-[11px] font-semibold uppercase tracking-wider text-agri-lime">
                    <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
                    <span>AgriRent Intelligence</span>
                  </span>
                  <span className="text-[10px] font-semibold uppercase tracking-wider text-white/60">
                    Rule Engine
                  </span>
                </div>
                <p className="mt-1.5 text-sm font-medium leading-snug text-white">
                  Find equipment for your farming operation.
                </p>
                <div className="mt-2.5 flex items-center justify-between border-t border-white/10 pt-2.5">
                  <span className="text-[11px] text-white/65">
                    Crop &rarr; Operation &rarr; Match
                  </span>
                  <button
                    type="button"
                    onClick={() => navigate("/intelligent-search")}
                    className="inline-flex items-center gap-1 text-xs font-semibold text-agri-lime transition-colors hover:text-white focus-visible:outline-none focus-visible:underline"
                  >
                    Try search
                    <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                  </button>
                </div>
              </div>
            </div>
          </div>
        </div>

        {/* Clean Agricultural Operations Band */}
        <div className="mt-12 hidden flex-wrap items-center justify-between gap-3 border-t border-agri-border pt-6 lg:flex">
          <span className="text-[11px] font-semibold uppercase tracking-[0.14em] text-agri-secondary">
            Supported Field Operations
          </span>
          <div className="flex flex-wrap items-center gap-6">
            {FIELD_OPERATIONS_BAND.map((op, index) => (
              <span
                key={op}
                className="flex items-center gap-2 text-xs font-medium text-agri-muted"
              >
                <span className="font-display font-bold text-agri-olive">
                  0{index + 1}
                </span>
                <span>{op}</span>
              </span>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
};
