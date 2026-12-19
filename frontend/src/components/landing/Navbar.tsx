import React, { useEffect, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { Menu, X } from "lucide-react";
import { BrandLogo } from "@/components/ui/BrandLogo";
import { Button } from "@/components/ui/Button";
import { useAuth } from "@/hooks/useAuth";

const NAV_LINKS = [
  { label: "Home", to: "/" },
  { label: "Explore Equipment", to: "/equipment" },
  { label: "How It Works", to: "/#how-it-works" },
  { label: "Intelligent Farming", to: "/#intelligence" },
  { label: "About Us", to: "/about" },
] as const;

// Render the public landing page header with adaptive navigation and auth actions.
export const Navbar: React.FC = () => {
  const [scrolled, setScrolled] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const navigate = useNavigate();
  const location = useLocation();
  const { user, isOwner } = useAuth();

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 12);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  useEffect(() => {
    setMobileOpen(false);
  }, [location.pathname, location.hash]);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") setMobileOpen(false);
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  const handleNavClick = (to: string) => {
    setMobileOpen(false);
    if (to.startsWith("/#")) {
      const id = to.slice(2);
      if (location.pathname === "/") {
        document.getElementById(id)?.scrollIntoView({ behavior: "smooth" });
      } else {
        navigate(to);
      }
      return;
    }
    navigate(to);
  };

  const dashboardRoute = isOwner ? "/owner-dashboard" : "/renter-dashboard";

  return (
    <header
      className={`sticky top-0 z-50 border-b transition-all duration-200 ${
        scrolled
          ? "border-agri-border bg-agri-ivory/90 backdrop-blur-md shadow-subtle"
          : "border-agri-border/80 bg-agri-ivory/95 backdrop-blur-sm"
      }`}
    >
      <div className="agri-container flex h-[72px] items-center justify-between gap-4">
        <Link
          to="/"
          aria-label="AgriRent Home"
          className="rounded-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-agri-forest"
        >
          <BrandLogo variant="dark" />
        </Link>

        <nav
          className="hidden items-center gap-7 lg:flex"
          aria-label="Primary navigation"
        >
          {NAV_LINKS.map((item) => {
            const isActive =
              item.to === "/"
                ? location.pathname === "/" && !location.hash
                : location.pathname === item.to;
            return (
              <button
                key={item.label}
                type="button"
                onClick={() => handleNavClick(item.to)}
                className={`text-sm font-medium transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-agri-forest rounded px-1 py-1 ${
                  isActive
                    ? "text-agri-forest font-semibold"
                    : "text-agri-muted hover:text-agri-forest"
                }`}
              >
                {item.label}
              </button>
            );
          })}
        </nav>

        <div className="hidden items-center gap-3 lg:flex">
          {user ? (
            <Button
              size="sm"
              onClick={() => navigate(dashboardRoute)}
            >
              Go to Dashboard
            </Button>
          ) : (
            <>
              <Button
                variant="ghost"
                size="sm"
                onClick={() => navigate("/login")}
              >
                Sign In
              </Button>
              <Button
                variant="primary"
                size="sm"
                onClick={() => navigate("/register")}
              >
                Get Started
              </Button>
            </>
          )}
        </div>

        <button
          type="button"
          className="inline-flex h-10 w-10 items-center justify-center rounded-md border border-agri-border bg-white text-agri-ink transition-colors hover:bg-agri-ivory-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-agri-forest lg:hidden"
          onClick={() => setMobileOpen((prev) => !prev)}
          aria-expanded={mobileOpen}
          aria-controls="mobile-navigation"
          aria-label={mobileOpen ? "Close navigation menu" : "Open navigation menu"}
        >
          {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
        </button>
      </div>

      {mobileOpen ? (
        <div
          id="mobile-navigation"
          className="border-t border-agri-border bg-agri-ivory px-4 pb-6 pt-4 lg:hidden"
        >
          <nav className="flex flex-col gap-1" aria-label="Mobile navigation">
            {NAV_LINKS.map((item) => (
              <button
                key={item.label}
                type="button"
                onClick={() => handleNavClick(item.to)}
                className="w-full rounded-md px-3 py-2.5 text-left text-base font-medium text-agri-ink transition-colors hover:bg-agri-ivory-muted hover:text-agri-forest"
              >
                {item.label}
              </button>
            ))}
          </nav>
          <div className="mt-4 flex flex-col gap-2.5 border-t border-agri-border pt-4">
            {user ? (
              <Button
                className="w-full"
                onClick={() => navigate(dashboardRoute)}
              >
                Go to Dashboard
              </Button>
            ) : (
              <>
                <Button
                  variant="secondary"
                  className="w-full"
                  onClick={() => navigate("/login")}
                >
                  Sign In
                </Button>
                <Button
                  variant="primary"
                  className="w-full"
                  onClick={() => navigate("/register")}
                >
                  Get Started
                </Button>
              </>
            )}
          </div>
        </div>
      ) : null}
    </header>
  );
};
