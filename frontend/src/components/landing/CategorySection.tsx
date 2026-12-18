import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { AlertCircle, RefreshCw } from "lucide-react";
import { CategoryCard } from "@/components/ui/CategoryCard";
import { SectionHeading } from "@/components/ui/SectionHeading";
import { LoadingSkeleton } from "@/components/ui/LoadingSkeleton";
import { landingMedia } from "@/assets/landing";
import { fetchCategories } from "@/services/marketplaceApi";
import type { EquipmentCategory } from "@/types/marketplace";
import { useScrollReveal } from "@/hooks/useScrollReveal";

interface CategorySlot {
  key: string;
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
    title: "Irrigation Equipment",
    slug: "irrigation-pumps",
    matchSlugs: ["irrigation-pumps", "irrigation-equipment"],
    description:
      "Pumps, sprinkler sets, and field irrigation equipment for dependable water delivery.",
    imageUrl: landingMedia.categories.irrigation,
    imageAlt: "Agricultural sprinkler and drip irrigation lines watering green crops",
  },
];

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
            <div className="flex snap-x snap-mandatory gap-5 overflow-x-auto pb-4 sm:grid sm:grid-cols-2 sm:overflow-visible sm:pb-0 lg:grid-cols-3">
              {resolvedSlots.map((cat) => (
                <div
                  key={cat.key}
                  className="w-[82vw] max-w-[320px] shrink-0 snap-start sm:w-auto sm:max-w-none"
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
                  />
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </section>
  );
};
