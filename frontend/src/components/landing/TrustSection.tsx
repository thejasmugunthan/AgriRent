import React from "react";
import { CalendarRange, Lock, ReceiptText, ShieldCheck } from "lucide-react";
import { SectionHeading } from "@/components/ui/SectionHeading";
import { useScrollReveal } from "@/hooks/useScrollReveal";

const TRUST_PILLARS = [
  {
    icon: ShieldCheck,
    title: "Verified Equipment Owners",
    description:
      "Owner document and machinery verification workflows help farmers evaluate listings with confidence before sending a booking request.",
  },
  {
    icon: ReceiptText,
    title: "Transparent Rental Pricing",
    description:
      "Rental totals are calculated directly from owner-set daily rates, duration, deposits, and itemized booking charges with no hidden markups.",
  },
  {
    icon: Lock,
    title: "Secure Payment Processing",
    description:
      "Order creation, server-side payment verification, and idempotent transaction tracking protect every confirmed rental payment.",
  },
  {
    icon: CalendarRange,
    title: "Booking Management",
    description:
      "Structured booking requests, conflict-checked availability calendars, and clear status history keep both farmers and owners aligned.",
  },
] as const;

export const TrustSection: React.FC = () => {
  const { ref, isVisible } = useScrollReveal<HTMLElement>();

  return (
    <section
      id="trust"
      ref={ref}
      data-visible={isVisible}
      className="reveal-section bg-white py-16 lg:py-24"
    >
      <div className="agri-container">
        <SectionHeading
          eyebrow="Trust & Transparency"
          title="Built Around Trust. Designed for Agriculture."
          description="Practical safeguards built directly into the rental, pricing, and verification workflow."
        />

        <div className="mt-12 grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-4">
          {TRUST_PILLARS.map(({ icon: Icon, title, description }) => (
            <div
              key={title}
              className="flex flex-col rounded-lg border border-agri-border bg-agri-ivory p-6 transition-colors hover:border-agri-border-strong"
            >
              <div className="inline-flex h-11 w-11 items-center justify-center rounded-md border border-agri-border bg-white text-agri-forest">
                <Icon className="h-5 w-5" aria-hidden="true" />
              </div>
              <h3 className="mt-5 font-display text-lg font-bold text-agri-ink">
                {title}
              </h3>
              <p className="mt-2.5 text-sm leading-relaxed text-agri-muted">
                {description}
              </p>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
};
