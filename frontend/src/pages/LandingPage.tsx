import React, { useEffect } from "react";
import { useLocation } from "react-router-dom";
import { Navbar } from "@/components/landing/Navbar";
import { HeroSection } from "@/components/landing/HeroSection";
import { EquipmentSearch } from "@/components/landing/EquipmentSearch";
import { CategorySection } from "@/components/landing/CategorySection";
import { FeaturedEquipment } from "@/components/landing/FeaturedEquipment";
import { IntelligenceSection } from "@/components/landing/IntelligenceSection";
import { HowItWorks } from "@/components/landing/HowItWorks";
import { FarmerBenefits } from "@/components/landing/FarmerBenefits";
import { OwnerBenefits } from "@/components/landing/OwnerBenefits";
import { TrustSection } from "@/components/landing/TrustSection";
import { Testimonials } from "@/components/landing/Testimonials";
import { FAQSection } from "@/components/landing/FAQSection";
import { FinalCTA } from "@/components/landing/FinalCTA";
import { Footer } from "@/components/landing/Footer";

// Render the main AgriRent marketing landing page with hash-scroll support.
export const LandingPage: React.FC = () => {
  const location = useLocation();

  useEffect(() => {
    if (!location.hash) return;
    const id = location.hash.slice(1);
    const el = document.getElementById(id);
    if (el) {
      el.scrollIntoView({ behavior: "smooth" });
    }
  }, [location.hash]);

  return (
    <div className="min-h-screen bg-agri-ivory text-agri-ink antialiased overflow-x-clip">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded-md focus:bg-agri-forest focus:px-4 focus:py-2 focus:text-sm focus:font-semibold focus:text-white"
      >
        Skip to main content
      </a>

      <Navbar />

      <main id="main-content">
        <HeroSection />
        <EquipmentSearch />
        <CategorySection />
        <FeaturedEquipment />
        <IntelligenceSection />
        <HowItWorks />
        <FarmerBenefits />
        <OwnerBenefits />
        <TrustSection />
        <Testimonials />
        <FAQSection />
        <FinalCTA />
      </main>

      <Footer />
    </div>
  );
};

export default LandingPage;
