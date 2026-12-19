import React from "react";
import { Link } from "react-router-dom";
import { Globe, Mail, PhoneCall } from "lucide-react";
import { BrandLogo } from "@/components/ui/BrandLogo";

const FOOTER_COLUMNS = [
  {
    heading: "EXPLORE",
    links: [
      { label: "Equipment", to: "/equipment" },
      { label: "Categories", to: "/#categories" },
      { label: "How It Works", to: "/#how-it-works" },
    ],
  },
  {
    heading: "PLATFORM",
    links: [
      { label: "Intelligent Farming", to: "/intelligent-search" },
      { label: "List Equipment", to: "/register?role=owner" },
      { label: "About Us", to: "/about" },
    ],
  },
  {
    heading: "SUPPORT",
    links: [
      { label: "Contact", to: "/contact" },
      { label: "FAQs", to: "/#faq" },
      { label: "Help Center", to: "/support" },
    ],
  },
  {
    heading: "LEGAL",
    links: [
      { label: "Privacy Policy", to: "/privacy" },
      { label: "Terms and Conditions", to: "/terms" },
    ],
  },
] as const;

// Render the site footer with navigation links and contact details.
export const Footer: React.FC = () => {
  return (
    <footer className="border-t border-white/10 bg-[#0d2b1e] text-white">
      <div className="agri-container py-14 lg:py-16">
        <div className="grid grid-cols-1 gap-10 lg:grid-cols-12">
          {/* Brand Column */}
          <div className="lg:col-span-4">
            <Link
              to="/"
              aria-label="AgriRent Home"
              className="inline-flex rounded focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-agri-lime"
            >
              <BrandLogo variant="light" />
            </Link>
            <p className="mt-4 max-w-xs text-sm leading-relaxed text-white/75">
              Intelligent Equipment Access for Modern Agriculture.
            </p>

            <div className="mt-6 flex items-center gap-3">
              <Link
                to="/contact"
                aria-label="Contact AgriRent via email"
                className="inline-flex h-9 w-9 items-center justify-center rounded-md border border-white/15 bg-white/5 text-white/80 transition-colors hover:border-agri-lime hover:text-agri-lime"
              >
                <Mail className="h-4 w-4" aria-hidden="true" />
              </Link>
              <Link
                to="/support"
                aria-label="AgriRent Help Center"
                className="inline-flex h-9 w-9 items-center justify-center rounded-md border border-white/15 bg-white/5 text-white/80 transition-colors hover:border-agri-lime hover:text-agri-lime"
              >
                <PhoneCall className="h-4 w-4" aria-hidden="true" />
              </Link>
              <Link
                to="/about"
                aria-label="About AgriRent Regional Coverage"
                className="inline-flex h-9 w-9 items-center justify-center rounded-md border border-white/15 bg-white/5 text-white/80 transition-colors hover:border-agri-lime hover:text-agri-lime"
              >
                <Globe className="h-4 w-4" aria-hidden="true" />
              </Link>
            </div>
          </div>

          {/* Navigation Columns */}
          <div className="grid grid-cols-2 gap-8 sm:grid-cols-4 lg:col-span-8">
            {FOOTER_COLUMNS.map((col) => (
              <div key={col.heading}>
                <h3 className="text-xs font-semibold uppercase tracking-[0.12em] text-agri-lime">
                  {col.heading}
                </h3>
                <ul className="mt-4 space-y-2.5">
                  {col.links.map((item) => (
                    <li key={item.label}>
                      <Link
                        to={item.to}
                        className="text-sm text-white/75 transition-colors hover:text-white focus-visible:outline-none focus-visible:underline"
                      >
                        {item.label}
                      </Link>
                    </li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
        </div>

        <div className="mt-12 flex flex-col items-start justify-between gap-4 border-t border-white/10 pt-8 text-xs text-white/60 sm:flex-row sm:items-center">
          <p>&copy; {new Date().getFullYear()} AgriRent. All rights reserved.</p>
          <p>
            Agricultural equipment rental marketplace &amp; intelligent operation
            guidance.
          </p>
        </div>
      </div>
    </footer>
  );
};
