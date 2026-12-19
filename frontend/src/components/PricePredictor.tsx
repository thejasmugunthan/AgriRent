import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  ArrowLeft,
  Calculator,
  Info,
  Receipt,
  Sprout,
  Tractor,
} from "lucide-react";
import { Navbar } from "@/components/landing/Navbar";
import { Footer } from "@/components/landing/Footer";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { extractApiError } from "@/services/httpClient";
import {
  estimatePricing,
  fetchCropOperations,
  fetchCrops,
  fetchEquipmentListings,
} from "@/services/marketplaceApi";
import { formatCurrencyINR } from "@/lib/utils";
import type {
  CropItem,
  CropOperation,
  EquipmentListing,
  PricingBreakdown,
} from "@/types/marketplace";

// Render the deterministic rental cost estimator and crop-operation guidance tool.
export default function PricePredictor() {
  const navigate = useNavigate();

  const [crops, setCrops] = useState<CropItem[]>([]);
  const [selectedCropId, setSelectedCropId] = useState("");
  const [operations, setOperations] = useState<CropOperation[]>([]);
  const [listings, setListings] = useState<EquipmentListing[]>([]);

  const [selectedEquipmentId, setSelectedEquipmentId] = useState("");
  const [customDailyRate, setCustomDailyRate] = useState("1500");
  const [customDeposit, setCustomDeposit] = useState("2000");
  const [rentalDays, setRentalDays] = useState("3");
  const [includeTax, setIncludeTax] = useState(true);

  const [breakdown, setBreakdown] = useState<PricingBreakdown | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.allSettled([fetchCrops(), fetchEquipmentListings({ pageSize: 50 })])
      .then(([cropRes, eqRes]) => {
        if (cropRes.status === "fulfilled") {
          setCrops(cropRes.value);
          if (cropRes.value[0]) {
            setSelectedCropId(String(cropRes.value[0].cropId));
          }
        }
        if (eqRes.status === "fulfilled") {
          setListings(eqRes.value.data);
        }
      });
  }, []);

  useEffect(() => {
    if (!selectedCropId) {
      setOperations([]);
      return;
    }
    fetchCropOperations(Number(selectedCropId))
      .then((ops) => setOperations(ops))
      .catch(() => setOperations([]));
  }, [selectedCropId]);

  // Request a deterministic rental cost breakdown from /api/v1/intelligence/pricing/estimate.
  const handleEstimate = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);

    const days = Number(rentalDays);
    if (!days || days < 1) {
      setError("Rental duration must be at least 1 day.");
      return;
    }

    setLoading(true);
    try {
      const result = await estimatePricing(
        selectedEquipmentId
          ? {
              equipmentId: Number(selectedEquipmentId),
              rentalDays: days,
              includeTax,
            }
          : {
              rentalPricePerDay: Number(customDailyRate),
              securityDeposit: Number(customDeposit || 0),
              rentalDays: days,
              includeTax,
            }
      );
      setBreakdown(result);
    } catch (err) {
      setError(
        extractApiError(
          err,
          "Unable to calculate rental estimate. Verify inputs and try again."
        )
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-agri-ivory text-agri-ink">
      <Navbar />
      <main className="agri-container py-8 lg:py-12">
        <button
          type="button"
          onClick={() => navigate(-1)}
          className="mb-6 inline-flex items-center gap-2 rounded-md border border-agri-border bg-white px-3.5 py-2 text-sm font-medium text-agri-ink hover:bg-agri-ivory-muted"
        >
          <ArrowLeft className="h-4 w-4" />
          Back
        </button>

        <div className="mb-8">
          <Badge variant="lime">Deterministic Pricing Engine</Badge>
          <h1 className="mt-3 font-display text-3xl font-extrabold text-agri-ink">
            Rental Cost & Crop Operation Estimator
          </h1>
          <p className="mt-1.5 max-w-2xl text-sm text-agri-muted">
            Match your crop stage to recommended equipment categories and
            compute an exact rental breakdown from real owner-listed daily
            rates.
          </p>
        </div>

        <div className="grid gap-8 lg:grid-cols-12">
          {/* Left: Estimator Form */}
          <div className="space-y-6 lg:col-span-6">
            <form
              onSubmit={handleEstimate}
              className="space-y-5 rounded-xl border border-agri-border-strong bg-white p-6 shadow-card"
            >
              <h2 className="flex items-center gap-2 font-display text-lg font-bold text-agri-ink">
                <Calculator className="h-5 w-5 text-agri-forest" />
                Estimate Rental Cost
              </h2>

              <div>
                <label
                  htmlFor="est-equipment"
                  className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-agri-secondary"
                >
                  Published Listing (Optional)
                </label>
                <select
                  id="est-equipment"
                  value={selectedEquipmentId}
                  onChange={(e) => setSelectedEquipmentId(e.target.value)}
                  className="h-10 w-full rounded-md border border-agri-border bg-agri-ivory px-3 text-sm"
                >
                  <option value="">
                    Enter custom owner-listed daily rate
                  </option>
                  {listings.map((item) => (
                    <option key={item.id} value={item.id}>
                      {item.name} ({formatCurrencyINR(item.rentalPrice)}/day)
                    </option>
                  ))}
                </select>
              </div>

              {!selectedEquipmentId ? (
                <div className="grid gap-4 sm:grid-cols-2">
                  <div>
                    <label
                      htmlFor="est-rate"
                      className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-agri-secondary"
                    >
                      Daily Rate (INR)
                    </label>
                    <input
                      id="est-rate"
                      type="number"
                      min={1}
                      step="0.01"
                      required
                      value={customDailyRate}
                      onChange={(e) => setCustomDailyRate(e.target.value)}
                      className="h-10 w-full rounded-md border border-agri-border bg-agri-ivory px-3 text-sm"
                    />
                  </div>
                  <div>
                    <label
                      htmlFor="est-deposit"
                      className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-agri-secondary"
                    >
                      Security Deposit (INR)
                    </label>
                    <input
                      id="est-deposit"
                      type="number"
                      min={0}
                      step="0.01"
                      value={customDeposit}
                      onChange={(e) => setCustomDeposit(e.target.value)}
                      className="h-10 w-full rounded-md border border-agri-border bg-agri-ivory px-3 text-sm"
                    />
                  </div>
                </div>
              ) : null}

              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label
                    htmlFor="est-days"
                    className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-agri-secondary"
                  >
                    Rental Duration (Days)
                  </label>
                  <input
                    id="est-days"
                    type="number"
                    min={1}
                    max={365}
                    required
                    value={rentalDays}
                    onChange={(e) => setRentalDays(e.target.value)}
                    className="h-10 w-full rounded-md border border-agri-border bg-agri-ivory px-3 text-sm"
                  />
                </div>
                <div className="flex items-end pb-2">
                  <label className="inline-flex items-center gap-2 text-sm font-medium text-agri-ink">
                    <input
                      type="checkbox"
                      checked={includeTax}
                      onChange={(e) => setIncludeTax(e.target.checked)}
                      className="accent-agri-forest"
                    />
                    Include configured GST
                  </label>
                </div>
              </div>

              {error ? (
                <div
                  role="alert"
                  className="rounded-md border border-[#a8322d]/30 bg-red-50 px-4 py-3 text-sm text-[#a8322d]"
                >
                  {error}
                </div>
              ) : null}

              <Button type="submit" size="lg" className="w-full" disabled={loading}>
                {loading ? "Calculating..." : "Calculate Exact Cost"}
              </Button>
            </form>

            {/* Crop Operations Explorer */}
            <section className="rounded-xl border border-agri-border bg-white p-6 shadow-subtle">
              <h2 className="flex items-center gap-2 font-display text-lg font-bold text-agri-ink">
                <Sprout className="h-5 w-5 text-agri-forest" />
                Crop & Operation Guidance
              </h2>
              <p className="mt-1 text-xs text-agri-muted">
                Inspect field operations and recommended machinery categories for
                each crop.
              </p>

              <select
                value={selectedCropId}
                onChange={(e) => setSelectedCropId(e.target.value)}
                aria-label="Select crop"
                className="mt-4 h-10 w-full rounded-md border border-agri-border bg-agri-ivory px-3 text-sm"
              >
                <option value="">Select a crop</option>
                {crops.map((c) => (
                  <option key={c.cropId} value={c.cropId}>
                    {c.cropName} ({c.cropType})
                  </option>
                ))}
              </select>

              {operations.length > 0 ? (
                <div className="mt-4 space-y-2.5">
                  {operations.map((op) => (
                    <div
                      key={op.cropOperationId}
                      className="rounded-lg border border-agri-border bg-agri-ivory p-3.5"
                    >
                      <p className="text-sm font-bold text-agri-ink">
                        {op.sequenceOrder}. {op.operationName}
                      </p>
                      {op.description ? (
                        <p className="mt-0.5 text-xs text-agri-muted">
                          {op.description}
                        </p>
                      ) : null}
                      {op.equipmentCategories.length > 0 ? (
                        <div className="mt-2 flex flex-wrap gap-1.5">
                          {op.equipmentCategories.map((cat) => (
                            <button
                              key={cat.categoryId}
                              type="button"
                              onClick={() =>
                                navigate(
                                  `/equipment?category=${encodeURIComponent(
                                    cat.categorySlug
                                  )}`
                                )
                              }
                              className="inline-flex items-center gap-1 rounded-md border border-agri-border bg-white px-2.5 py-1 text-xs font-medium text-agri-forest hover:border-agri-forest"
                            >
                              <Tractor className="h-3 w-3" />
                              {cat.categoryName}
                            </button>
                          ))}
                        </div>
                      ) : null}
                    </div>
                  ))}
                </div>
              ) : null}
            </section>
          </div>

          {/* Right: Breakdown Output */}
          <div className="lg:col-span-6">
            <div className="rounded-xl border border-agri-border-strong bg-white p-6 shadow-card sm:p-8">
              <h2 className="flex items-center gap-2 font-display text-lg font-bold text-agri-ink">
                <Receipt className="h-5 w-5 text-agri-forest" />
                Itemized Cost Breakdown
              </h2>

              {!breakdown ? (
                <div className="py-16 text-center text-sm text-agri-muted">
                  Select an equipment listing or daily rate and click{" "}
                  <span className="font-semibold text-agri-ink">
                    Calculate Exact Cost
                  </span>{" "}
                  to view the deterministic itemized total.
                </div>
              ) : (
                <div className="mt-5 space-y-5">
                  <div className="rounded-lg bg-agri-forest p-5 text-white">
                    <p className="text-xs font-semibold uppercase tracking-wider text-agri-lime">
                      Total Payable ({breakdown.rentalDays} day(s))
                    </p>
                    <p className="mt-1 font-display text-3xl font-extrabold">
                      {formatCurrencyINR(breakdown.totalPayable)}
                    </p>
                    <p className="mt-1 text-xs text-white/75">
                      Net rental cost:{" "}
                      {formatCurrencyINR(breakdown.netRentalCost)} &bull;
                      Refundable deposit:{" "}
                      {formatCurrencyINR(breakdown.securityDeposit)}
                    </p>
                  </div>

                  <div className="divide-y divide-agri-border">
                    {breakdown.lineItems.map((item, idx) => (
                      <div
                        key={idx}
                        className="flex items-center justify-between py-2.5 text-sm"
                      >
                        <div>
                          <p className="font-medium text-agri-ink">
                            {item.description}
                          </p>
                          {item.isRefundable ? (
                            <span className="text-[11px] font-medium text-agri-secondary">
                              Refundable upon safe return
                            </span>
                          ) : null}
                        </div>
                        <span className="font-semibold text-agri-ink">
                          {formatCurrencyINR(item.amount)}
                        </span>
                      </div>
                    ))}
                  </div>

                  {breakdown.notes.length > 0 ? (
                    <div className="rounded-lg border border-agri-border bg-agri-ivory p-4 text-xs text-agri-muted">
                      <p className="mb-1.5 flex items-center gap-1.5 font-semibold text-agri-ink">
                        <Info className="h-3.5 w-3.5 text-agri-forest" />
                        Pricing Transparency Notes
                      </p>
                      <ul className="list-disc space-y-1 pl-4">
                        {breakdown.notes.map((n, idx) => (
                          <li key={idx}>{n}</li>
                        ))}
                      </ul>
                    </div>
                  ) : null}
                </div>
              )}
            </div>
          </div>
        </div>
      </main>
      <Footer />
    </div>
  );
}
