import React from "react";
import { useNavigate } from "react-router-dom";
import { ArrowRight, Mail, MapPin, ShieldCheck } from "lucide-react";
import { Navbar } from "@/components/landing/Navbar";
import { Footer } from "@/components/landing/Footer";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";

interface InfoShellProps {
  eyebrow: string;
  title: string;
  subtitle: string;
  children: React.ReactNode;
}

// Render a shared layout shell for static informational and legal pages.
const InfoShell: React.FC<InfoShellProps> = ({
  eyebrow,
  title,
  subtitle,
  children,
}) => (
  <div className="min-h-screen bg-agri-ivory text-agri-ink">
    <Navbar />
    <main className="agri-container py-14 lg:py-20">
      <div className="mx-auto max-w-3xl">
        <Badge variant="lime">{eyebrow}</Badge>
        <h1 className="mt-4 font-display text-3xl font-extrabold tracking-tight text-agri-ink sm:text-4xl">
          {title}
        </h1>
        <p className="mt-3 text-base leading-relaxed text-agri-muted sm:text-lg">
          {subtitle}
        </p>
        <div className="mt-10 space-y-6 rounded-xl border border-agri-border bg-white p-7 sm:p-9">
          {children}
        </div>
      </div>
    </main>
    <Footer />
  </div>
);

// Render the About AgriRent informational page.
export const AboutPage: React.FC = () => {
  const navigate = useNavigate();
  return (
    <InfoShell
      eyebrow="About AgriRent"
      title="Practical Equipment Access for Modern Agriculture."
      subtitle="AgriRent connects farmers seeking timely machinery with verified equipment owners, paired with operation-aware agricultural guidance."
    >
      <p className="text-sm leading-relaxed text-agri-ink sm:text-base">
        High-capital farm machinery often sits idle between crop seasons while
        nearby farmers wait for tractors, rotavators, transplanters, or
        harvesters during narrow sowing and harvesting windows. AgriRent
        streamlines equipment discovery, availability checks, transparent pricing,
        and booking management in one platform.
      </p>
      <p className="text-sm leading-relaxed text-agri-muted sm:text-base">
        Our agricultural context engine is structured around regional crop
        operations across Karnataka, Tamil Nadu, and Kerala—matching real crop
        workflows to suitable equipment categories rather than relying on
        opaque price guesses.
      </p>
      <div className="flex flex-wrap gap-3 pt-2">
        <Button onClick={() => navigate("/equipment")}>
          Explore Equipment <ArrowRight className="h-4 w-4" aria-hidden="true" />
        </Button>
        <Button variant="secondary" onClick={() => navigate("/register?role=owner")}>
          List Your Equipment
        </Button>
      </div>
    </InfoShell>
  );
};

// Render the Contact AgriRent details page.
export const ContactPage: React.FC = () => (
  <InfoShell
    eyebrow="Contact"
    title="Get in Touch With the AgriRent Team."
    subtitle="Questions about equipment onboarding, bookings, or platform partnerships."
  >
    <div className="grid gap-6 sm:grid-cols-2">
      <div className="rounded-lg border border-agri-border bg-agri-ivory p-5">
        <Mail className="h-5 w-5 text-agri-forest" aria-hidden="true" />
        <h2 className="mt-3 font-display text-base font-bold text-agri-ink">
          Support &amp; Onboarding
        </h2>
        <p className="mt-1 text-sm text-agri-muted">support@agrirent.in</p>
      </div>
      <div className="rounded-lg border border-agri-border bg-agri-ivory p-5">
        <MapPin className="h-5 w-5 text-agri-forest" aria-hidden="true" />
        <h2 className="mt-3 font-display text-base font-bold text-agri-ink">
          Regional Focus
        </h2>
        <p className="mt-1 text-sm text-agri-muted">
          Karnataka, Tamil Nadu &amp; Kerala
        </p>
      </div>
    </div>
  </InfoShell>
);

// Render the Help Center and support guidance page.
export const SupportPage: React.FC = () => {
  const navigate = useNavigate();
  return (
    <InfoShell
      eyebrow="Help Center"
      title="Support for Farmers and Equipment Owners."
      subtitle="Guidance on bookings, availability blocks, verification documents, and disputes."
    >
      <ul className="space-y-4 text-sm leading-relaxed text-agri-ink sm:text-base">
        <li className="flex items-start gap-3">
          <ShieldCheck className="mt-0.5 h-5 w-5 shrink-0 text-agri-forest" aria-hidden="true" />
          <span>
            <strong>Booking &amp; Availability Issues:</strong> Check your active
            requests in My Rentals or reach out through in-app conversation
            threads once signed in.
          </span>
        </li>
        <li className="flex items-start gap-3">
          <ShieldCheck className="mt-0.5 h-5 w-5 shrink-0 text-agri-forest" aria-hidden="true" />
          <span>
            <strong>Owner Verification:</strong> Upload ownership and identity
            documents from your Owner Dashboard to activate verified badges.
          </span>
        </li>
      </ul>
      <Button variant="secondary" onClick={() => navigate("/chat")}>
        Open Support Chat
      </Button>
    </InfoShell>
  );
};

// Render the platform Terms and Conditions page.
export const TermsPage: React.FC = () => (
  <InfoShell
    eyebrow="Legal"
    title="Terms and Conditions"
    subtitle="Platform rules governing equipment listings, rental bookings, pricing transparency, and cancellations."
  >
    <p className="text-sm leading-relaxed text-agri-muted sm:text-base">
      Equipment owners define daily rental rates, security deposits, and
      availability schedules for their listed machinery. Confirmed bookings are
      subject to availability checks and agreed pickup or delivery terms between
      the farmer and owner.
    </p>
  </InfoShell>
);

// Render the platform Privacy Policy page.
export const PrivacyPage: React.FC = () => (
  <InfoShell
    eyebrow="Legal"
    title="Privacy Policy"
    subtitle="How AgriRent protects account, location, payment, and communication records."
  >
    <p className="text-sm leading-relaxed text-agri-muted sm:text-base">
      Account credentials, address coordinates, owner verification documents, and
      booking payment records are stored securely for marketplace fulfillment,
      fraud prevention, and support resolution.
    </p>
  </InfoShell>
);
