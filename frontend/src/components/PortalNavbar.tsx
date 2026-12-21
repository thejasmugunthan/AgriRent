import React, { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import {
  Calculator,
  CalendarCheck,
  ChartColumn,
  Compass,
  IndianRupee,
  LayoutDashboard,
  LogOut,
  Menu,
  MessageSquare,
  PlusCircle,
  Search,
  Tractor,
  User,
  X,
} from "lucide-react";
import { BrandLogo } from "@/components/ui/BrandLogo";
import { useAuth } from "@/hooks/useAuth";
import { formatUserName } from "@/services/authApi";

interface NavItem {
  label: string;
  path: string;
  icon: React.ReactNode;
}

const OWNER_NAV_ITEMS: NavItem[] = [
  {
    label: "Dashboard",
    path: "/owner-dashboard",
    icon: <LayoutDashboard className="h-4 w-4" />,
  },
  {
    label: "My Equipment",
    path: "/my-machines",
    icon: <Tractor className="h-4 w-4" />,
  },
  {
    label: "Add Equipment",
    path: "/add-machine",
    icon: <PlusCircle className="h-4 w-4" />,
  },
  {
    label: "Earnings",
    path: "/earnings",
    icon: <IndianRupee className="h-4 w-4" />,
  },
  {
    label: "Analytics",
    path: "/analytics",
    icon: <ChartColumn className="h-4 w-4" />,
  },
  {
    label: "Messages",
    path: "/chat",
    icon: <MessageSquare className="h-4 w-4" />,
  },
];

const FARMER_NAV_ITEMS: NavItem[] = [
  {
    label: "Dashboard",
    path: "/renter-dashboard",
    icon: <LayoutDashboard className="h-4 w-4" />,
  },
  {
    label: "Browse Equipment",
    path: "/browse-machines",
    icon: <Search className="h-4 w-4" />,
  },
  {
    label: "My Rentals",
    path: "/my-rentals",
    icon: <CalendarCheck className="h-4 w-4" />,
  },
  {
    label: "Analytics",
    path: "/renter-analytics",
    icon: <ChartColumn className="h-4 w-4" />,
  },
  {
    label: "Cost Estimator",
    path: "/price-predictor",
    icon: <Calculator className="h-4 w-4" />,
  },
  {
    label: "Messages",
    path: "/chat",
    icon: <MessageSquare className="h-4 w-4" />,
  },
];

// Render the top portal navigation bar with mobile drawer toggle and user menu.
export const PortalNavbar: React.FC<{
  role?: "owner" | "farmer" | "renter";
  onToggleSidebar?: () => void;
}> = ({ role, onToggleSidebar }) => {
  const navigate = useNavigate();
  const { user, isOwner, logout } = useAuth();
  const [menuOpen, setMenuOpen] = useState(false);

  const effectiveRole =
    role === "owner" || (role === undefined && isOwner) ? "owner" : "farmer";
  const displayName = formatUserName(user);

  // Sign out and return to the public landing page.
  const handleLogout = async () => {
    setMenuOpen(false);
    await logout();
    navigate("/");
  };

  return (
    <header className="sticky top-0 z-40 border-b border-agri-border bg-white/95 backdrop-blur-sm">
      <div className="flex h-16 items-center justify-between px-4 sm:px-6">
        <div className="flex items-center gap-3">
          {onToggleSidebar ? (
            <button
              type="button"
              onClick={onToggleSidebar}
              aria-label="Toggle navigation sidebar"
              className="inline-flex h-9 w-9 items-center justify-center rounded-md border border-agri-border text-agri-ink hover:bg-agri-ivory lg:hidden"
            >
              <Menu className="h-4 w-4" />
            </button>
          ) : null}
          <Link to="/" className="lg:hidden">
            <BrandLogo variant="dark" />
          </Link>
          <span className="hidden rounded-md bg-agri-ivory px-2.5 py-1 text-xs font-semibold uppercase tracking-wider text-agri-secondary lg:inline-block">
            {effectiveRole === "owner" ? "Owner Portal" : "Farmer Portal"}
          </span>
        </div>

        <div className="flex items-center gap-3">
          <Link
            to="/equipment"
            className="hidden items-center gap-1.5 rounded-md border border-agri-border px-3 py-1.5 text-xs font-medium text-agri-ink transition-colors hover:bg-agri-ivory sm:inline-flex"
          >
            <Compass className="h-3.5 w-3.5 text-agri-secondary" />
            Public Marketplace
          </Link>

          <div className="relative">
            <button
              type="button"
              onClick={() => setMenuOpen((prev) => !prev)}
              className="flex items-center gap-2 rounded-md border border-agri-border bg-agri-ivory px-3 py-1.5 text-sm font-medium text-agri-ink transition-colors hover:border-agri-border-strong"
            >
              <span className="inline-flex h-6 w-6 items-center justify-center rounded-full bg-agri-forest text-xs font-bold text-white">
                {displayName.charAt(0).toUpperCase()}
              </span>
              <span className="hidden max-w-[140px] truncate sm:inline">
                {displayName}
              </span>
            </button>

            {menuOpen ? (
              <>
                <div
                  className="fixed inset-0 z-30"
                  onClick={() => setMenuOpen(false)}
                />
                <div className="absolute right-0 z-40 mt-2 w-52 rounded-lg border border-agri-border bg-white py-1.5 shadow-elevated">
                  <div className="border-b border-agri-border px-3.5 py-2">
                    <p className="truncate text-sm font-semibold text-agri-ink">
                      {displayName}
                    </p>
                    <p className="text-xs capitalize text-agri-muted">
                      {effectiveRole} account
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => {
                      setMenuOpen(false);
                      navigate("/profile");
                    }}
                    className="flex w-full items-center gap-2 px-3.5 py-2 text-left text-sm text-agri-ink hover:bg-agri-ivory"
                  >
                    <User className="h-4 w-4 text-agri-muted" />
                    Profile & Addresses
                  </button>
                  <button
                    type="button"
                    onClick={handleLogout}
                    className="flex w-full items-center gap-2 px-3.5 py-2 text-left text-sm text-[#a8322d] hover:bg-red-50"
                  >
                    <LogOut className="h-4 w-4" />
                    Sign Out
                  </button>
                </div>
              </>
            ) : null}
          </div>
        </div>
      </div>
    </header>
  );
};

// Render the shared authenticated portal layout with sidebar navigation and content area.
export const PortalShell: React.FC<{
  role?: "owner" | "farmer" | "renter";
  children: React.ReactNode;
}> = ({ role, children }) => {
  const location = useLocation();
  const navigate = useNavigate();
  const { isOwner, logout } = useAuth();
  const [sidebarOpen, setSidebarOpen] = useState(false);

  const effectiveRole =
    role === "owner" || (role === undefined && isOwner) ? "owner" : "farmer";
  const navItems =
    effectiveRole === "owner" ? OWNER_NAV_ITEMS : FARMER_NAV_ITEMS;

  // Handle portal logout from sidebar action.
  const handleLogout = async () => {
    await logout();
    navigate("/");
  };

  return (
    <div className="min-h-screen bg-agri-ivory text-agri-ink">
      <div className="flex min-h-screen">
        {/* Desktop Sidebar */}
        <aside className="hidden h-screen sticky top-0 w-64 shrink-0 flex-col border-r border-agri-border bg-white lg:flex">
          <div className="flex h-16 shrink-0 items-center border-b border-agri-border px-6">
            <Link to="/" aria-label="AgriRent Home">
              <BrandLogo variant="dark" />
            </Link>
          </div>

          <nav
            className="flex-1 space-y-1 overflow-y-auto p-4"
            aria-label="Portal navigation"
          >
            {navItems.map((item) => {
              const active = location.pathname === item.path;
              return (
                <button
                  key={item.path}
                  type="button"
                  onClick={() => navigate(item.path)}
                  className={`flex w-full items-center gap-3 rounded-md px-3.5 py-2.5 text-sm font-medium transition-colors ${
                    active
                      ? "bg-agri-forest text-white shadow-subtle"
                      : "text-agri-ink hover:bg-agri-ivory hover:text-agri-forest"
                  }`}
                >
                  {item.icon}
                  <span>{item.label}</span>
                </button>
              );
            })}
          </nav>

          <div className="shrink-0 space-y-1 border-t border-agri-border p-4">
            <button
              type="button"
              onClick={() => navigate("/profile")}
              className={`flex w-full items-center gap-3 rounded-md px-3.5 py-2.5 text-sm font-medium transition-colors ${
                location.pathname === "/profile"
                  ? "bg-agri-forest text-white"
                  : "text-agri-ink hover:bg-agri-ivory"
              }`}
            >
              <User className="h-4 w-4" />
              <span>Profile</span>
            </button>
            <button
              type="button"
              onClick={handleLogout}
              className="flex w-full items-center gap-3 rounded-md px-3.5 py-2.5 text-sm font-medium text-[#a8322d] transition-colors hover:bg-red-50"
            >
              <LogOut className="h-4 w-4" />
              <span>Sign Out</span>
            </button>
          </div>
        </aside>

        {/* Mobile Drawer */}
        {sidebarOpen ? (
          <div className="fixed inset-0 z-50 flex lg:hidden">
            <div
              className="fixed inset-0 bg-black/40"
              onClick={() => setSidebarOpen(false)}
            />
            <aside className="relative z-10 flex h-full max-h-screen w-72 flex-col bg-white pt-[env(safe-area-inset-top)] pb-[env(safe-area-inset-bottom)] shadow-elevated">
              <div className="flex h-16 shrink-0 items-center justify-between border-b border-agri-border px-5">
                <BrandLogo variant="dark" />
                <button
                  type="button"
                  onClick={() => setSidebarOpen(false)}
                  aria-label="Close sidebar"
                  className="rounded-md p-1.5 text-agri-muted hover:bg-agri-ivory"
                >
                  <X className="h-5 w-5" />
                </button>
              </div>
              <nav className="flex-1 space-y-1 overflow-y-auto p-4">
                {navItems.map((item) => {
                  const active = location.pathname === item.path;
                  return (
                    <button
                      key={item.path}
                      type="button"
                      onClick={() => {
                        setSidebarOpen(false);
                        navigate(item.path);
                      }}
                      className={`flex w-full items-center gap-3 rounded-md px-3.5 py-2.5 text-sm font-medium ${
                        active
                          ? "bg-agri-forest text-white"
                          : "text-agri-ink hover:bg-agri-ivory"
                      }`}
                    >
                      {item.icon}
                      <span>{item.label}</span>
                    </button>
                  );
                })}
              </nav>
              <div className="shrink-0 space-y-1 border-t border-agri-border p-4">
                <button
                  type="button"
                  onClick={() => {
                    setSidebarOpen(false);
                    navigate("/profile");
                  }}
                  className="flex w-full items-center gap-3 rounded-md px-3.5 py-2.5 text-sm font-medium text-agri-ink hover:bg-agri-ivory"
                >
                  <User className="h-4 w-4" />
                  <span>Profile</span>
                </button>
                <button
                  type="button"
                  onClick={handleLogout}
                  className="flex w-full items-center gap-3 rounded-md px-3.5 py-2.5 text-sm font-medium text-[#a8322d] hover:bg-red-50"
                >
                  <LogOut className="h-4 w-4" />
                  <span>Sign Out</span>
                </button>
              </div>
            </aside>
          </div>
        ) : null}

        <div className="flex min-w-0 flex-1 flex-col overflow-x-hidden">
          <PortalNavbar
            role={effectiveRole}
            onToggleSidebar={() => setSidebarOpen((prev) => !prev)}
          />
          <main className="min-w-0 flex-1 p-4 sm:p-6 lg:p-8">
            <div className="mx-auto max-w-6xl">{children}</div>
          </main>
        </div>
      </div>
    </div>
  );
};

export default PortalNavbar;
