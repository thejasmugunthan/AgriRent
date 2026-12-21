import "@testing-library/jest-dom/vitest";
import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { EquipmentCard } from "@/components/ui/EquipmentCard";
import { PortalShell } from "@/components/PortalNavbar";
import MyMachines from "@/pages/MyMachines";
import Booking from "@/pages/Booking";
import * as ownerApi from "@/services/ownerApi";
import * as marketplaceApi from "@/services/marketplaceApi";
import * as bookingsApi from "@/services/bookingsApi";
import * as authApi from "@/services/authApi";
import type { EquipmentDetail, EquipmentListing } from "@/types/marketplace";

vi.mock("@/hooks/useAuth", () => ({
  useAuth: () => ({
    isAuthenticated: true,
    isOwner: true,
    user: {
      userId: 10,
      firstName: "Ramesh",
      lastName: "Kumar",
      email: "ramesh@agrirent.in",
      roles: ["Farmer", "EquipmentOwner"],
    },
    logout: vi.fn(),
  }),
}));

vi.mock("@/services/ownerApi", () => ({
  fetchOwnerEquipment: vi.fn(),
  deleteOwnerEquipment: vi.fn(),
}));

vi.mock("@/services/marketplaceApi", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/services/marketplaceApi")>();
  return {
    ...actual,
    fetchEquipmentDetail: vi.fn(),
    fetchEquipmentAvailability: vi.fn(),
    estimatePricing: vi.fn(),
  };
});

vi.mock("@/services/bookingsApi", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/services/bookingsApi")>();
  return {
    ...actual,
    createBooking: vi.fn(),
  };
});

vi.mock("@/services/authApi", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/services/authApi")>();
  return {
    ...actual,
    fetchMyAddresses: vi.fn(),
  };
});

const mockFetchOwnerEquipment = vi.mocked(ownerApi.fetchOwnerEquipment);
const mockFetchEquipmentDetail = vi.mocked(marketplaceApi.fetchEquipmentDetail);
const mockFetchEquipmentAvailability = vi.mocked(
  marketplaceApi.fetchEquipmentAvailability
) as unknown as {
  mockImplementation: (fn: (...args: unknown[]) => Promise<unknown>) => void;
  mockResolvedValue: (val: unknown) => void;
};
const mockEstimatePricing = vi.mocked(marketplaceApi.estimatePricing);
const mockCreateBooking = vi.mocked(bookingsApi.createBooking);
const mockFetchMyAddresses = vi.mocked(authApi.fetchMyAddresses);

describe("PortalShell sidebar layout", () => {
  it("applies sticky full-height sidebar and overflow-safe main content classes", () => {
    const { container } = render(
      <MemoryRouter initialEntries={["/my-machines"]}>
        <PortalShell role="owner">
          <div>Portal Content</div>
        </PortalShell>
      </MemoryRouter>
    );

    const aside = container.querySelector("aside");
    expect(aside).toBeInTheDocument();
    expect(aside?.className).toContain("h-screen");
    expect(aside?.className).toContain("sticky");
    expect(aside?.className).toContain("top-0");

    const nav = screen.getByRole("navigation", { name: "Portal navigation" });
    expect(nav.className).toContain("overflow-y-auto");

    const contentShell = container.querySelector("div.overflow-x-hidden");
    expect(contentShell).toBeInTheDocument();
    expect(contentShell?.className).toContain("min-w-0");
  });
});

describe("MyMachines loading, empty, and error+retry states", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders loading skeleton while fetching owner equipment", () => {
    mockFetchOwnerEquipment.mockImplementation(() => new Promise(() => {}));

    render(
      <MemoryRouter>
        <MyMachines />
      </MemoryRouter>
    );

    expect(screen.getByLabelText("Loading content")).toBeInTheDocument();
  });

  it("renders empty state when owner has no listed equipment", async () => {
    mockFetchOwnerEquipment.mockResolvedValue([]);

    render(
      <MemoryRouter>
        <MyMachines />
      </MemoryRouter>
    );

    expect(
      await screen.findByText("You haven't listed any equipment yet")
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: /Add Your First Equipment/i })
    ).toBeInTheDocument();
  });

  it("renders error state and retries fetching when Retry is clicked", async () => {
    mockFetchOwnerEquipment
      .mockRejectedValueOnce(new Error("Network error"))
      .mockResolvedValueOnce([]);

    render(
      <MemoryRouter>
        <MyMachines />
      </MemoryRouter>
    );

    expect(
      await screen.findByText("Could not load your equipment")
    ).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Retry/i }));

    await waitFor(() => {
      expect(mockFetchOwnerEquipment).toHaveBeenCalledTimes(2);
    });
    expect(
      await screen.findByText("You haven't listed any equipment yet")
    ).toBeInTheDocument();
  });
});

describe("EquipmentCard rental badges and pricing", () => {
  const baseEquipment: EquipmentListing = {
    id: "eq-501",
    name: "John Deere 5310 Tractor",
    brand: "John Deere",
    model: "5310",
    condition: "EXCELLENT",
    categoryName: "Tractors",
    locationLabel: "Mandya, Karnataka",
    ownerName: "Suresh Gowda",
    ownerVerified: true,
    rentalPrice: 2400,
    pricingUnit: "per day",
    rentalModel: "BOTH",
    rentalPricePerDay: 2400,
    rentalPricePerHour: 450,
    driverIncluded: true,
    status: "PUBLISHED",
    isAvailable: true,
    imageUrl: null,
    averageRating: 4.9,
    reviewCount: 12,
  };

  it("shows Hourly Rental, Daily Rental, With Driver badges and both prices for BOTH model", () => {
    const onViewDetails = vi.fn();
    render(
      <EquipmentCard equipment={baseEquipment} onViewDetails={onViewDetails} />
    );

    expect(screen.getByText("Hourly Rental")).toBeInTheDocument();
    expect(screen.getByText("Daily Rental")).toBeInTheDocument();
    expect(screen.getByText("With Driver")).toBeInTheDocument();
    expect(screen.getByText(/4\.9 \(12\)/)).toBeInTheDocument();
    expect(screen.getByText(/450/)).toBeInTheDocument();
    expect(screen.getByText(/2,400/)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "View Details" }));
    expect(onViewDetails).toHaveBeenCalledWith("eq-501");
  });

  it("shows Without Driver badge and omits ratings when reviewCount is 0", () => {
    const dailyOnly: EquipmentListing = {
      ...baseEquipment,
      rentalModel: "DAILY",
      rentalPricePerHour: null,
      driverIncluded: false,
      averageRating: null,
      reviewCount: 0,
    };

    render(<EquipmentCard equipment={dailyOnly} onViewDetails={vi.fn()} />);

    expect(screen.queryByText("Hourly Rental")).not.toBeInTheDocument();
    expect(screen.getByText("Daily Rental")).toBeInTheDocument();
    expect(screen.getByText("Without Driver")).toBeInTheDocument();
    expect(screen.queryByText(/\(0\)/)).not.toBeInTheDocument();
  });
});

describe("Booking hourly and daily flow", () => {
  const sampleDetail: EquipmentDetail = {
    id: "700",
    name: "Kubota Combine Harvester",
    description: "High efficiency paddy harvester",
    categoryName: "Harvesters",
    locationLabel: "Thanjavur, Tamil Nadu",
    ownerName: "Murugan K",
    ownerVerified: true,
    rentalPrice: 4000,
    pricingUnit: "per day",
    rentalModel: "BOTH",
    rentalPricePerDay: 4000,
    rentalPricePerHour: 900,
    minimumRentalDays: 1,
    minimumRentalHours: 2,
    maximumRentalHours: 8,
    driverIncluded: true,
    fuelIncluded: false,
    fuelCharge: 300,
    transportationIncluded: false,
    transportationCharge: 500,
    securityDeposit: 2000,
    operatingHoursStart: "06:00",
    operatingHoursEnd: "18:00",
    status: "PUBLISHED",
    isAvailable: true,
    images: [],
  };

  beforeEach(() => {
    vi.clearAllMocks();
    mockFetchMyAddresses.mockResolvedValue([]);
    mockFetchEquipmentDetail.mockResolvedValue(sampleDetail);
    mockEstimatePricing.mockResolvedValue({
      currencyCode: "INR",
      rentalType: "hourly",
      rentalDays: 1,
      rentalHours: 2,
      rentalPricePerDay: 4000,
      rentalPricePerHour: 900,
      baseRentalAmount: 1800,
      transportationCharge: 500,
      fuelCharge: 300,
      securityDeposit: 2000,
      bookingChargesTotal: 800,
      serviceFeeAmount: 0,
      discountTotal: 0,
      taxableAmount: 2600,
      taxRateBps: 0,
      taxAmount: 0,
      netRentalCost: 2600,
      totalPayable: 4600,
      lineItems: [],
      priceSource: "DATABASE_LISTING",
      notes: [],
    });
  });

  function renderBookingPage() {
    return render(
      <MemoryRouter initialEntries={["/rent-machine/700"]}>
        <Routes>
          <Route path="/rent-machine/:machineId" element={<Booking />} />
          <Route path="/my-rentals" element={<div>My Rentals Page</div>} />
        </Routes>
      </MemoryRouter>
    );
  }

  it("supports hourly slot selection, disabled booked slots, and 409 conflict handling", async () => {
    mockFetchEquipmentAvailability.mockImplementation(
      async (_id, params?: unknown) => {
        if (!params) {
          return [];
        }
        return {
          equipmentId: 700,
          date: "2026-12-22",
          rentalType: "hourly",
          availableSlots: [
            {
              startAt: "2026-12-22T08:00:00Z",
              endAt: "2026-12-22T10:00:00Z",
              startTime: "08:00",
              endTime: "10:00",
              available: true,
            },
          ],
          unavailableSlots: [
            {
              startAt: "2026-12-22T10:00:00Z",
              endAt: "2026-12-22T12:00:00Z",
              startTime: "10:00",
              endTime: "12:00",
              available: false,
              reason: "Booked",
            },
          ],
          maintenanceBlocks: [],
          bookingConflicts: [],
        };
      }
    );

    mockCreateBooking.mockRejectedValueOnce(
      new bookingsApi.BookingConflictError(
        "This slot was just reserved by another farmer."
      )
    );

    renderBookingPage();

    expect(
      await screen.findByText(/Book Kubota Combine Harvester/i)
    ).toBeInTheDocument();

    // Step 1: Switch to Hourly Rental
    fireEvent.click(screen.getByRole("button", { name: /Hourly Rental/i }));

    // Step 3: Available slot enabled, booked slot disabled
    const availableSlotBtn = await screen.findByRole("button", {
      name: /08:00 – 10:00/i,
    });
    const bookedSlotBtn = screen.getByRole("button", {
      name: /10:00 – 12:00/i,
    });
    expect(availableSlotBtn).not.toBeDisabled();
    expect(bookedSlotBtn).toBeDisabled();

    fireEvent.click(availableSlotBtn);

    // Step 5: Confirm booking -> triggers 409 conflict handling
    const confirmBtn = screen.getByRole("button", {
      name: /Confirm Booking Request/i,
    });
    expect(confirmBtn).not.toBeDisabled();
    fireEvent.click(confirmBtn);

    expect(mockCreateBooking).toHaveBeenCalledWith(
      expect.objectContaining({
        equipmentId: 700,
        rentalType: "hourly",
        rentalHours: 2,
        startAt: "2026-12-22T08:00:00Z",
        endAt: "2026-12-22T10:00:00Z",
      })
    );

    expect(
      await screen.findByText(/Slot Conflict Detected \(409\)/i)
    ).toBeInTheDocument();
  });

  it("supports daily booking submission and navigates to /my-rentals", async () => {
    mockFetchEquipmentAvailability.mockResolvedValue([]);
    mockCreateBooking.mockResolvedValueOnce({
      bookingId: 901,
      bookingNumber: "BK-901",
      equipmentId: 700,
      equipmentName: "Kubota Combine Harvester",
      renterId: 10,
      startAt: "2026-12-22T00:00:00Z",
      endAt: "2026-12-23T23:59:59Z",
      rentalType: "daily",
      rentalDays: 2,
      rentalPricePerDay: 4000,
      securityDeposit: 2000,
      subTotal: 8000,
      totalAmount: 10000,
      currencyCode: "INR",
      status: "PENDING",
    });

    renderBookingPage();

    expect(
      await screen.findByText(/Book Kubota Combine Harvester/i)
    ).toBeInTheDocument();

    const confirmBtn = await screen.findByRole("button", {
      name: /Confirm Booking Request/i,
    });
    fireEvent.click(confirmBtn);

    await waitFor(() => {
      expect(mockCreateBooking).toHaveBeenCalledWith(
        expect.objectContaining({
          equipmentId: 700,
          rentalType: "daily",
        })
      );
    });

    expect(await screen.findByText("My Rentals Page")).toBeInTheDocument();
  });
});
