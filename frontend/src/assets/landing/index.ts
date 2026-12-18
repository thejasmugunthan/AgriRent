import heroMachinery from "./hero-machinery.webp";
import farmerOperating from "./farmer-operating.webp";
import ownerDepot from "./owner-depot.webp";
import ctaFields from "./cta-fields.webp";
import catTractors from "./cat-tractors.webp";
import catHarvesters from "./cat-harvesters.webp";
import catCultivators from "./cat-cultivators.webp";
import catSeeders from "./cat-seeders.webp";
import catSprayers from "./cat-sprayers.webp";
import catIrrigation from "./cat-irrigation.webp";

export const landingMedia = {
  heroMachinery,
  farmerOperating,
  ownerDepot,
  ctaFields,
  categories: {
    tractors: catTractors,
    harvesters: catHarvesters,
    cultivators: catCultivators,
    seeders: catSeeders,
    sprayers: catSprayers,
    irrigation: catIrrigation,
  },
} as const;
