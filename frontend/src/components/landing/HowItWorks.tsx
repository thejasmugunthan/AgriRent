import React from "react";
import { CalendarCheck, CheckCircle, Compass, GitCompare } from "lucide-react";
import { SectionHeading } from "@/components/ui/SectionHeading";
import { useScrollReveal } from "@/hooks/useScrollReveal";

const PROCESS_STEPS = [
  {
    number: "01",
    label: "DISCOVER",
    description:
      "Find equipment based on location, category and farming requirements.",
    icon: Compass,
  },
  {
    number: "02",
    label: "COMPARE",
    description: "Explore machinery, availability and rental pricing.",
    icon: GitCompare,
  },
  {
    number: "03",
    label: "BOOK",
    description: "Choose rental dates and request a booking.",
    icon: CalendarCheck,
  },
  {
    number: "04",
    label: "FARM",
    description: "Complete payment, receive confirmation and use the equipment.",
    icon: CheckCircle,
  },
] as const;

// Render the four-step rental workflow overview section.
export const HowItWorks: React.FC = () => {
  const { ref, isVisible } = useScrollReveal<HTMLElement>();

  return (
    <section
      id="how-it-works"
      ref={ref}
      data-visible={isVisible}
      className="reveal-section agri-topo-ivory py-16 lg:py-24"
    >
      <div className="agri-container">
        <SectionHeading
          eyebrow="How AgriRent Works"
          title="From Discovery to Your Next Farming Operation."
          description="A clear, structured workflow from identifying the right machine to completing field work."
        />

        <div className="relative mt-14">
          {/* Sleek gradient connecting rail on desktop */}
          <div
            className="pointer-events-none absolute left-10 right-10 top-10 hidden h-[2px] bg-gradient-to-r from-agri-lime via-agri-olive to-agri-forest lg:block"
            aria-hidden="true"
          />

          <div className="grid grid-cols-1 gap-6 md:grid-cols-2 lg:grid-cols-4">
            {PROCESS_STEPS.map(({ number, label, description, icon: Icon }, idx) => (
              <div
                key={number}
                className="relative flex gap-4 rounded-xl border border-agri-border bg-white p-6 shadow-subtle transition-all duration-200 hover:-translate-y-0.5 hover:border-agri-border-strong hover:shadow-card lg:flex-col lg:gap-0"
              >
                {idx < PROCESS_STEPS.length - 1 ? (
                  <div
                    className="absolute bottom-[-1.5rem] left-12 top-16 w-px bg-agri-border-strong lg:hidden"
                    aria-hidden="true"
                  />
                ) : null}

                <div className="relative z-10 flex items-center justify-between gap-4">
                  <div className="inline-flex h-12 w-12 shrink-0 items-center justify-center rounded-lg border border-agri-forest/15 bg-agri-ivory text-agri-forest">
                    <Icon className="h-5 w-5" aria-hidden="true" />
                  </div>
                  <span className="hidden font-display text-2xl font-extrabold text-agri-border-strong lg:inline">
                    {number}
                  </span>
                </div>

                <div className="lg:mt-6">
                  <p className="font-display text-xs font-extrabold tracking-[0.14em] text-agri-secondary">
                    {number} &ndash; {label}
                  </p>
                  <p className="mt-2.5 text-sm leading-relaxed text-agri-muted">
                    {description}
                  </p>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
};
