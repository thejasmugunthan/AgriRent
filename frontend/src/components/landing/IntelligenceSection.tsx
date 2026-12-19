import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  ArrowRight,
  CalendarCheck2,
  CloudSun,
  Compass,
  IndianRupee,
  Layers,
  MessageSquareText,
  Sparkles,
} from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { SectionHeading } from "@/components/ui/SectionHeading";
import { useScrollReveal } from "@/hooks/useScrollReveal";

const INTELLIGENCE_FEATURES = [
  {
    icon: Layers,
    label: "Crop-based equipment recommendations",
  },
  {
    icon: Compass,
    label: "Agricultural operation guidance",
  },
  {
    icon: MessageSquareText,
    label: "Intelligent equipment search",
  },
  {
    icon: IndianRupee,
    label: "Rental cost calculation",
  },
  {
    icon: CloudSun,
    label: "Weather-aware suggestions",
  },
  {
    icon: Sparkles,
    label: "Contextual agricultural assistance",
  },
] as const;

interface ScenarioExample {
  id: string;
  tabLabel: string;
  farmerQuery: string;
  operation: string;
  categories: string[];
  matchingFocus: string;
  locationScope: string;
  availabilityRule: string;
  costEstimate: string;
  explanation: string;
}

const PREVIEW_SCENARIOS: ScenarioExample[] = [
  {
    id: "paddy-prep",
    tabLabel: "Paddy field prep",
    farmerQuery: "I need equipment for preparing my paddy field.",
    operation: "Primary Tillage & Puddling (agri.CropOperations)",
    categories: ["Tractors", "Cultivators / Rotavators"],
    matchingFocus: "35–50 HP Tractor paired with rotavator implement",
    locationScope: "Matched by farmer district & owner address",
    availabilityRule:
      "Checked against booking.Bookings & market.EquipmentAvailabilityBlocks",
    costEstimate:
      "Owner daily rate x rental days + verified booking charges",
    explanation:
      "Paddy land preparation requires primary tillage followed by wet puddling. AgriRent maps Paddy operations to Tractor and Rotavator categories first, then ranks bookable nearby owners.",
  },
  {
    id: "paddy-harvest",
    tabLabel: "Harvesting",
    farmerQuery: "Looking for harvesting support for 4 acres of paddy.",
    operation: "Crop Harvesting & Threshing (agri.CropOperations)",
    categories: ["Combine Harvesters", "Threshers"],
    matchingFocus: "Track or wheeled combine harvester suitable for wetland soil",
    locationScope: "District-level equipment matching (KA / TN / KL)",
    availabilityRule:
      "Excludes machines with overlapping confirmed bookings or maintenance blocks",
    costEstimate:
      "Transparent breakdown: base owner rate + deposit + applicable charges",
    explanation:
      "Rather than recommending standard utility tractors for harvesting, operation mapping prioritizes combine harvesters and checks local rainfall windows before booking.",
  },
  {
    id: "crop-protection",
    tabLabel: "Crop spraying",
    farmerQuery: "Need a sprayer for cotton pest management this week.",
    operation: "Plant Protection & Foliar Spraying (agri.CropOperations)",
    categories: ["Sprayers"],
    matchingFocus: "High-capacity boom or power sprayer calibrated for row crops",
    locationScope: "Matched near farmer district with weather wind/rain context",
    availabilityRule:
      "Verifies real owner availability blocks before marking bookable",
    costEstimate:
      "Owner-defined daily rate x rental duration + security deposit",
    explanation:
      "Matches Cotton plant-protection operations directly to Sprayers and flags wind speed or rain forecasts that affect spray drift.",
  },
];

// Render the interactive AgriRent Intelligence crop-matching preview section.
export const IntelligenceSection: React.FC = () => {
  const navigate = useNavigate();
  const { ref, isVisible } = useScrollReveal<HTMLElement>();
  const [selectedId, setSelectedId] = useState<string>(PREVIEW_SCENARIOS[0].id);

  const activeScenario =
    PREVIEW_SCENARIOS.find((s) => s.id === selectedId) ?? PREVIEW_SCENARIOS[0];

  return (
    <section
      id="intelligence"
      ref={ref}
      data-visible={isVisible}
      className="reveal-section agri-topo-dark relative overflow-hidden bg-agri-forest py-20 text-white lg:py-28"
    >
      {/* Subtle ambient glow */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -right-40 top-0 h-[420px] w-[420px] rounded-full bg-agri-lime/10 blur-3xl"
      />

      <div className="agri-container relative z-10">
        <div className="grid items-start gap-12 lg:grid-cols-12 lg:gap-14">
          {/* Left Column */}
          <div className="lg:col-span-5">
            <SectionHeading
              eyebrow="AGRIRENT INTELLIGENCE"
              title="Don't Just Find Equipment. Find What Your Farm Actually Needs."
              description="Tell AgriRent about your crop, land and farming operation. Our intelligent system helps identify suitable machinery and connects you with available equipment."
              tone="light"
            />

            <ul className="mt-8 grid grid-cols-1 gap-3.5 sm:grid-cols-2 lg:grid-cols-1">
              {INTELLIGENCE_FEATURES.map(({ icon: Icon, label }) => (
                <li
                  key={label}
                  className="flex items-center gap-3 text-sm font-medium text-white/90 sm:text-base"
                >
                  <span className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-md border border-white/15 bg-white/10 text-agri-lime">
                    <Icon className="h-4 w-4" aria-hidden="true" />
                  </span>
                  <span>{label}</span>
                </li>
              ))}
            </ul>

            <div className="mt-9">
              <Button
                variant="accent"
                size="lg"
                onClick={() => navigate("/intelligent-search")}
              >
                Explore AgriRent Intelligence
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Button>
            </div>
          </div>

          {/* Right Column: Realistic Interactive Application UI */}
          <div className="lg:col-span-7">
            <div className="overflow-hidden rounded-xl border border-white/15 bg-[#0c2b1e] shadow-elevated">
              {/* Top App Chrome */}
              <div className="flex flex-wrap items-center justify-between gap-3 border-b border-white/10 bg-[#092218] px-5 py-3.5">
                <div className="flex items-center gap-2.5">
                  <span className="inline-flex h-7 w-7 items-center justify-center rounded-md bg-agri-lime/15 text-agri-lime">
                    <Sparkles className="h-4 w-4" aria-hidden="true" />
                  </span>
                  <div>
                    <p className="font-display text-sm font-bold text-white">
                      AgriRent Intelligent Assistant
                    </p>
                    <p className="text-[11px] text-white/60">
                      Workflow preview &bull; Crop-operation &amp; availability mapping
                    </p>
                  </div>
                </div>

                <div
                  className="flex flex-wrap items-center gap-1 rounded-md border border-white/10 bg-white/5 p-1"
                  role="tablist"
                  aria-label="Sample farming scenarios"
                >
                  {PREVIEW_SCENARIOS.map((scenario) => (
                    <button
                      key={scenario.id}
                      type="button"
                      role="tab"
                      aria-selected={scenario.id === activeScenario.id}
                      onClick={() => setSelectedId(scenario.id)}
                      className={`rounded px-2.5 py-1 text-xs font-medium transition-colors ${
                        scenario.id === activeScenario.id
                          ? "bg-agri-lime text-agri-forest font-semibold"
                          : "text-white/75 hover:text-white"
                      }`}
                    >
                      {scenario.tabLabel}
                    </button>
                  ))}
                </div>
              </div>

              {/* 3-Step Pipeline Status Bar */}
              <div className="grid grid-cols-3 border-b border-white/10 bg-white/[0.03] text-[11px] font-semibold uppercase tracking-wider text-agri-lime/90">
                <div className="border-r border-white/10 px-4 py-2">
                  01 Crop &amp; Task
                </div>
                <div className="border-r border-white/10 px-4 py-2">
                  02 Category Match
                </div>
                <div className="px-4 py-2">03 Live Availability</div>
              </div>

              {/* Conversation & Structured Recommendation Output */}
              <div className="space-y-5 p-5 sm:p-6">
                {/* Farmer Message */}
                <div className="flex flex-col items-end">
                  <span className="mb-1 text-[11px] font-semibold uppercase tracking-wider text-white/55">
                    Farmer
                  </span>
                  <div className="max-w-lg rounded-lg border border-white/15 bg-agri-secondary px-4 py-3 text-sm text-white">
                    &ldquo;{activeScenario.farmerQuery}&rdquo;
                  </div>
                </div>

                {/* Assistant Reply + Structured Recommendation */}
                <div>
                  <span className="mb-1.5 block text-[11px] font-semibold uppercase tracking-wider text-agri-lime">
                    AgriRent Assistant
                  </span>
                  <p className="text-sm text-white/90">
                    Let&apos;s find suitable equipment for your farming
                    operation.
                  </p>

                  <div className="mt-4 rounded-lg border border-white/15 bg-white p-5 text-agri-ink">
                    <div className="flex flex-wrap items-center justify-between gap-2 border-b border-agri-border pb-3">
                      <div>
                        <p className="text-[11px] font-semibold uppercase tracking-wider text-agri-secondary">
                          Recommended Operation Match
                        </p>
                        <h3 className="mt-0.5 font-display text-base font-bold text-agri-ink">
                          {activeScenario.operation}
                        </h3>
                      </div>
                      <Badge variant="forest">
                        <CalendarCheck2 className="h-3.5 w-3.5" aria-hidden="true" />
                        Live availability checked
                      </Badge>
                    </div>

                    <dl className="mt-4 grid grid-cols-1 gap-4 text-sm sm:grid-cols-2">
                      <div>
                        <dt className="text-xs font-semibold uppercase tracking-wider text-agri-muted">
                          Suitable Equipment Categories
                        </dt>
                        <dd className="mt-1 font-medium text-agri-ink">
                          {activeScenario.categories.join(" + ")}
                        </dd>
                      </div>
                      <div>
                        <dt className="text-xs font-semibold uppercase tracking-wider text-agri-muted">
                          Matching Equipment Criteria
                        </dt>
                        <dd className="mt-1 font-medium text-agri-ink">
                          {activeScenario.matchingFocus}
                        </dd>
                      </div>
                      <div>
                        <dt className="text-xs font-semibold uppercase tracking-wider text-agri-muted">
                          Location &amp; Availability
                        </dt>
                        <dd className="mt-1 text-agri-ink">
                          {activeScenario.locationScope}.{" "}
                          {activeScenario.availabilityRule}.
                        </dd>
                      </div>
                      <div>
                        <dt className="text-xs font-semibold uppercase tracking-wider text-agri-muted">
                          Estimated Rental Cost
                        </dt>
                        <dd className="mt-1 text-agri-ink">
                          {activeScenario.costEstimate}
                        </dd>
                      </div>
                    </dl>

                    <div className="mt-4 rounded-md border border-agri-border bg-agri-ivory p-3.5">
                      <p className="text-xs font-semibold uppercase tracking-wider text-agri-secondary">
                        Explanation of Recommendation
                      </p>
                      <p className="mt-1 text-sm leading-relaxed text-agri-ink">
                        {activeScenario.explanation}
                      </p>
                    </div>

                    <div className="mt-4 flex flex-wrap items-center justify-between gap-3 pt-1">
                      <span className="text-xs text-agri-muted">
                        Grounded in agricultural crop-operation rules — no
                        fabricated price predictions.
                      </span>
                      <button
                        type="button"
                        onClick={() =>
                          navigate(
                            `/intelligent-search?q=${encodeURIComponent(
                              activeScenario.farmerQuery
                            )}`
                          )
                        }
                        className="inline-flex items-center gap-1.5 text-xs font-semibold text-agri-forest hover:text-agri-secondary"
                      >
                        Run with your location
                        <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                      </button>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
};
