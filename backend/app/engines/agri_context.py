from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from pydantic import Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.engines.tables import (
    Crop,
    CropOperation,
    District,
    EquipmentCategory,
    OperationEquipmentCategory,
    State,
)
from app.schemas.intelligence_common import CamelModel


@dataclass(frozen=True)
class RegionalProfile:
    state_code: str
    state_name: str
    seasons: tuple[dict[str, str], ...]
    mechanization_notes: tuple[str, ...]
    seeded_districts: tuple[str, ...]
    district_notes: dict[str, str]
    sau_reference: str


@dataclass(frozen=True)
class _OperationTemplate:
    phase: Literal["LAND_PREP", "SOWING", "MAINTENANCE", "HARVEST_POST_HARVEST"]
    operation_name: str
    operation_code: str
    recommended_equipment: tuple[str, ...]
    expected_operation_duration: str
    safety_instructions: tuple[str, ...]
    suggested_rental_model: Literal["HOURLY_WITH_DRIVER", "DAILY_WITHOUT_DRIVER", "HOURLY_OR_DAILY"]
    rental_model_rationale: str


@dataclass(frozen=True)
class _CropGuidanceTemplate:
    crop_key: str
    crop_name: str
    aliases: tuple[str, ...]
    default_season: str
    state_seasons: dict[str, str]
    sowing_period: str
    soil_suitability: str
    irrigation_requirements: str
    crop_growth_stage: tuple[str, ...]
    operations: tuple[_OperationTemplate, ...]
    guidance_source: str


_REGIONAL_PROFILES: dict[str, RegionalProfile] = {
    "KA": RegionalProfile(
        state_code="KA",
        state_name="Karnataka",
        seasons=(
            {
                "name": "Mungaru (Kharif)",
                "window": "June - September",
                "focus": "Monsoon sowing, wet paddy puddling in Cauvery/Tungabhadra basins, ragi/maize/groundnut seeding, and interculture.",
            },
            {
                "name": "Hingaru (Rabi)",
                "window": "October - February",
                "focus": "Post-monsoon pulses, sorghum, cotton picking, and irrigated paddy harvesting.",
            },
            {
                "name": "Summer / Zaid",
                "window": "March - May",
                "focus": "Deep summer ploughing, laser land leveling, and irrigated horticulture/plantation spraying.",
            },
        ),
        mechanization_notes=(
            "Wetland rotavators, paddy transplanters, and combine harvesters see concentrated demand in Mandya, Mysuru, Raichur, Ballari, and Shivamogga.",
            "Dryland belts (Dharwad, Belagavi, Kalaburagi, Vijayapura) rely on seed drills, cultivators, deep ploughs, and sugarcane harvesters.",
            "Plantation & orchard belts (Hassan, Shivamogga, Tumakuru, Bengaluru Rural) use mini/orchard tractors, pit diggers, and high-clearance/air-blast sprayers.",
        ),
        seeded_districts=(
            "Ballari",
            "Belagavi",
            "Bengaluru Rural",
            "Bengaluru Urban",
            "Dharwad",
            "Hassan",
            "Kalaburagi",
            "Mandya",
            "Mysuru",
            "Raichur",
            "Shivamogga",
            "Tumakuru",
            "Vijayapura",
        ),
        district_notes={
            "mandya": "Cauvery canal-irrigated paddy and sugarcane belt; high seasonal demand for wetland rotavators, paddy transplanters, and combine harvesters.",
            "mysuru": "Mixed paddy, ragi, banana, pulses, and orchard zone; tractors, rotavators, and sprayers are commonly utilized.",
            "raichur": "Tungabhadra irrigated rice and cotton belt; laser land levelers, combine harvesters, and sprayers are key.",
            "ballari": "Irrigated paddy, maize, and cotton belt requiring deep ploughing, puddling, and harvesting machinery.",
            "belagavi": "Major sugarcane, maize, and turmeric zone; heavy-duty tractors, rotavators, and sugarcane harvesters are relevant.",
            "dharwad": "Rainfed/semi-irrigated pulses, cotton, and groundnut belt suited to seed drills and inter-row cultivators.",
            "hassan": "Potato/vegetables, maize, coconut, and plantation transition zone; mini tractors, sprayers, and ridge-forming tillage tools fit smaller plots.",
            "tumakuru": "Major ragi, groundnut, coconut, and arecanut belt; seed drills, cultivators, post-hole diggers, and sprayers are commonly used.",
            "shivamogga": "Malnad-transition paddy, arecanut, maize, and banana zone; compact tractors, puddling rotavators, and power sprayers are widely needed.",
        },
        sau_reference="UAS Bengaluru / UAS Dharwad & district KVKs",
    ),
    "TN": RegionalProfile(
        state_code="TN",
        state_name="Tamil Nadu",
        seasons=(
            {
                "name": "Kuruvai",
                "window": "June - September",
                "focus": "Short-duration Cauvery delta paddy land prep, puddling, and transplanting.",
            },
            {
                "name": "Samba / Thaladi",
                "window": "August - January",
                "focus": "Main monsoon paddy crop, turmeric/banana maintenance, crop protection spraying, and peak combine harvesting.",
            },
            {
                "name": "Navarai / Kodai",
                "window": "December - May",
                "focus": "Irrigated groundnut, maize, cotton, pulses, and summer tillage / residue baling.",
            },
        ),
        mechanization_notes=(
            "Cauvery delta districts (Thanjavur, Tiruchirappalli) rely heavily on paddy transplanters, wet rotavators, combine harvesters, and straw balers.",
            "Western Kongu belt (Coimbatore, Erode, Salem) shows strong demand for tractors, cultivators, turmeric/sugarcane equipment, coconut/arecanut sprayers, and irrigation pumps.",
            "Southern and northern districts (Madurai, Tirunelveli, Vellore, Kancheepuram) combine tank-irrigated paddy with groundnut, banana, pulses, and cotton tillage.",
        ),
        seeded_districts=(
            "Chennai",
            "Coimbatore",
            "Erode",
            "Kancheepuram",
            "Madurai",
            "Salem",
            "Thanjavur",
            "Tiruchirappalli",
            "Tirunelveli",
            "Vellore",
        ),
        district_notes={
            "coimbatore": "Western agro-climatic zone with coconut, maize, cotton, groundnut, banana, and vegetables; tractors, rotavators, cultivators, and irrigation pumps are widely needed.",
            "thanjavur": "Core Cauvery delta paddy granary; wet puddling rotavators, paddy transplanters, combine harvesters, and straw balers dominate.",
            "erode": "Irrigated turmeric, sugarcane, banana, and paddy corridor; ridge/bed formers, deep ploughs, rotavators, and sprayers fit well.",
            "salem": "Mixed maize, cotton, pulses, and groundnut zone favoring multi-purpose tractors, cultivators, and sprayers.",
            "madurai": "Vaigai basin paddy, banana, pulses, and cotton belt; rotavators, seed drills, and sprayers are commonly used.",
            "tiruchirappalli": "Delta transition and irrigated paddy/banana belt; transplanters, harvesters, and haulage trailers are relevant.",
        },
        sau_reference="TNAU (Tamil Nadu Agricultural University) & district KVKs",
    ),
    "KL": RegionalProfile(
        state_code="KL",
        state_name="Kerala",
        seasons=(
            {
                "name": "Virippu (Autumn)",
                "window": "April/May - September",
                "focus": "Southwest monsoon paddy cultivation and drainage pumping in wetland basins.",
            },
            {
                "name": "Mundakan (Winter)",
                "window": "September/October - January/February",
                "focus": "Main paddy season across midlands and Palakkad plains, alongside banana and vegetable intercropping.",
            },
            {
                "name": "Puncha (Summer)",
                "window": "December/January - March/April",
                "focus": "Below-sea-level Kuttanad and Kole wetland paddy cycles requiring dewatering pumps and lightweight harvesters.",
            },
        ),
        mechanization_notes=(
            "Smallholder plot sizes and wet soils in Alappuzha (Kuttanad) and Thrissur (Kole) favor compact/mini tractors, lightweight rotavators, and drainage pumps over heavy 4WD units.",
            "Palakkad gap acts as Kerala's primary broad-acre paddy bowl suitable for standard tractors, transplanters, and combine harvesters.",
            "Midland and high-range belts (Thrissur, Kozhikode, Kannur, Wayanad, Idukki) cultivate coconut, arecanut, banana, and vegetables where compact machinery, brush cutters, and high-pressure sprayers fit best.",
        ),
        seeded_districts=(
            "Alappuzha",
            "Ernakulam",
            "Idukki",
            "Kannur",
            "Kozhikode",
            "Palakkad",
            "Thiruvananthapuram",
            "Thrissur",
            "Wayanad",
        ),
        district_notes={
            "palakkad": "Primary broad-acre paddy belt of Kerala; standard tractors, wet rotavators, paddy transplanters, and combine harvesters operate effectively.",
            "alappuzha": "Kuttanad below-sea-level wetland paddy zone; dewatering irrigation pumps and lightweight/track-compatible harvesters are critical.",
            "thrissur": "Kole wetland paddy, coconut, arecanut, and banana zone; compact tractors, rotavators, and drainage pumps are recommended.",
            "idukki": "High-slope spice and plantation terrain; heavy 4WD tractors and wide combine harvesters are generally unsuitable—verify parcel slope locally.",
            "wayanad": "High-altitude mixed paddy, banana, and plantation zone; compact machinery and sprayers require site-specific slope verification.",
        },
        sau_reference="KAU (Kerala Agricultural University) & district KVKs",
    ),
}

_CROP_GUIDANCE_TEMPLATES: tuple[_CropGuidanceTemplate, ...] = (
    _CropGuidanceTemplate(
        crop_key="paddy",
        crop_name="Paddy (Rice)",
        aliases=("paddy", "rice", "nellu", "bhatta"),
        default_season="Kharif / Rabi / Summer (irrigated)",
        state_seasons={
            "KA": "Mungaru (Kharif) & Hingaru/Summer (irrigated command areas)",
            "TN": "Kuruvai, Samba/Thaladi & Navarai",
            "KL": "Virippu (Autumn), Mundakan (Winter) & Puncha (Summer)",
        },
        sowing_period="General regional guidance: aligned with monsoon onset or canal water release (typically June-August for main Kharif/Virippu/Kuruvai; September-December for Rabi/Samba/Mundakan). Confirm exact transplanting window with local KVK.",
        soil_suitability="Clay, clay-loam, and alluvial wetland soils with good water-holding capacity and low percolation.",
        irrigation_requirements="High water demand; maintain shallow standing water during vegetative/reproductive stages and drain 10-14 days before harvest per ICAR/SAU water management advisories.",
        crop_growth_stage=(
            "Land preparation & nursery raising",
            "Transplanting / direct seeding & active tillering",
            "Panicle initiation, flowering & grain filling",
            "Physiological maturity, harvesting & post-harvest residue management",
        ),
        operations=(
            _OperationTemplate(
                phase="LAND_PREP",
                operation_name="Primary Tillage & Wet Puddling",
                operation_code="PUDDLING",
                recommended_equipment=("4WD Tractor (45-55 HP)", "Wetland Rotavator", "Laser Land Leveler"),
                expected_operation_duration="General guidance: ~1.5-2.5 hours/acre for puddling depending on soil compaction and plot size.",
                safety_instructions=(
                    "Inspect PTO shaft shields and cage-wheel/tyre lugs before entering flooded plots.",
                    "Maintain slow turning speeds near wet field bunds to prevent tractor rollover.",
                ),
                suggested_rental_model="HOURLY_WITH_DRIVER",
                rental_model_rationale="Wetland puddling requires experienced operator control of depth and bund clearance; hourly billing with driver avoids idle-time overhead on small plots.",
            ),
            _OperationTemplate(
                phase="SOWING",
                operation_name="Mechanical Paddy Transplanting / Direct Seeding",
                operation_code="TRANSPLANTING",
                recommended_equipment=("Paddy Transplanter (Walk-behind / Ride-on)", "Drum Seeder"),
                expected_operation_duration="General guidance: ~1.5-3.0 hours/acre for walk-behind transplanters; faster for ride-on units.",
                safety_instructions=(
                    "Keep hands clear of planting fingers/forks while machine is engaged.",
                    "Ensure uniform puddled soil settling before operating transplanter.",
                ),
                suggested_rental_model="HOURLY_WITH_DRIVER",
                rental_model_rationale="Transplanters require trained operator calibration for hill spacing and seedling mat feed; hourly with driver is generally preferred.",
            ),
            _OperationTemplate(
                phase="MAINTENANCE",
                operation_name="Cono-Weeding, Spraying & Dewatering",
                operation_code="CROP_PROTECTION",
                recommended_equipment=("Power Sprayer", "Irrigation / Dewatering Pump", "Power Weeder"),
                expected_operation_duration="General guidance: ~0.5-1.5 hours/acre for spraying; continuous hours/day for pumping.",
                safety_instructions=(
                    "Wear gloves, mask, and eye protection during spraying; avoid spraying against wind.",
                    "Use proper earthing and dry footing around electric/diesel irrigation pumps.",
                ),
                suggested_rental_model="DAILY_WITHOUT_DRIVER",
                rental_model_rationale="Pumps and portable sprayers are typically operated by the farmer across one or more days without needing a dedicated tractor driver.",
            ),
            _OperationTemplate(
                phase="HARVEST_POST_HARVEST",
                operation_name="Combine Harvesting & Straw Baling",
                operation_code="HARVESTING",
                recommended_equipment=("Track / Wheel Combine Harvester", "Straw Baler", "Haulage Trailer"),
                expected_operation_duration="General guidance: ~1.0-1.5 hours/acre for combine harvesting depending on lodging and moisture.",
                safety_instructions=(
                    "Keep bystanders at least 10m away from header reel and grain auger.",
                    "Use track-type harvesters in soft/waterlogged Kuttanad or delta soils to prevent bogging.",
                ),
                suggested_rental_model="HOURLY_WITH_DRIVER",
                rental_model_rationale="Combine harvesters are high-value specialized machines requiring skilled operators; hourly with driver is the standard regional model.",
            ),
        ),
        guidance_source="ICAR-NRRI / UAS Bengaluru / TNAU / KAU & KVK general mechanization guidance",
    ),
    _CropGuidanceTemplate(
        crop_key="ragi",
        crop_name="Ragi (Finger Millet)",
        aliases=("ragi", "finger millet", "kelvaragu"),
        default_season="Kharif (rainfed) & Rabi/Summer (irrigated)",
        state_seasons={
            "KA": "Mungaru (main rainfed Kharif) & Hingaru/Summer (irrigated)",
            "TN": "Adi Pattam (June-July) & Margazhi Pattam (Dec-Jan)",
            "KL": "Rainfed midland / upland pockets (limited acreage)",
        },
        sowing_period="General regional guidance: typically sown with onset of Kharif rains (June-August) or under irrigated winter/summer windows per UAS/TNAU/KVK advisories.",
        soil_suitability="Red loamy, sandy loam, and well-drained alluvial soils; avoid waterlogged heavy clays.",
        irrigation_requirements="Drought-hardy rainfed crop; 2-3 supplemental irrigations at tillering and flowering if dry spells occur.",
        crop_growth_stage=(
            "Fine seedbed preparation",
            "Sowing / transplanting & early establishment",
            "Tillering & interculture weeding",
            "Earhead maturity, harvesting & threshing",
        ),
        operations=(
            _OperationTemplate(
                phase="LAND_PREP",
                operation_name="Ploughing & Fine Seedbed Preparation",
                operation_code="LAND_PREP",
                recommended_equipment=("Tractor (35-45 HP)", "Cultivator", "Rotavator"),
                expected_operation_duration="General guidance: ~1.0-2.0 hours/acre for cultivator + rotavator pass.",
                safety_instructions=("Check hydraulic three-point linkage pins and PTO guard before fieldwork.",),
                suggested_rental_model="HOURLY_WITH_DRIVER",
                rental_model_rationale="Short-duration tillage on smallholder ragi plots is most economical on an hourly-with-driver basis.",
            ),
            _OperationTemplate(
                phase="SOWING",
                operation_name="Line Sowing / Seed Drilling",
                operation_code="SOWING",
                recommended_equipment=("Multi-crop Seed Drill", "Tractor (35-45 HP)"),
                expected_operation_duration="General guidance: ~1.0-1.5 hours/acre.",
                safety_instructions=("Never adjust seed metering tubes while tractor is in motion.",),
                suggested_rental_model="HOURLY_WITH_DRIVER",
                rental_model_rationale="Requires steady tractor speed and row alignment; hourly with driver is preferred.",
            ),
            _OperationTemplate(
                phase="MAINTENANCE",
                operation_name="Inter-row Weeding & Earthing Up",
                operation_code="INTERCULTURE",
                recommended_equipment=("Power Weeder", "Mini Tractor with Inter-cultivator"),
                expected_operation_duration="General guidance: ~1.5-2.5 hours/acre.",
                safety_instructions=("Keep guards fitted on rotary weeding tines and wear closed footwear.",),
                suggested_rental_model="DAILY_WITHOUT_DRIVER",
                rental_model_rationale="Walk-behind power weeders are easy for farm labor to run across a full day.",
            ),
            _OperationTemplate(
                phase="HARVEST_POST_HARVEST",
                operation_name="Reaping & Mechanical Threshing",
                operation_code="THRESHING",
                recommended_equipment=("Multi-crop Thresher", "Reaper", "Haulage Trailer"),
                expected_operation_duration="General guidance: ~1.5-2.5 hours/acre for reaping/threshing.",
                safety_instructions=(
                    "Do not feed crop bundles into thresher drum with loose clothing or bare hands near intake.",
                    "Ensure belt/pulley guards are intact.",
                ),
                suggested_rental_model="HOURLY_WITH_DRIVER",
                rental_model_rationale="Threshers and reapers are typically hired hourly with operator support during peak harvest.",
            ),
        ),
        guidance_source="ICAR-IIMR / UAS Bengaluru (AICRP Small Millets) / TNAU & KVK general guidance",
    ),
    _CropGuidanceTemplate(
        crop_key="maize",
        crop_name="Maize",
        aliases=("maize", "corn", "makka"),
        default_season="Kharif & Rabi / Summer",
        state_seasons={
            "KA": "Mungaru (Kharif) & Hingaru (Rabi irrigated)",
            "TN": "Adi Pattam (Kharif), Purattasi (Rabi) & Thaipattam",
            "KL": "Limited midland/upland irrigated pockets",
        },
        sowing_period="General regional guidance: Kharif sowing follows monsoon onset (June-July); Rabi/irrigated sowing typically falls in October-December per SAU/KVK calendars.",
        soil_suitability="Well-drained sandy loam to medium black/red loam soils with neutral pH; sensitive to waterlogging.",
        irrigation_requirements="Moderate; critical stages are knee-high, tasseling/silking, and grain filling.",
        crop_growth_stage=(
            "Deep tillage & ridge/furrow formation",
            "Precision planting & emergence",
            "Interculture, earthing-up & pest protection (FAW management)",
            "Cob harvesting & shelling",
        ),
        operations=(
            _OperationTemplate(
                phase="LAND_PREP",
                operation_name="Deep Ploughing & Harrowing",
                operation_code="LAND_PREP",
                recommended_equipment=("Tractor (45-55 HP)", "Disc/MB Plough", "Rotavator"),
                expected_operation_duration="General guidance: ~1.5-2.0 hours/acre.",
                safety_instructions=("Verify ballast weights and brake balance on sloped fields.",),
                suggested_rental_model="HOURLY_WITH_DRIVER",
                rental_model_rationale="Primary tillage requires high-HP tractor operation; hourly with driver is standard.",
            ),
            _OperationTemplate(
                phase="SOWING",
                operation_name="Ridge & Furrow Maize Planter Sowing",
                operation_code="SOWING",
                recommended_equipment=("Pneumatic / Inclined-plate Maize Planter", "Seed-cum-Fertilizer Drill"),
                expected_operation_duration="General guidance: ~1.0-1.5 hours/acre.",
                safety_instructions=("Verify PTO/chain drive guards before loading seed hoppers.",),
                suggested_rental_model="HOURLY_WITH_DRIVER",
                rental_model_rationale="Precision planters require calibrated row spacing and operator familiarity.",
            ),
            _OperationTemplate(
                phase="MAINTENANCE",
                operation_name="Interculture, Earthing-Up & Spraying",
                operation_code="CROP_PROTECTION",
                recommended_equipment=("Power Sprayer / Boom Sprayer", "Inter-row Cultivator"),
                expected_operation_duration="General guidance: ~0.5-1.5 hours/acre for spraying; ~1.5 hours/acre for earthing up.",
                safety_instructions=("Use full PPE during whorl spraying; calibrate nozzle pressure to avoid drift.",),
                suggested_rental_model="DAILY_WITHOUT_DRIVER",
                rental_model_rationale="Portable sprayers and interculture tools suit daily self-operated rental across multi-acre plots.",
            ),
            _OperationTemplate(
                phase="HARVEST_POST_HARVEST",
                operation_name="Maize Shelling & Stover Shredding",
                operation_code="THRESHING",
                recommended_equipment=("Maize Sheller", "Combine Harvester (Maize Header)", "Haulage Trailer"),
                expected_operation_duration="General guidance: ~1.0-2.0 hours/acre for shelling/harvesting.",
                safety_instructions=("Keep hands clear of shelling cylinder feed chute; secure trailer hitch pins.",),
                suggested_rental_model="HOURLY_WITH_DRIVER",
                rental_model_rationale="PTO-driven shellers and harvesters are commonly hired hourly with an operator.",
            ),
        ),
        guidance_source="ICAR-IIMR / UAS / TNAU & KVK general mechanization guidance",
    ),
    _CropGuidanceTemplate(
        crop_key="sugarcane",
        crop_name="Sugarcane",
        aliases=("sugarcane", "sugar cane", "kabbu", "karumbu"),
        default_season="Adsali / Suru / Eksali (12-18 month crop)",
        state_seasons={
            "KA": "Main planting (Jan-Mar / Jul-Aug) & Adsali",
            "TN": "Main season (Dec-May) & Special season (Jun-Jul)",
            "KL": "Palakkad / Idukki pockets (Dec-Feb planting)",
        },
        sowing_period="General regional guidance: main planting typically occurs in winter-spring or early monsoon windows depending on command area schedules; consult local sugar mill / KVK.",
        soil_suitability="Deep, well-drained clay loam to medium black soils rich in organic matter.",
        irrigation_requirements="High water requirement across formative and grand growth phases; drip/furrow irrigation recommended.",
        crop_growth_stage=(
            "Deep subsoiling & trench/ridge formation",
            "Sett planting",
            "Earthing-up, detrashing & interculture",
            "Cane harvesting, haulage & ratoon/trash management",
        ),
        operations=(
            _OperationTemplate(
                phase="LAND_PREP",
                operation_name="Deep Subsoiling & Ridge/Trench Making",
                operation_code="LAND_PREP",
                recommended_equipment=("Heavy Duty 4WD Tractor (55+ HP)", "Subsoiler / MB Plough", "Ridger"),
                expected_operation_duration="General guidance: ~2.0-3.5 hours/acre for deep ploughing and trenching.",
                safety_instructions=("Use 4WD/ballast weights for deep draft implements; check hydraulic hose integrity.",),
                suggested_rental_model="HOURLY_WITH_DRIVER",
                rental_model_rationale="High-draft subsoiling requires heavy-duty tractors and skilled operators.",
            ),
            _OperationTemplate(
                phase="SOWING",
                operation_name="Mechanical Sett Planting",
                operation_code="PLANTING",
                recommended_equipment=("Sugarcane Cutter Planter", "4WD Tractor"),
                expected_operation_duration="General guidance: ~2.0-3.0 hours/acre.",
                safety_instructions=("Keep fingers clear of sett cutting blades while PTO is active.",),
                suggested_rental_model="HOURLY_WITH_DRIVER",
                rental_model_rationale="Cutter planters require synchronized tractor speed and trained operator handling.",
            ),
            _OperationTemplate(
                phase="MAINTENANCE",
                operation_name="Inter-row Earthing-Up & Irrigation",
                operation_code="INTERCULTURE",
                recommended_equipment=("Mini / Narrow-track Tractor", "Rotary Weeder", "Irrigation Pump"),
                expected_operation_duration="General guidance: ~1.5-2.5 hours/acre for interculture.",
                safety_instructions=("Ensure narrow-track tyres fit row spacing without damaging cane stools.",),
                suggested_rental_model="HOURLY_OR_DAILY",
                rental_model_rationale="Mini tractors are hired hourly with driver for earthing-up; irrigation pumps are rented daily without driver.",
            ),
            _OperationTemplate(
                phase="HARVEST_POST_HARVEST",
                operation_name="Sugarcane Harvesting, Haulage & Trash Shredding",
                operation_code="HARVESTING",
                recommended_equipment=("Sugarcane Harvester", "Trash Shredder / Mulcher", "Heavy Haulage Trailer"),
                expected_operation_duration="General guidance: ~1.5-2.5 hours/acre for mechanical harvesting; multi-day for haulage.",
                safety_instructions=(
                    "Maintain safe clearance around topper/base-cutter blades and elevator discharge.",
                    "Do not overload trailers on rural roads; verify trailer brakes and reflectors.",
                ),
                suggested_rental_model="DAILY_WITHOUT_DRIVER",
                rental_model_rationale="While harvesters are hourly with operator, haulage trailers and trash shredders are often booked daily across harvest schedules.",
            ),
        ),
        guidance_source="ICAR-SBI (Sugarcane Breeding Institute) / UAS / TNAU & KVK general guidance",
    ),
    _CropGuidanceTemplate(
        crop_key="groundnut",
        crop_name="Groundnut",
        aliases=("groundnut", "peanut", "kadale", "verkadalai"),
        default_season="Kharif (rainfed) & Rabi/Summer (irrigated)",
        state_seasons={
            "KA": "Mungaru (Kharif) & Summer irrigated",
            "TN": "Adi Pattam (Jun-Jul) & Margazhi/Thai Pattam (Dec-Jan)",
            "KL": "Palakkad / sandy loam pockets",
        },
        sowing_period="General regional guidance: Kharif sowing with monsoon onset (June-July); irrigated Rabi/Summer sowing in December-January per SAU/KVK calendars.",
        soil_suitability="Well-drained sandy loam and friable red loamy soils (essential for peg penetration and pod development).",
        irrigation_requirements="Moderate; critical at pegging and pod-filling stages; avoid excess moisture at maturity.",
        crop_growth_stage=(
            "Friable seedbed preparation",
            "Precision seed drilling",
            "Interculture, gypsum application & plant protection",
            "Pod digging/stripping & decortication",
        ),
        operations=(
            _OperationTemplate(
                phase="LAND_PREP",
                operation_name="Cultivator & Rotavator Seedbed Prep",
                operation_code="LAND_PREP",
                recommended_equipment=("Tractor (35-45 HP)", "Cultivator", "Rotavator"),
                expected_operation_duration="General guidance: ~1.0-1.8 hours/acre.",
                safety_instructions=("Lock implement transport pins before road transit.",),
                suggested_rental_model="HOURLY_WITH_DRIVER",
                rental_model_rationale="Short tillage windows make hourly-with-driver practical.",
            ),
            _OperationTemplate(
                phase="SOWING",
                operation_name="Groundnut Seed Drill Sowing",
                operation_code="SOWING",
                recommended_equipment=("Groundnut / Multi-crop Seed Drill", "Tractor (35-45 HP)"),
                expected_operation_duration="General guidance: ~1.0-1.5 hours/acre.",
                safety_instructions=("Check seed metering plates to avoid crushing kernels.",),
                suggested_rental_model="HOURLY_WITH_DRIVER",
                rental_model_rationale="Uniform row spacing and depth require experienced tractor operation.",
            ),
            _OperationTemplate(
                phase="MAINTENANCE",
                operation_name="Interculture & Foliar Spraying",
                operation_code="CROP_PROTECTION",
                recommended_equipment=("Power Weeder", "Power / Knapsack Sprayer"),
                expected_operation_duration="General guidance: ~0.5-1.0 hours/acre for spraying.",
                safety_instructions=("Avoid soil disturbance after pegging begins; wear PPE during spraying.",),
                suggested_rental_model="DAILY_WITHOUT_DRIVER",
                rental_model_rationale="Sprayers and light weeders are best rented daily without driver.",
            ),
            _OperationTemplate(
                phase="HARVEST_POST_HARVEST",
                operation_name="Groundnut Digging & Pod Stripping",
                operation_code="HARVESTING",
                recommended_equipment=("Tractor-mounted Groundnut Digger", "Pod Stripper / Thresher"),
                expected_operation_duration="General guidance: ~1.5-2.0 hours/acre for digging.",
                safety_instructions=("Keep clear of shaker chains and PTO shafts during pod stripping.",),
                suggested_rental_model="HOURLY_WITH_DRIVER",
                rental_model_rationale="Digger-shakers and PTO strippers require tractor operator coordination.",
            ),
        ),
        guidance_source="ICAR-DGR / UAS / TNAU & KVK general mechanization guidance",
    ),
    _CropGuidanceTemplate(
        crop_key="cotton",
        crop_name="Cotton",
        aliases=("cotton", "hatti", "paruthi"),
        default_season="Kharif (rainfed/irrigated) & Winter irrigated",
        state_seasons={
            "KA": "Mungaru (Kharif) in black/red soil belts",
            "TN": "Winter irrigated (Aug-Sep) & Summer irrigated (Feb-Mar)",
            "KL": "Palakkad border dryland pockets",
        },
        sowing_period="General regional guidance: Kharif sowing typically follows early monsoon rains (June-August); Tamil Nadu winter-irrigated cotton is sown August-September per TNAU/KVK guidance.",
        soil_suitability="Deep black cotton soils (Vertisols) and well-drained medium loamy soils.",
        irrigation_requirements="Moderate; sensitive to waterlogging; critical irrigation at squaring, flowering, and boll development.",
        crop_growth_stage=(
            "Deep summer ploughing & ridge-furrow prep",
            "Row planting",
            "Inter-row cultivation & bollworm/sucking-pest spraying",
            "Picking & cotton stalk shredding",
        ),
        operations=(
            _OperationTemplate(
                phase="LAND_PREP",
                operation_name="Deep Ploughing & Ridge-Furrow Prep",
                operation_code="LAND_PREP",
                recommended_equipment=("Tractor (45-55 HP)", "MB/Disc Plough", "Ridger"),
                expected_operation_duration="General guidance: ~1.5-2.5 hours/acre.",
                safety_instructions=("Ensure proper tyre inflation and wheel track alignment on black soils.",),
                suggested_rental_model="HOURLY_WITH_DRIVER",
                rental_model_rationale="Heavy tillage in black cotton soils requires skilled operator control.",
            ),
            _OperationTemplate(
                phase="SOWING",
                operation_name="Precision Cotton Planting",
                operation_code="SOWING",
                recommended_equipment=("Cotton / Multi-crop Planter", "Seed Drill"),
                expected_operation_duration="General guidance: ~1.0-1.5 hours/acre.",
                safety_instructions=("Verify planter depth wheels before starting.",),
                suggested_rental_model="HOURLY_WITH_DRIVER",
                rental_model_rationale="Row-crop planters perform best with experienced drivers.",
            ),
            _OperationTemplate(
                phase="MAINTENANCE",
                operation_name="Interculture & High-Clearance Spraying",
                operation_code="CROP_PROTECTION",
                recommended_equipment=("Power / Boom Sprayer", "Inter-row Cultivator"),
                expected_operation_duration="General guidance: ~0.5-1.0 hours/acre for spraying.",
                safety_instructions=("Use respirator/mask and protective clothing during pesticide spraying.",),
                suggested_rental_model="DAILY_WITHOUT_DRIVER",
                rental_model_rationale="Sprayers are used repeatedly across blocks and suit daily self-operated rental.",
            ),
            _OperationTemplate(
                phase="HARVEST_POST_HARVEST",
                operation_name="Cotton Stalk Shredding & Residue Incorporation",
                operation_code="RESIDUE_MGMT",
                recommended_equipment=("Cotton Stalk Shredder / Mulcher", "Rotavator"),
                expected_operation_duration="General guidance: ~1.5-2.0 hours/acre.",
                safety_instructions=("Keep bystanders clear of shredder discharge hood; wear eye protection.",),
                suggested_rental_model="HOURLY_WITH_DRIVER",
                rental_model_rationale="High-RPM PTO shredders require tractor operator supervision.",
            ),
        ),
        guidance_source="ICAR-CICR / UAS Dharwad / TNAU & KVK general mechanization guidance",
    ),
    _CropGuidanceTemplate(
        crop_key="banana",
        crop_name="Banana",
        aliases=("banana", "plantain", "bale", "vazhai"),
        default_season="Year-round (irrigated) with peak monsoon/winter planting",
        state_seasons={
            "KA": "Year-round irrigated (peak Jun-Aug & Jan-Feb)",
            "TN": "Wetland & gardenland (Feb-Apr, Aug-Sep)",
            "KL": "Nendran / Poovan (Apr-May & Sep-Oct)",
        },
        sowing_period="General regional guidance: planted year-round where assured irrigation exists, with major planting windows in pre-monsoon/monsoon and post-monsoon periods per ICAR-NRCB/SAU/KVK.",
        soil_suitability="Deep, fertile, well-drained loamy soils with good organic content; avoid poorly drained clays.",
        irrigation_requirements="High & frequent; drip irrigation or regular basin/furrow irrigation without stagnation.",
        crop_growth_stage=(
            "Deep ploughing & pit digging / trenching",
            "Sucker / tissue-culture planting",
            "Desuckering, earthing-up & foliar/bunch spraying",
            "Bunch harvesting, haulage & pseudostem shredding",
        ),
        operations=(
            _OperationTemplate(
                phase="LAND_PREP",
                operation_name="Deep Tillage & Pit Digging",
                operation_code="LAND_PREP",
                recommended_equipment=("Tractor (35-50 HP)", "Post-hole Digger / Auger", "Rotavator"),
                expected_operation_duration="General guidance: ~1.5-2.5 hours/acre for tillage; ~2-3 hours/acre for auger pitting.",
                safety_instructions=("Keep clear of rotating auger bit; verify no underground drip lines/cables before digging.",),
                suggested_rental_model="HOURLY_WITH_DRIVER",
                rental_model_rationale="Post-hole diggers and deep tillage require precise PTO and hydraulic control by a trained driver.",
            ),
            _OperationTemplate(
                phase="SOWING",
                operation_name="Furrow Opening & Planting Prep",
                operation_code="PLANTING",
                recommended_equipment=("Mini / Orchard Tractor", "Ridger / Furrow Opener"),
                expected_operation_duration="General guidance: ~1.0-1.5 hours/acre.",
                safety_instructions=("Maintain uniform row spacing for future interculture access.",),
                suggested_rental_model="HOURLY_WITH_DRIVER",
                rental_model_rationale="Quick row-opening operation suited to hourly hiring.",
            ),
            _OperationTemplate(
                phase="MAINTENANCE",
                operation_name="Inter-row Weeding, Earthing-Up & Spraying",
                operation_code="CROP_PROTECTION",
                recommended_equipment=("Mini / Orchard Tractor", "Power Sprayer", "Brush Cutter / Weeder"),
                expected_operation_duration="General guidance: ~1.0-2.0 hours/acre.",
                safety_instructions=("Avoid root-zone damage during interculture; use PPE when spraying.",),
                suggested_rental_model="DAILY_WITHOUT_DRIVER",
                rental_model_rationale="Brush cutters and power sprayers are easily operated by farm staff on a daily rental.",
            ),
            _OperationTemplate(
                phase="HARVEST_POST_HARVEST",
                operation_name="Bunch Haulage & Pseudostem Chopping",
                operation_code="RESIDUE_MGMT",
                recommended_equipment=("Haulage Trailer", "Biomass / Pseudostem Shredder"),
                expected_operation_duration="General guidance: ~1.5-2.5 hours/acre for shredding; daily for haulage.",
                safety_instructions=("Never reach into shredder hopper; pad trailer beds to prevent bunch bruising.",),
                suggested_rental_model="DAILY_WITHOUT_DRIVER",
                rental_model_rationale="Trailers and portable shredders are commonly needed across multi-day harvest cycles.",
            ),
        ),
        guidance_source="ICAR-NRCB (Tiruchirappalli) / TNAU / KAU / UAS & KVK general guidance",
    ),
    _CropGuidanceTemplate(
        crop_key="coconut",
        crop_name="Coconut",
        aliases=("coconut", "thengai", "tengu"),
        default_season="Perennial (year-round management; monsoon planting)",
        state_seasons={
            "KA": "Perennial; monsoon planting (Jun-Sep)",
            "TN": "Perennial; Jun-Jul & Dec-Jan planting",
            "KL": "Perennial; May-Jun & Sep-Oct planting",
        },
        sowing_period="General regional guidance: perennial plantation crop; new seedlings are typically planted at the onset of monsoon rains in well-drained pits per ICAR-CPCRI/SAU/KVK.",
        soil_suitability="Deep sandy loam, red loamy, coastal alluvial, and well-drained laterite soils.",
        irrigation_requirements="Moderate to high during dry summer months; basin/drip irrigation sustains nut yield.",
        crop_growth_stage=(
            "Pit digging & basin preparation",
            "Seedling planting & mulching",
            "Inter-palm tillage, green manuring & crown spraying",
            "Nut harvesting, dehusking & frond shredding",
        ),
        operations=(
            _OperationTemplate(
                phase="LAND_PREP",
                operation_name="Basin Opening & Pit Digging",
                operation_code="LAND_PREP",
                recommended_equipment=("Mini / Orchard Tractor", "Post-hole Digger", "Cultivator"),
                expected_operation_duration="General guidance: ~1.5-2.5 hours/acre.",
                safety_instructions=("Watch for shallow feeder roots when cultivating existing gardens.",),
                suggested_rental_model="HOURLY_WITH_DRIVER",
                rental_model_rationale="Orchard tractors and augers require careful maneuvering between palms.",
            ),
            _OperationTemplate(
                phase="SOWING",
                operation_name="Intercrop Seedbed Prep",
                operation_code="SOWING",
                recommended_equipment=("Mini / Orchard Tractor", "Rotavator"),
                expected_operation_duration="General guidance: ~1.0-1.5 hours/acre.",
                safety_instructions=("Maintain safe clearance from palm trunks.",),
                suggested_rental_model="HOURLY_WITH_DRIVER",
                rental_model_rationale="Short-duration inter-palm tillage is suited to hourly with driver.",
            ),
            _OperationTemplate(
                phase="MAINTENANCE",
                operation_name="High-Pressure Crown Spraying & Basin Irrigation",
                operation_code="CROP_PROTECTION",
                recommended_equipment=("High-Pressure Power Sprayer", "Irrigation Pump", "Brush Cutter"),
                expected_operation_duration="General guidance: ~1.5-3.0 hours/acre for spraying/weeding.",
                safety_instructions=("Use safety harness/non-conductive poles for tall palms; wear chemical PPE.",),
                suggested_rental_model="DAILY_WITHOUT_DRIVER",
                rental_model_rationale="Pumps, brush cutters, and sprayers are typically rented daily for plantation crews.",
            ),
            _OperationTemplate(
                phase="HARVEST_POST_HARVEST",
                operation_name="Frond Shredding & Nut Dehusking / Haulage",
                operation_code="RESIDUE_MGMT",
                recommended_equipment=("Chaff / Frond Shredder", "Coconut Dehusker", "Haulage Trailer"),
                expected_operation_duration="General guidance: ~2.0-3.0 hours/acre for frond shredding.",
                safety_instructions=("Wear heavy gloves and eye protection when feeding fibrous fronds into shredders.",),
                suggested_rental_model="DAILY_WITHOUT_DRIVER",
                rental_model_rationale="Processing and haulage equipment is typically utilized over full-day estate schedules.",
            ),
        ),
        guidance_source="ICAR-CPCRI (Kasaragod) / KAU / TNAU / UAS & KVK general guidance",
    ),
    _CropGuidanceTemplate(
        crop_key="arecanut",
        crop_name="Arecanut",
        aliases=("arecanut", "areca nut", "betel nut", "adike", "pakku"),
        default_season="Perennial (monsoon planting; winter/summer harvest)",
        state_seasons={
            "KA": "Perennial (Malnad/Maidan; Jun-Jul planting)",
            "TN": "Perennial (Western Ghats foothills)",
            "KL": "Perennial (May-Jun planting)",
        },
        sowing_period="General regional guidance: perennial plantation crop; seedlings are generally transplanted during May-July monsoon window in shaded pits per ICAR-CPCRI/KVK.",
        soil_suitability="Deep, well-drained gravelly laterite, red loam, and alluvial soils with good drainage.",
        irrigation_requirements="Regular irrigation during dry months (November-May); sensitive to waterlogging.",
        crop_growth_stage=(
            "Drainage trenching & pit preparation",
            "Seedling planting with shade crop",
            "Basin weeding, Bordeaux/nutrient spraying & irrigation",
            "Bunch harvesting, dehusking & drying",
        ),
        operations=(
            _OperationTemplate(
                phase="LAND_PREP",
                operation_name="Drainage Trenching & Pit Digging",
                operation_code="LAND_PREP",
                recommended_equipment=("Mini / Compact Tractor", "Post-hole Digger"),
                expected_operation_duration="General guidance: ~2.0-3.0 hours/acre (slope dependent).",
                safety_instructions=("Avoid heavy tractors on steep Malnad/Idukki slopes; check slope stability.",),
                suggested_rental_model="HOURLY_WITH_DRIVER",
                rental_model_rationale="Compact machinery in narrow palm rows requires skilled operator control.",
            ),
            _OperationTemplate(
                phase="SOWING",
                operation_name="Cover-Crop / Shade-Crop Prep",
                operation_code="PLANTING",
                recommended_equipment=("Power Tiller / Mini Rotavator",),
                expected_operation_duration="General guidance: ~1.5-2.0 hours/acre.",
                safety_instructions=("Maintain safe distance from irrigation channels.",),
                suggested_rental_model="DAILY_WITHOUT_DRIVER",
                rental_model_rationale="Power tillers/weeders are often operated by estate workers over a full day.",
            ),
            _OperationTemplate(
                phase="MAINTENANCE",
                operation_name="High-Pressure Canopy Spraying & Irrigation",
                operation_code="CROP_PROTECTION",
                recommended_equipment=("High-Pressure Power Sprayer", "Irrigation Pump", "Brush Cutter"),
                expected_operation_duration="General guidance: ~2.0-3.5 hours/acre for canopy spraying.",
                safety_instructions=("Ensure secure hose couplings under high pressure and wear full PPE.",),
                suggested_rental_model="DAILY_WITHOUT_DRIVER",
                rental_model_rationale="Spraying and pumping across multi-acre gardens are most practical on daily rentals.",
            ),
            _OperationTemplate(
                phase="HARVEST_POST_HARVEST",
                operation_name="Arecanut Dehusking & Leaf-Sheath Shredding",
                operation_code="THRESHING",
                recommended_equipment=("Arecanut Dehusker", "Biomass Shredder", "Trailer"),
                expected_operation_duration="General guidance: batch-based (hours/day depending on harvest volume).",
                safety_instructions=("Use insulated power supply for electric dehuskers and keep guards closed.",),
                suggested_rental_model="DAILY_WITHOUT_DRIVER",
                rental_model_rationale="Post-harvest dehusking is a batch activity suited to daily rental.",
            ),
        ),
        guidance_source="ICAR-CPCRI / UAS Shivamogga / KAU / TNAU & KVK general guidance",
    ),
    _CropGuidanceTemplate(
        crop_key="turmeric",
        crop_name="Turmeric",
        aliases=("turmeric", "arisina", "manjal"),
        default_season="Kharif / Monsoon planted (8-9 month crop)",
        state_seasons={
            "KA": "Mungaru (May-Jun planting; Jan-Mar harvest)",
            "TN": "Vaikasi Pattam (May-Jun planting; Jan-Mar harvest)",
            "KL": "April-May planting; Dec-Jan harvest",
        },
        sowing_period="General regional guidance: rhizomes are typically planted in April-June with pre-monsoon/early monsoon moisture per ICAR-IISR/TNAU/KVK.",
        soil_suitability="Well-drained sandy loam, clay loam, and friable red loamy soils rich in humus; zero tolerance for stagnation.",
        irrigation_requirements="Regular light irrigation (drip or furrow) until maturity; stop irrigation 3-4 weeks before digging.",
        crop_growth_stage=(
            "Deep ploughing & raised-bed / ridge-furrow formation",
            "Rhizome planting & mulching",
            "Earthing-up, weeding & foliar spraying",
            "Rhizome digging, boiling & curing/polishing",
        ),
        operations=(
            _OperationTemplate(
                phase="LAND_PREP",
                operation_name="Deep Tillage & Raised-Bed / Ridge Formation",
                operation_code="LAND_PREP",
                recommended_equipment=("Tractor (45-55 HP)", "Rotavator", "Raised Bed Former / Ridger"),
                expected_operation_duration="General guidance: ~2.0-3.0 hours/acre for fine tilth and bed forming.",
                safety_instructions=("Verify PTO shield and bed-former frame bolts before operation.",),
                suggested_rental_model="HOURLY_WITH_DRIVER",
                rental_model_rationale="Straight raised beds and uniform tilth require experienced tractor operation.",
            ),
            _OperationTemplate(
                phase="SOWING",
                operation_name="Furrow Opening for Rhizome Planting",
                operation_code="PLANTING",
                recommended_equipment=("Tractor with Ridger / Furrow Opener",),
                expected_operation_duration="General guidance: ~1.0-1.5 hours/acre.",
                safety_instructions=("Maintain uniform furrow depth for even emergence.",),
                suggested_rental_model="HOURLY_WITH_DRIVER",
                rental_model_rationale="Short-duration tractor pass best billed hourly with driver.",
            ),
            _OperationTemplate(
                phase="MAINTENANCE",
                operation_name="Inter-row Weeding, Earthing-Up & Spraying",
                operation_code="INTERCULTURE",
                recommended_equipment=("Power Weeder", "Power Sprayer"),
                expected_operation_duration="General guidance: ~1.5-2.0 hours/acre for weeding.",
                safety_instructions=("Avoid injuring shallow developing rhizomes during interculture.",),
                suggested_rental_model="DAILY_WITHOUT_DRIVER",
                rental_model_rationale="Walk-behind power weeders and sprayers are ideal for daily self-operated rental.",
            ),
            _OperationTemplate(
                phase="HARVEST_POST_HARVEST",
                operation_name="Rhizome Digging & Curing / Polishing",
                operation_code="HARVESTING",
                recommended_equipment=("Tractor-mounted Rhizome/Turmeric Digger", "Turmeric Polisher"),
                expected_operation_duration="General guidance: ~2.0-3.0 hours/acre for digging.",
                safety_instructions=("Inspect digger blade depth to avoid slicing rhizomes; guard polisher drum.",),
                suggested_rental_model="HOURLY_WITH_DRIVER",
                rental_model_rationale="Tractor-mounted diggers require skilled depth control; hourly with driver is preferred.",
            ),
        ),
        guidance_source="ICAR-IISR (Kozhikode) / TNAU / UAS & KVK general mechanization guidance",
    ),
    _CropGuidanceTemplate(
        crop_key="pulses",
        crop_name="Pulses",
        aliases=(
            "pulses",
            "chickpea",
            "chana",
            "bengal gram",
            "pigeon pea",
            "tur",
            "arhar",
            "black gram",
            "green gram",
            "moong",
            "urad",
            "horse gram",
        ),
        default_season="Kharif (Tur/Greengram/Blackgram) & Rabi (Chickpea/Rice-fallow)",
        state_seasons={
            "KA": "Mungaru (Tur/Moong/Urad) & Hingaru (Chickpea)",
            "TN": "Adi Pattam, Purattasi & Rice-fallow (Jan-Feb)",
            "KL": "Rice-fallow / upland pulses",
        },
        sowing_period="General regional guidance: Kharif pulses are sown June-July; Rabi/chickpea in October-November; rice-fallow pulses immediately after paddy harvest per ICAR-IIPR/KVK.",
        soil_suitability="Well-drained medium black, red loamy, and alluvial soils; avoid saline or waterlogged soils.",
        irrigation_requirements="Mostly rainfed/residual moisture; 1-2 protective irrigations at branching and pod formation boost stability.",
        crop_growth_stage=(
            "Conservation / minimal seedbed tillage",
            "Seed-cum-fertilizer drilling",
            "Interculture & pod-borer / disease spraying",
            "Harvesting & multi-crop threshing",
        ),
        operations=(
            _OperationTemplate(
                phase="LAND_PREP",
                operation_name="Cultivator / Harrow Seedbed Prep",
                operation_code="LAND_PREP",
                recommended_equipment=("Tractor (35-45 HP)", "Cultivator", "Rotavator"),
                expected_operation_duration="General guidance: ~1.0-1.5 hours/acre.",
                safety_instructions=("Check hydraulic lift linkage and tyre pressure before tillage.",),
                suggested_rental_model="HOURLY_WITH_DRIVER",
                rental_model_rationale="Fast single-pass tillage is economical on an hourly-with-driver basis.",
            ),
            _OperationTemplate(
                phase="SOWING",
                operation_name="Zero-Till / Seed-cum-Fertilizer Drilling",
                operation_code="SOWING",
                recommended_equipment=("Seed-cum-Fertilizer Drill", "Zero-Till Seed Drill"),
                expected_operation_duration="General guidance: ~1.0-1.5 hours/acre.",
                safety_instructions=("Calibrate seed metering before entering field; keep clear of drive chains.",),
                suggested_rental_model="HOURLY_WITH_DRIVER",
                rental_model_rationale="Seed drills require accurate tractor speed and row alignment.",
            ),
            _OperationTemplate(
                phase="MAINTENANCE",
                operation_name="Pod-Borer Spraying & Interculture",
                operation_code="CROP_PROTECTION",
                recommended_equipment=("Power / Knapsack Sprayer", "Inter-row Weeder"),
                expected_operation_duration="General guidance: ~0.5-1.0 hours/acre for spraying.",
                safety_instructions=("Wear mask, gloves, and goggles when spraying; observe re-entry intervals.",),
                suggested_rental_model="DAILY_WITHOUT_DRIVER",
                rental_model_rationale="Sprayers are best rented daily for flexible morning/evening application.",
            ),
            _OperationTemplate(
                phase="HARVEST_POST_HARVEST",
                operation_name="Reaping & Multi-Crop Threshing",
                operation_code="THRESHING",
                recommended_equipment=("Multi-crop Thresher", "Reaper / Combine Harvester"),
                expected_operation_duration="General guidance: ~1.0-2.0 hours/acre.",
                safety_instructions=("Adjust drum RPM lower for pulses to prevent seed splitting; guard PTO shaft.",),
                suggested_rental_model="HOURLY_WITH_DRIVER",
                rental_model_rationale="Threshers and harvesters are hired hourly with operator adjustment.",
            ),
        ),
        guidance_source="ICAR-IIPR / UAS Dharwad / TNAU & KVK general mechanization guidance",
    ),
    _CropGuidanceTemplate(
        crop_key="vegetables",
        crop_name="Vegetables",
        aliases=(
            "vegetables",
            "vegetable",
            "tomato",
            "onion",
            "potato",
            "brinjal",
            "okra",
            "chilli",
            "bhindi",
        ),
        default_season="Kharif, Rabi & Summer (irrigated year-round)",
        state_seasons={
            "KA": "Mungaru, Hingaru & Summer irrigated",
            "TN": "Adi, Purattasi & Thai Pattam",
            "KL": "Cool-season / Mundakan & irrigated homestead/commercial plots",
        },
        sowing_period="General regional guidance: staggered year-round planting where irrigation is available, avoiding peak heavy-rain waterlogging windows per ICAR-IIHR/SAU/KVK.",
        soil_suitability="Well-drained sandy loam to clay loam soils rich in organic matter with neutral pH.",
        irrigation_requirements="Frequent light irrigation (drip or micro-sprinkler preferred) for uniform fruit/tuber set.",
        crop_growth_stage=(
            "Fine tilth & raised-bed / ridge preparation",
            "Transplanting / direct seeding & mulching",
            "Interculture, staking & pest/disease spraying",
            "Staggered harvesting & sorting/haulage",
        ),
        operations=(
            _OperationTemplate(
                phase="LAND_PREP",
                operation_name="Fine Tilth & Raised-Bed / Mulch Laying",
                operation_code="LAND_PREP",
                recommended_equipment=("Mini / Compact Tractor", "Rotavator", "Raised Bed Former"),
                expected_operation_duration="General guidance: ~1.5-2.5 hours/acre.",
                safety_instructions=("Ensure PTO shield is locked; verify bed-former width matches drip lateral spacing.",),
                suggested_rental_model="HOURLY_WITH_DRIVER",
                rental_model_rationale="Raised-bed formation requires straight passes and experienced tractor control.",
            ),
            _OperationTemplate(
                phase="SOWING",
                operation_name="Vegetable Transplanter / Precision Seeding",
                operation_code="TRANSPLANTING",
                recommended_equipment=("Vegetable Transplanter", "Precision Planter"),
                expected_operation_duration="General guidance: ~1.5-2.5 hours/acre.",
                safety_instructions=("Keep hands clear of carousel cups while machine is moving.",),
                suggested_rental_model="HOURLY_WITH_DRIVER",
                rental_model_rationale="Mechanical transplanters require trained operator pace control.",
            ),
            _OperationTemplate(
                phase="MAINTENANCE",
                operation_name="Inter-row Weeding, Spraying & Drip Pumping",
                operation_code="CROP_PROTECTION",
                recommended_equipment=("Power Weeder", "Power Sprayer", "Irrigation Pump"),
                expected_operation_duration="General guidance: ~0.5-1.5 hours/acre for spraying/weeding.",
                safety_instructions=("Follow safe waiting periods after spraying; wear PPE.",),
                suggested_rental_model="DAILY_WITHOUT_DRIVER",
                rental_model_rationale="Frequent maintenance passes across small vegetable blocks suit daily self-operated rentals.",
            ),
            _OperationTemplate(
                phase="HARVEST_POST_HARVEST",
                operation_name="Tuber Digging (Potato/Onion) & Crate Haulage",
                operation_code="HARVESTING",
                recommended_equipment=("Potato/Onion Digger", "Mini Trailer / Loader"),
                expected_operation_duration="General guidance: ~1.5-2.5 hours/acre for digging; daily for haulage.",
                safety_instructions=("Set digger share depth carefully to avoid bruising/cutting tubers.",),
                suggested_rental_model="HOURLY_OR_DAILY",
                rental_model_rationale="Digger passes are hourly with driver; crate haulage trailers are daily without driver.",
            ),
        ),
        guidance_source="ICAR-IIHR (Bengaluru) / TNAU / KAU & KVK general mechanization guidance",
    ),
)

SUPPORTED_CROPS: tuple[str, ...] = tuple(t.crop_name for t in _CROP_GUIDANCE_TEMPLATES)

AGRONOMIC_DISCLAIMER = (
    "AgriRent provides equipment mechanization guidance only—not soil-lab fertilizer "
    "schedules, pesticide dosage prescriptions, or local water availability guarantees. "
    "Consult your district Krishi Vigyan Kendra (KVK) or State Agriculture Department for "
    "field-specific agronomic advice."
)


class CropCategoryGuide(CamelModel):
    category_id: int
    category_name: str
    category_slug: str
    is_recommended: bool
    priority: int


class CropOperationGuide(CamelModel):
    crop_operation_id: int
    operation_name: str
    operation_code: str
    sequence_order: int
    description: str | None = None
    equipment_categories: list[CropCategoryGuide] = Field(default_factory=list)


class CropMechanizationOperation(CamelModel):
    phase: Literal["LAND_PREP", "SOWING", "MAINTENANCE", "HARVEST_POST_HARVEST"]
    operation_name: str
    operation_code: str
    recommended_equipment: list[str]
    expected_operation_duration: str
    safety_instructions: list[str]
    suggested_rental_model: Literal["HOURLY_WITH_DRIVER", "DAILY_WITHOUT_DRIVER", "HOURLY_OR_DAILY"]
    rental_model_rationale: str


class CropRegionalGuidance(CamelModel):
    crop_key: str
    crop_name: str
    state_code: str
    state_name: str
    district: str | None = None
    guidance_scope: Literal["DISTRICT_CALIBRATED", "GENERAL_REGIONAL_GUIDANCE"]
    is_general_regional_guidance: bool
    season: str
    sowing_period: str
    soil_suitability: str
    irrigation_requirements: str
    crop_growth_stage: list[str]
    agricultural_operations: list[CropMechanizationOperation]
    guidance_source: str


class RegionalContextResponse(CamelModel):
    state_code: str
    state_name: str
    district: str | None = None
    district_covered: bool
    coverage_status: Literal[
        "DISTRICT_COVERED",
        "STATE_LEVEL_FALLBACK",
        "OUTSIDE_REGIONAL_CURATION",
    ]
    guidance_level: Literal[
        "DISTRICT_CALIBRATED",
        "GENERAL_REGIONAL_GUIDANCE",
        "OUTSIDE_REGIONAL_CURATION",
    ]
    seasons: list[dict[str, str]] = Field(default_factory=list)
    mechanization_notes: list[str] = Field(default_factory=list)
    district_note: str | None = None
    seeded_districts_in_db: list[str] = Field(default_factory=list)
    supported_crops: list[str] = Field(default_factory=lambda: list(SUPPORTED_CROPS))
    crop_resolved: str | None = None
    crop_guidance: CropRegionalGuidance | None = None
    crop_operations: list[CropOperationGuide] = Field(default_factory=list)
    citation_sources: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    uncertainty_disclosure: str
    agronomic_disclaimer: str = AGRONOMIC_DISCLAIMER


def _match_crop_template(crop_query: str) -> _CropGuidanceTemplate | None:
    q = crop_query.strip().lower()
    if not q:
        return None
    for tpl in _CROP_GUIDANCE_TEMPLATES:
        if q == tpl.crop_key or q == tpl.crop_name.lower() or any(
            alias in q or q in alias for alias in tpl.aliases
        ):
            return tpl
    return None


def _build_crop_guidance(
    tpl: _CropGuidanceTemplate,
    *,
    state_code: str,
    state_name: str,
    district: str | None,
    district_covered: bool,
) -> CropRegionalGuidance:
    is_general = not district_covered
    scope: Literal["DISTRICT_CALIBRATED", "GENERAL_REGIONAL_GUIDANCE"] = (
        "DISTRICT_CALIBRATED" if district_covered else "GENERAL_REGIONAL_GUIDANCE"
    )
    season_str = tpl.state_seasons.get(state_code, tpl.default_season)
    return CropRegionalGuidance(
        crop_key=tpl.crop_key,
        crop_name=tpl.crop_name,
        state_code=state_code,
        state_name=state_name,
        district=district,
        guidance_scope=scope,
        is_general_regional_guidance=is_general,
        season=season_str,
        sowing_period=tpl.sowing_period,
        soil_suitability=tpl.soil_suitability,
        irrigation_requirements=tpl.irrigation_requirements,
        crop_growth_stage=list(tpl.crop_growth_stage),
        agricultural_operations=[
            CropMechanizationOperation(
                phase=op.phase,
                operation_name=op.operation_name,
                operation_code=op.operation_code,
                recommended_equipment=list(op.recommended_equipment),
                expected_operation_duration=op.expected_operation_duration,
                safety_instructions=list(op.safety_instructions),
                suggested_rental_model=op.suggested_rental_model,
                rental_model_rationale=op.rental_model_rationale,
            )
            for op in tpl.operations
        ],
        guidance_source=tpl.guidance_source,
    )


# Build regional agricultural mechanization context with uncertainty disclosures.
def get_regional_agri_context(
    db: Session | None,
    *,
    state_code: str = "KA",
    district: str | None = None,
    crop: str | None = None,
) -> RegionalContextResponse:
    """Return regional agricultural mechanization context with explicit uncertainty disclosures."""
    normalized_code = state_code.strip().upper()
    profile = _REGIONAL_PROFILES.get(normalized_code)
    limitations: list[str] = []

    # Query live DB states & districts if DB session is provided
    db_state_name: str | None = None
    db_districts: list[str] = []
    if db is not None:
        state_row = db.execute(
            select(State).where(State.StateCode == normalized_code, State.IsActive == True)  # noqa: E712
        ).scalar_one_or_none()
        if state_row is not None:
            db_state_name = state_row.StateName
            db_districts = list(
                db.execute(
                    select(District.DistrictName)
                    .where(District.StateId == state_row.StateId, District.IsActive == True)  # noqa: E712
                    .order_by(District.DistrictName.asc())
                ).scalars()
            )

    district_clean = district.strip() if district and district.strip() else None
    district_lower = district_clean.lower() if district_clean else None

    coverage_status: Literal[
        "DISTRICT_COVERED",
        "STATE_LEVEL_FALLBACK",
        "OUTSIDE_REGIONAL_CURATION",
    ]
    guidance_level: Literal[
        "DISTRICT_CALIBRATED",
        "GENERAL_REGIONAL_GUIDANCE",
        "OUTSIDE_REGIONAL_CURATION",
    ]
    district_covered = False
    district_note: str | None = None
    uncertainty_disclosure: str
    citation_sources: list[str] = ["ICAR (Indian Council of Agricultural Research)"]

    if profile is not None:
        state_name = db_state_name or profile.state_name
        available_districts = db_districts or list(profile.seeded_districts)
        seasons = list(profile.seasons)
        mech_notes = list(profile.mechanization_notes)
        citation_sources.append(profile.sau_reference)

        if district_lower is None:
            coverage_status = "STATE_LEVEL_FALLBACK"
            guidance_level = "GENERAL_REGIONAL_GUIDANCE"
            uncertainty_disclosure = (
                f"General regional guidance: no specific district was provided; returning state-level "
                f"seasonal and mechanization guidance for {state_name} ({normalized_code}) aligned with "
                f"{profile.sau_reference}. Local soil, plot size, and micro-climate variations are not "
                f"calibrated at block/village level."
            )
            limitations.append(
                f"District not specified: showing general regional guidance across {len(available_districts)} seeded districts in {state_name}."
            )
        else:
            matched_seeded = next(
                (d for d in available_districts if d.lower() == district_lower), None
            )
            curated_note = profile.district_notes.get(district_lower)
            if matched_seeded and curated_note:
                coverage_status = "DISTRICT_COVERED"
                guidance_level = "DISTRICT_CALIBRATED"
                district_covered = True
                district_clean = matched_seeded
                district_note = curated_note
                uncertainty_disclosure = (
                    f"District-level regional seasonal calendars and seeded district records cover "
                    f"{matched_seeded}, {state_name} ({profile.sau_reference}), but village-level "
                    f"soil moisture, slope, and hyper-local KVK advisories are not modeled."
                )
            elif matched_seeded:
                coverage_status = "STATE_LEVEL_FALLBACK"
                guidance_level = "GENERAL_REGIONAL_GUIDANCE"
                district_covered = False
                district_clean = matched_seeded
                limitations.append(
                    f"District '{matched_seeded}' exists in AgriRentDB core.Districts, but granular "
                    f"district-specific mechanization calibration is unavailable; falling back to "
                    f"{state_name} general regional guidance."
                )
                uncertainty_disclosure = (
                    f"General regional guidance: district-specific mechanization notes are unavailable "
                    f"for {matched_seeded}; state-level guidance for {state_name} ({normalized_code}) "
                    f"is provided instead."
                )
            else:
                coverage_status = "STATE_LEVEL_FALLBACK"
                guidance_level = "GENERAL_REGIONAL_GUIDANCE"
                district_covered = False
                limitations.append(
                    f"District '{district_clean}' is outside the {len(available_districts)} seeded "
                    f"{state_name} districts in AgriRentDB; district-specific data is unavailable, so "
                    f"general regional guidance for {state_name} is returned."
                )
                uncertainty_disclosure = (
                    f"General regional guidance: district-specific data for '{district_clean}' is "
                    f"unavailable. Returning state-level seasonal and equipment guidance for "
                    f"{state_name} ({normalized_code})."
                )
    else:
        state_name = db_state_name or normalized_code
        available_districts = db_districts
        seasons = []
        mech_notes = []
        coverage_status = "OUTSIDE_REGIONAL_CURATION"
        guidance_level = "OUTSIDE_REGIONAL_CURATION"
        citation_sources.append("State Agricultural Universities (SAU) & district KVKs")
        limitations.append(
            f"Localized regional seasonal calendars are curated only for Karnataka (KA), "
            f"Tamil Nadu (TN), and Kerala (KL). Regional calendar data for '{state_name}' "
            f"({normalized_code}) is unavailable; any crop guidance returned is general ICAR/SAU guidance."
        )
        uncertainty_disclosure = (
            f"General regional guidance only: district/state mechanization calibration is unavailable "
            f"for {state_name} ({normalized_code}); consult your local KVK for regional sowing dates."
        )

    # Resolve crop guidance & DB crop operations if crop is specified
    crop_resolved: str | None = None
    crop_guidance: CropRegionalGuidance | None = None
    crop_operations: list[CropOperationGuide] = []
    if crop and crop.strip():
        crop_query = crop.strip()
        matched_tpl = _match_crop_template(crop_query)
        if matched_tpl is not None:
            crop_resolved = matched_tpl.crop_name
            crop_guidance = _build_crop_guidance(
                matched_tpl,
                state_code=normalized_code,
                state_name=state_name,
                district=district_clean,
                district_covered=district_covered,
            )
            if matched_tpl.guidance_source not in citation_sources:
                citation_sources.append(matched_tpl.guidance_source)

        if db is not None:
            crop_row = db.execute(
                select(Crop)
                .where(
                    Crop.IsActive == True,  # noqa: E712
                    func.lower(Crop.CropName).contains(crop_query.lower()),
                )
                .order_by(Crop.CropId.asc())
            ).scalars().first()

            if crop_row is None and matched_tpl is None:
                limitations.append(
                    f"Crop calendar and operation taxonomy for '{crop_query}' are not currently "
                    f"seeded in AgriRentDB or curated regional crop guides; browse general equipment categories instead."
                )
            elif crop_row is not None:
                crop_resolved = crop_row.CropName
                ops = db.execute(
                    select(CropOperation)
                    .where(
                        CropOperation.CropId == crop_row.CropId,
                        CropOperation.IsActive == True,  # noqa: E712
                    )
                    .order_by(CropOperation.SequenceOrder.asc())
                ).scalars().all()

                op_ids = [op.CropOperationId for op in ops]
                cat_map: dict[int, list[CropCategoryGuide]] = {op_id: [] for op_id in op_ids}
                if op_ids:
                    rows = db.execute(
                        select(
                            OperationEquipmentCategory.CropOperationId,
                            OperationEquipmentCategory.IsRecommended,
                            OperationEquipmentCategory.Priority,
                            EquipmentCategory.CategoryId,
                            EquipmentCategory.CategoryName,
                            EquipmentCategory.CategorySlug,
                        )
                        .join(
                            EquipmentCategory,
                            EquipmentCategory.CategoryId == OperationEquipmentCategory.CategoryId,
                        )
                        .where(
                            OperationEquipmentCategory.CropOperationId.in_(op_ids),
                            EquipmentCategory.IsActive == True,  # noqa: E712
                        )
                        .order_by(
                            OperationEquipmentCategory.CropOperationId.asc(),
                            OperationEquipmentCategory.Priority.asc(),
                        )
                    ).all()
                    for row in rows:
                        cat_map[row.CropOperationId].append(
                            CropCategoryGuide(
                                category_id=row.CategoryId,
                                category_name=row.CategoryName,
                                category_slug=row.CategorySlug,
                                is_recommended=bool(row.IsRecommended),
                                priority=int(row.Priority),
                            )
                        )

                crop_operations = [
                    CropOperationGuide(
                        crop_operation_id=op.CropOperationId,
                        operation_name=op.OperationName,
                        operation_code=op.OperationCode,
                        sequence_order=int(op.SequenceOrder),
                        description=op.Description,
                        equipment_categories=cat_map.get(op.CropOperationId, []),
                    )
                    for op in ops
                ]
        elif matched_tpl is None:
            limitations.append(
                f"Crop '{crop_query}' was not found in curated regional crop guides and database session is unavailable."
            )

    return RegionalContextResponse(
        state_code=normalized_code,
        state_name=state_name,
        district=district_clean,
        district_covered=district_covered,
        coverage_status=coverage_status,
        guidance_level=guidance_level,
        seasons=seasons,
        mechanization_notes=mech_notes,
        district_note=district_note,
        seeded_districts_in_db=available_districts,
        crop_resolved=crop_resolved,
        crop_guidance=crop_guidance,
        crop_operations=crop_operations,
        citation_sources=citation_sources,
        limitations=limitations,
        uncertainty_disclosure=uncertainty_disclosure,
    )
