import React from "react";
import {
  Accordion,
  AccordionContent,
  AccordionItem,
  AccordionTrigger,
} from "@/components/ui/Accordion";
import { SectionHeading } from "@/components/ui/SectionHeading";
import { useScrollReveal } from "@/hooks/useScrollReveal";

const FAQ_ITEMS = [
  {
    id: "rent-equipment",
    question: "How can I rent agricultural equipment?",
    answer:
      "Browse equipment by category, location, or rental dates—or describe your crop task in Intelligent Search. Compare available machines, submit a booking request for your dates, and complete payment once the owner confirms.",
  },
  {
    id: "list-machinery",
    question: "How can I list my machinery?",
    answer:
      "Create an Equipment Owner account, complete owner verification documents, and add your machinery with specifications, location, photos, daily rental rate, and availability blocks.",
  },
  {
    id: "rental-pricing",
    question: "How is rental pricing calculated?",
    answer:
      "Rental totals are calculated transparently from the owner's defined daily rate multiplied by your selected rental days, plus any applicable security deposit, delivery/pickup charges, and taxes shown before checkout.",
  },
  {
    id: "cancel-booking",
    question: "Can I cancel a booking?",
    answer:
      "Yes. Pending and eligible upcoming bookings can be cancelled from your My Rentals dashboard, with status history recorded and applicable refunds processed according to the booking state.",
  },
  {
    id: "equipment-availability",
    question: "How does equipment availability work?",
    answer:
      "Each machine tracks confirmed bookings alongside owner maintenance and availability blocks so overlapping confirmed rentals are prevented and farmers only book dates that are genuinely open.",
  },
  {
    id: "agrirent-intelligence",
    question: "How does AgriRent Intelligence work?",
    answer:
      "AgriRent Intelligence maps your crop and farming operation to suitable equipment categories using structured agricultural mappings, then checks nearby availability, pricing, and weather considerations with clear explanations for every recommendation.",
  },
] as const;

// Render the landing FAQ accordion section for farmers and owners.
export const FAQSection: React.FC = () => {
  const { ref, isVisible } = useScrollReveal<HTMLElement>();

  return (
    <section
      id="faq"
      ref={ref}
      data-visible={isVisible}
      className="reveal-section bg-white py-16 lg:py-24"
    >
      <div className="agri-container">
        <div className="grid gap-10 lg:grid-cols-12 lg:gap-14">
          <div className="lg:col-span-4">
            <SectionHeading
              eyebrow="Frequently Asked Questions"
              title="Clear Answers Before You Book or List."
              description="Everything farmers and equipment owners need to know about renting, pricing, availability, and intelligent guidance."
            />
          </div>

          <div className="lg:col-span-8">
            <Accordion
              type="single"
              collapsible
              defaultValue={FAQ_ITEMS[0].id}
              className="border-t border-agri-border"
            >
              {FAQ_ITEMS.map((item) => (
                <AccordionItem key={item.id} value={item.id}>
                  <AccordionTrigger>{item.question}</AccordionTrigger>
                  <AccordionContent>{item.answer}</AccordionContent>
                </AccordionItem>
              ))}
            </Accordion>
          </div>
        </div>
      </div>
    </section>
  );
};
