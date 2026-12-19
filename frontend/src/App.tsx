import { lazy, Suspense } from "react";
import { BrowserRouter, Routes, Route } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { AuthProvider } from "@/hooks/useAuth";

import LandingPage from "./pages/LandingPage";

const EquipmentMarketplace = lazy(
  () => import("./pages/public/EquipmentMarketplace")
);
const IntelligentSearchPage = lazy(
  () => import("./pages/public/IntelligentSearchPage")
);
const AboutPage = lazy(() =>
  import("./pages/public/InfoPages").then((m) => ({ default: m.AboutPage }))
);
const ContactPage = lazy(() =>
  import("./pages/public/InfoPages").then((m) => ({ default: m.ContactPage }))
);
const SupportPage = lazy(() =>
  import("./pages/public/InfoPages").then((m) => ({ default: m.SupportPage }))
);
const TermsPage = lazy(() =>
  import("./pages/public/InfoPages").then((m) => ({ default: m.TermsPage }))
);
const PrivacyPage = lazy(() =>
  import("./pages/public/InfoPages").then((m) => ({ default: m.PrivacyPage }))
);

const OwnerDashboard = lazy(() => import("./pages/OwnerDashboard"));
const MyMachines = lazy(() => import("./pages/MyMachines"));
const Earnings = lazy(() => import("./Owner/Earnings"));
const Profile = lazy(() => import("./pages/Profile"));
const RenterDashboard = lazy(() => import("./pages/RenterDashboard"));
const BrowseMachines = lazy(() => import("./pages/BrowseMachines"));
const MyRentals = lazy(() => import("./pages/MyRentals"));
const Register = lazy(() => import("./pages/Register"));
const Login = lazy(() => import("./pages/Login"));
const PricePredictor = lazy(() => import("./components/PricePredictor"));
const AddMachine = lazy(() => import("./pages/AddMachine"));
const Booking = lazy(() => import("./pages/Booking"));
const Analytics = lazy(() => import("./Owner/Analytics"));
const ChatSupport = lazy(() => import("./pages/ChatSupport"));
const RenterAnalytics = lazy(() => import("./Renter/RenterAnalytics"));
const RateMachine = lazy(() => import("./pages/RateMachine"));
const ViewMachine = lazy(() => import("./Renter/ViewMachine"));
const EditMachine = lazy(() => import("./pages/EditMachine"));

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      staleTime: 30_000,
    },
  },
});

// Render a lightweight fallback while lazy route chunks load.
function RouteFallback() {
  return (
    <div className="flex min-h-screen items-center justify-center bg-agri-ivory text-sm font-medium text-agri-muted">
      Loading AgriRent...
    </div>
  );
}

// Configure application providers and route mappings for public and portal pages.
function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <BrowserRouter>
          <Suspense fallback={<RouteFallback />}>
            <Routes>
              {/* Public Experience */}
              <Route path="/" element={<LandingPage />} />
              <Route path="/welcome" element={<LandingPage />} />
              <Route path="/equipment" element={<EquipmentMarketplace />} />
              <Route
                path="/intelligent-search"
                element={<IntelligentSearchPage />}
              />
              <Route path="/about" element={<AboutPage />} />
              <Route path="/contact" element={<ContactPage />} />
              <Route path="/support" element={<SupportPage />} />
              <Route path="/terms" element={<TermsPage />} />
              <Route path="/privacy" element={<PrivacyPage />} />

              {/* Auth */}
              <Route path="/register" element={<Register />} />
              <Route path="/login" element={<Login />} />

              {/* Farmer / Renter */}
              <Route path="/renter-dashboard" element={<RenterDashboard />} />
              <Route path="/browse-machines" element={<BrowseMachines />} />
              <Route path="/my-rentals" element={<MyRentals />} />
              <Route path="/renter-analytics" element={<RenterAnalytics />} />
              <Route
                path="/rate-machine/:machineId"
                element={<RateMachine />}
              />
              <Route path="/rent-machine/:machineId" element={<Booking />} />
              <Route path="/machine/:id" element={<ViewMachine />} />

              {/* Owner */}
              <Route path="/owner-dashboard" element={<OwnerDashboard />} />
              <Route path="/my-machines" element={<MyMachines />} />
              <Route path="/add-machine" element={<AddMachine />} />
              <Route path="/earnings" element={<Earnings />} />
              <Route path="/analytics" element={<Analytics />} />
              <Route path="/edit-machine/:id" element={<EditMachine />} />

              {/* Support, Messaging & Pricing */}
              <Route path="/chat" element={<ChatSupport />} />
              <Route path="/profile" element={<Profile />} />
              <Route path="/price-predictor" element={<PricePredictor />} />
            </Routes>
          </Suspense>
        </BrowserRouter>
      </AuthProvider>
    </QueryClientProvider>
  );
}

export default App;
