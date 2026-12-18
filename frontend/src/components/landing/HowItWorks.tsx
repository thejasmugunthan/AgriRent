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

export const HowItWorks: React.FC = () => {
  const { ref, isVisible } = useScrollReveal<HTMLElement>();

  return (
    <section
      id="how-it-works"
      ref={ref}
      data-visible={isVisible}
      className="reveal-section py-16 lg:py-24"
    >
      <div className="agri-container">
        <SectionHeading
          eyebrow="How AgriRent Works"
          title="From Discovery to Your Next Farming Operation."
          description="A clear, structured workflow from identifying the right machine to completing field work."
        />

        <div className="relative mt-14">
          {/* Thin horizontal connecting line on desktop */}
          <div
            className="pointer-events-none absolute left-8 right-8 top-7 hidden h-px bg-agri-border-strong lg:block"
            aria-hidden="true"
          />

          <div className="grid grid-cols-1 gap-8 md:grid-cols-2 lg:grid-cols-4 lg:gap-6">
            {PROCESS_STEPS.map(({ number, label, description, icon: Icon }, idx) => (
              <div
                key={number}
                className="relative flex gap-4 lg:flex-col lg:gap-0"
              >
                {/* Vertical connector on mobile */}
                {idx < PROCESS_STEPS.length - 1 ? (
                  <div
                    className="absolute bottom-[-2rem] left-7 top-14 w-px bg-agri-border-strong lg:hidden"
                    aria-hidden="true"
                  />
                ) : null}

                <div className="relative z-10 flex h-14 w-14 shrink-0 items-center justify-center rounded-lg border border-agri-border-strong bg-white text-agri-forest shadow-subtle">
                  <Icon className="h-5 w-5" aria-hidden="true" />
                </div>

                <div className="lg:mt-6 lg:pr-3">
                  <p className="font-display text-xs font-extrabold tracking-[0.14em] text-agri-secondary">
                    {number} &ndash; {label}
                  </p>
                  <p className="mt-2.5 text-sm leading-relaxed text-agri-muted sm:text-base">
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
