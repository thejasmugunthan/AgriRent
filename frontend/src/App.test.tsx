import "@testing-library/jest-dom/vitest";
import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import App from "./App";
import * as marketplaceApi from "@/services/marketplaceApi";

vi.mock("@/services/marketplaceApi", () => ({
  fetchCategories: vi.fn(),
  fetchEquipmentListings: vi.fn(),
  fetchFeaturedReviews: vi.fn(),
  queryIntelligentSearch: vi.fn(),
}));

const mockCategories = vi.mocked(marketplaceApi.fetchCategories);
const mockListings = vi.mocked(marketplaceApi.fetchEquipmentListings);
const mockReviews = vi.mocked(marketplaceApi.fetchFeaturedReviews);

describe("AgriRent Redesigned Landing Page", () => {
  beforeEach(() => {
    window.history.pushState({}, "", "/");
    localStorage.clear();
    mockCategories.mockResolvedValue({ data: [], source: "empty" });
    mockListings.mockResolvedValue({ data: [], source: "empty" });
    mockReviews.mockResolvedValue({ data: [], source: "empty" });
  });

  it("renders navigation, hero copy, and 6 equipment categories", async () => {
    render(<App />);

    expect(
      screen.getByRole("heading", { level: 1, name: /The Right Equipment/i })
    ).toBeInTheDocument();

    expect(screen.getAllByText(/Explore Equipment/i).length).toBeGreaterThan(0);
    expect(screen.getByRole("button", { name: "Sign In" })).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Get Started" })
    ).toBeInTheDocument();

    await waitFor(() => {
      expect(
        screen.getByRole("heading", { level: 3, name: "Tractors" })
      ).toBeInTheDocument();
    });
    expect(
      screen.getByRole("heading", { level: 3, name: "Harvesters" })
    ).toBeInTheDocument();
    expect(
      screen.getByRole("heading", { level: 3, name: "Cultivators" })
    ).toBeInTheDocument();
    expect(
      screen.getByRole("heading", { level: 3, name: "Seeders" })
    ).toBeInTheDocument();
    expect(
      screen.getByRole("heading", { level: 3, name: "Sprayers" })
    ).toBeInTheDocument();
    expect(
      screen.getByRole("heading", { level: 3, name: "Irrigation Equipment" })
    ).toBeInTheDocument();
  });

  it("renders honest empty states when backend returns 0 listings and 0 reviews", async () => {
    render(<App />);

    await waitFor(() => {
      expect(
        screen.getByText(/No published equipment listings yet/i)
      ).toBeInTheDocument();
    });

    expect(
      screen.getByText(/Designed for Dependable Agricultural Rentals/i)
    ).toBeInTheDocument();
  });

  it("renders real listings when backend returns equipment", async () => {
    mockListings.mockResolvedValue({
      source: "v1",
      data: [
        {
          id: "eq-101",
          name: "Mahindra Arjun Novo 605",
          brand: "Mahindra",
          model: "605 DI",
          categoryName: "Tractors",
          locationLabel: "Coimbatore, Tamil Nadu",
          ownerName: "Karthik R",
          ownerVerified: true,
          rentalPrice: 1450,
          pricingUnit: "per day",
          status: "PUBLISHED",
          isAvailable: true,
          imageUrl: null,
          averageRating: 4.8,
          reviewCount: 4,
        },
      ],
    });

    render(<App />);

    await waitFor(() => {
      expect(screen.getByText("Mahindra Arjun Novo 605")).toBeInTheDocument();
    });
    expect(screen.getByText("Coimbatore, Tamil Nadu")).toBeInTheDocument();
    expect(screen.getByText("Owner: Karthik R (Verified)")).toBeInTheDocument();
  });

  it("validates rental date range in the equipment search bar", async () => {
    render(<App />);

    const startInput = screen.getByLabelText(/Rental Start Date/i);
    const endInput = screen.getByLabelText(/Rental End Date/i);

    const tomorrow = new Date(Date.now() + 86400000 * 5)
      .toISOString()
      .split("T")[0];
    const earlier = new Date(Date.now() + 86400000 * 2)
      .toISOString()
      .split("T")[0];

    fireEvent.change(startInput, { target: { value: tomorrow } });
    fireEvent.change(endInput, { target: { value: earlier } });
    fireEvent.click(screen.getByRole("button", { name: /Find Equipment/i }));

    expect(
      await screen.findByText(/End date must be on or after the start date/i)
    ).toBeInTheDocument();
  });

  it("expands Intelligent Search and FAQ accordion interactions", async () => {
    render(<App />);

    fireEvent.click(
      screen.getByRole("button", { name: /Not sure what equipment you need/i })
    );
    expect(
      screen.getByPlaceholderText(/Describe your farming requirement/i)
    ).toBeInTheDocument();

    const faqTrigger = screen.getByRole("button", {
      name: /How is rental pricing calculated/i,
    });
    fireEvent.click(faqTrigger);
    expect(
      await screen.findByText(/owner's defined daily rate/i)
    ).toBeInTheDocument();
  });
});
