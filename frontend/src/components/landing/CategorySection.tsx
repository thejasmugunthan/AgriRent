import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { AlertCircle, ArrowUpRight, RefreshCw } from "lucide-react";
import { CategoryCard } from "@/components/ui/CategoryCard";
import { SectionHeading } from "@/components/ui/SectionHeading";
import { LoadingSkeleton } from "@/components/ui/LoadingSkeleton";
import { landingMedia } from "@/assets/landing";
import { fetchCategories } from "@/services/marketplaceApi";
import type { EquipmentCategory } from "@/types/marketplace";
import { useScrollReveal } from "@/hooks/useScrollReveal";

interface CategorySlot {
  key: string;
  indexLabel: string;
  title: string;
  slug: string;
  matchSlugs: string[];
  description: string;
  imageUrl: string;
  imageAlt: string;
}

const CORE_CATEGORY_SLOTS: CategorySlot[] = [
  {
    key: "tractors",
    indexLabel: "01",
    title: "Tractors",
    slug: "tractors",
    matchSlugs: ["tractors", "mini-orchard-tractors", "heavy-duty-4wd-tractors"],
    description:
      "Utility, orchard, and high-horsepower 4WD tractors for tillage, haulage, and PTO operations.",
    imageUrl: landingMedia.categories.tractors,
    imageAlt: "Utility agricultural tractor positioned beside a green crop field",
  },
  {
    key: "harvesters",
    indexLabel: "02",
    title: "Harvesters",
    slug: "harvesters",
    matchSlugs: ["harvesters", "combine-harvesters", "sugarcane-harvesters"],
    description:
      "Combine and crop-specific harvesters engineered for timely grain and cane harvesting.",
    imageUrl: landingMedia.categories.harvesters,
    imageAlt: "Combine harvester operating across a wide golden-green grain field",
  },
  {
    key: "cultivators",
    indexLabel: "03",
    title: "Cultivators",
    slug: "cultivators",
    matchSlugs: ["cultivators", "rotavators", "ploughs"],
    description:
      "Heavy-duty cultivators, rotavators, and tilling implements for seedbed preparation.",
    imageUrl: landingMedia.categories.cultivators,
    imageAlt: "Heavy-duty soil cultivator tilling dark farmland soil",
  },
  {
    key: "seeders",
    indexLabel: "04",
    title: "Seeders",
    slug: "seed-drills-planters",
    matchSlugs: ["seed-drills-planters", "seeders", "paddy-transplanters"],
    description:
      "Precision seed drills, planters, and transplanters for uniform crop spacing and depth.",
    imageUrl: landingMedia.categories.seeders,
    imageAlt: "Tractor pulling a multi-row precision seed planter across prepared farmland",
  },
  {
    key: "sprayers",
    indexLabel: "05",
    title: "Sprayers",
    slug: "sprayers",
    matchSlugs: ["sprayers"],
    description:
      "Boom and high-capacity crop sprayers for accurate nutrient and crop protection coverage.",
    imageUrl: landingMedia.categories.sprayers,
    imageAlt: "Boom crop sprayer misting vibrant green agricultural rows",
  },
  {
    key: "irrigation",
    indexLabel: "06",
    title: "Irrigation Equipment",
    slug: "irrigation-pumps",
    matchSlugs: ["irrigation-pumps", "irrigation-equipment"],
    description:
      "Pumps, sprinkler sets, and field irrigation equipment for dependable water delivery.",
    imageUrl: landingMedia.categories.irrigation,
    imageAlt: "Agricultural sprinkler and drip irrigation lines watering green crops",
  },
];

// Render the equipment category showcase grid with live listing counts.
export const CategorySection: React.FC = () => {
  const navigate = useNavigate();
  const { ref, isVisible } = useScrollReveal<HTMLElement>();
  const [liveCategories, setLiveCategories] = useState<EquipmentCategory[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    const res = await fetchCategories();
    setLiveCategories(res.data);
    if (res.source === "empty" && res.error) {
      setError(res.error);
    }
    setLoading(false);
  };

  useEffect(() => {
    load();
  }, []);

  const resolvedSlots = CORE_CATEGORY_SLOTS.map((slot) => {
    const matched = liveCategories.find(
      (c) =>
        slot.matchSlugs.includes(c.categorySlug.toLowerCase()) ||
        c.categoryName.toLowerCase().includes(slot.key)
    );
    return {
      ...slot,
      slug: matched?.categorySlug || slot.slug,
      description: matched?.description || slot.description,
      equipmentCount: matched?.equipmentCount ?? null,
    };
  });

  return (
    <section
      id="categories"
      ref={ref}
      data-visible={isVisible}
      className="reveal-section py-16 lg:py-24"
    >
      <div className="agri-container">
        <div className="flex flex-col justify-between gap-6 md:flex-row md:items-end">
          <SectionHeading
            eyebrow="Equipment Categories"
            title="Everything Your Farm Needs, In One Place."
            description="Explore agricultural machinery for different farming operations."
          />

          {error && !loading ? (
            <button
              type="button"
              onClick={load}
              className="inline-flex items-center gap-2 self-start rounded-md border border-agri-border bg-white px-3.5 py-2 text-xs font-medium text-agri-muted transition-colors hover:border-agri-border-strong hover:text-agri-ink"
            >
              <AlertCircle className="h-3.5 w-3.5 text-agri-olive" aria-hidden="true" />
              <span>Showing core categories — retry live sync</span>
              <RefreshCw className="h-3 w-3" aria-hidden="true" />
            </button>
          ) : null}
        </div>

        <div className="mt-10">
          {loading ? (
            <LoadingSkeleton count={6} variant="category" />
          ) : (
            <div className="flex snap-x snap-mandatory gap-4 overflow-x-auto pb-4 sm:grid sm:grid-cols-2 sm:gap-6 sm:overflow-visible sm:pb-0 lg:grid-cols-12">
              {resolvedSlots.map((cat, idx) => {
                const isFeatured = idx < 2;
                if (isFeatured) {
                  return (
                    <button
                      key={cat.key}
                      type="button"
                      onClick={() =>
                        navigate(`/equipment?category=${encodeURIComponent(cat.slug)}`)
                      }
                      className="group relative flex w-[82vw] max-w-[320px] shrink-0 snap-start flex-col overflow-hidden rounded-xl border border-agri-border-strong bg-agri-forest text-left shadow-card transition-all duration-300 hover:-translate-y-0.5 hover:shadow-elevated focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-agri-forest sm:w-auto sm:max-w-none lg:col-span-6"
                    >
                      <div className="aspect-[4/3] w-full overflow-hidden lg:aspect-[16/10]">
                        <img
                          src={cat.imageUrl}
                          alt={cat.imageAlt}
                          loading="lazy"
                          decoding="async"
                          className="h-full w-full object-cover transition-transform duration-500 ease-out group-hover:scale-105"
                        />
                      </div>
                      <div
                        className="pointer-events-none absolute inset-0 bg-gradient-to-t from-agri-forest via-agri-forest/45 to-transparent"
                        aria-hidden="true"
                      />
                      <div className="absolute inset-x-0 bottom-0 p-5 text-white sm:p-6">
                        <div className="flex items-center justify-between gap-3">
                          <span className="font-display text-xs font-bold tracking-[0.14em] text-agri-lime">
                            CATEGORY {cat.indexLabel}
                          </span>
                          {typeof cat.equipmentCount === "number" ? (
                            <span className="rounded-sm border border-white/20 bg-white/10 px-2.5 py-0.5 text-[11px] font-semibold text-white">
                              {cat.equipmentCount}{" "}
                              {cat.equipmentCount === 1 ? "machine" : "machines"}
                            </span>
                          ) : null}
                        </div>
                        <div className="mt-2 flex items-end justify-between gap-4">
                          <div>
                            <h3 className="font-display text-xl font-bold text-white sm:text-2xl">
                              {cat.title}
                            </h3>
                            <p className="mt-1.5 line-clamp-2 max-w-md text-xs text-white/80 sm:text-sm">
                              {cat.description}
                            </p>
                          </div>
                          <span
                            className="inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-md border border-white/25 bg-white/10 text-agri-lime transition-colors group-hover:border-agri-lime group-hover:bg-agri-lime group-hover:text-agri-forest"
                            aria-hidden="true"
                          >
                            <ArrowUpRight className="h-5 w-5" />
                          </span>
                        </div>
                      </div>
                    </button>
                  );
                }

                return (
                  <div
                    key={cat.key}
                    className="w-[82vw] max-w-[320px] shrink-0 snap-start sm:w-auto sm:max-w-none lg:col-span-3"
                  >
                    <CategoryCard
                      title={cat.title}
                      description={cat.description}
                      imageUrl={cat.imageUrl}
                      imageAlt={cat.imageAlt}
                      equipmentCount={cat.equipmentCount}
                      onSelect={() =>
                        navigate(`/equipment?category=${encodeURIComponent(cat.slug)}`)
                      }
                      className="h-full"
                    />
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>
    </section>
  );
};
