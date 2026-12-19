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


_REGIONAL_PROFILES: dict[str, RegionalProfile] = {
    "KA": RegionalProfile(
        state_code="KA",
        state_name="Karnataka",
        seasons=(
            {
                "name": "Mungaru (Kharif)",
                "window": "June - September",
                "focus": "Monsoon sowing, wet paddy puddling in Cauvery/Tungabhadra basins, and interculture.",
            },
            {
                "name": "Hingaru (Rabi)",
                "window": "October - February",
                "focus": "Post-monsoon chickpea, sorghum, and irrigated paddy harvesting.",
            },
            {
                "name": "Summer / Zaid",
                "window": "March - May",
                "focus": "Deep summer ploughing, laser land leveling, and irrigated horticulture spraying.",
            },
        ),
        mechanization_notes=(
            "Wetland rotavators, paddy transplanters, and combine harvesters see concentrated demand in Mandya, Mysuru, Raichur, Ballari, and Shivamogga.",
            "Dryland belts (Dharwad, Belagavi, Kalaburagi, Vijayapura) rely on seed drills, cultivators, deep ploughs, and sugarcane harvesters.",
            "Orchard belts around Bengaluru Rural, Hassan, and Vijayapura use mini/orchard tractors and air-blast sprayers.",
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
            "mysuru": "Mixed paddy, pulses, and orchard zone; tractors, rotavators, and sprayers are commonly utilized.",
            "raichur": "Tungabhadra irrigated rice and cotton belt; laser land levelers, combine harvesters, and sprayers are key.",
            "ballari": "Irrigated paddy, maize, and cotton belt requiring deep ploughing, puddling, and harvesting machinery.",
            "belagavi": "Major sugarcane and maize zone; heavy-duty tractors, rotavators, and sugarcane harvesters are relevant.",
            "dharwad": "Rainfed/semi-irrigated soybean, cotton, and chickpea belt suited to seed drills and inter-row cultivators.",
            "hassan": "Potato, maize, and plantation transition zone; mini tractors, sprayers, and ridge-forming tillage tools fit smaller plots.",
        },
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
                "focus": "Main monsoon paddy crop, crop protection spraying, and peak combine harvesting.",
            },
            {
                "name": "Navarai / Kodai",
                "window": "December - May",
                "focus": "Irrigated groundnut, maize, cotton, and summer tillage / residue baling.",
            },
        ),
        mechanization_notes=(
            "Cauvery delta districts (Thanjavur, Tiruchirappalli) rely heavily on paddy transplanters, wet rotavators, combine harvesters, and straw balers.",
            "Western Kongu belt (Coimbatore, Erode, Salem) shows strong demand for tractors, cultivators, irrigation pumps, and sugarcane equipment.",
            "Southern and northern districts (Madurai, Tirunelveli, Vellore, Kancheepuram) combine tank-irrigated paddy with groundnut and cotton tillage.",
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
            "coimbatore": "Western agro-climatic zone with maize, cotton, groundnut, and orchard cultivation; tractors, rotavators, cultivators, and irrigation pumps are widely needed.",
            "thanjavur": "Core Cauvery delta paddy granary; wet puddling rotavators, paddy transplanters, combine harvesters, and straw balers dominate.",
            "erode": "Irrigated sugarcane, turmeric/horticulture, and paddy corridor; deep ploughs, rotavators, and sprayers fit well.",
            "salem": "Mixed maize, tapioca/cotton, and groundnut zone favoring multi-purpose tractors, cultivators, and sprayers.",
            "madurai": "Vaigai basin paddy, pulses, and cotton belt; rotavators, seed drills, and sprayers are commonly used.",
            "tiruchirappalli": "Delta transition and irrigated paddy/banana belt; transplanters, harvesters, and haulage trailers are relevant.",
        },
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
                "focus": "Main paddy season across midlands and Palakkad plains.",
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
            "High-range districts (Idukki, Wayanad) have steep slopes where heavy wheeled machinery is often unsuitable without field-level assessment.",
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
            "thrissur": "Kole wetland paddy and midland horticulture zone; compact tractors, rotavators, and drainage pumps are recommended.",
            "idukki": "High-slope spice and plantation terrain; heavy 4WD tractors and wide combine harvesters are generally unsuitable—verify parcel slope locally.",
            "wayanad": "High-altitude mixed paddy and spice zone; compact machinery and sprayers require site-specific slope verification.",
        },
    ),
}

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
    seasons: list[dict[str, str]] = Field(default_factory=list)
    mechanization_notes: list[str] = Field(default_factory=list)
    district_note: str | None = None
    seeded_districts_in_db: list[str] = Field(default_factory=list)
    crop_resolved: str | None = None
    crop_operations: list[CropOperationGuide] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    uncertainty_disclosure: str
    agronomic_disclaimer: str = AGRONOMIC_DISCLAIMER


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
    district_covered = False
    district_note: str | None = None
    uncertainty_disclosure: str

    if profile is not None:
        state_name = db_state_name or profile.state_name
        available_districts = db_districts or list(profile.seeded_districts)
        seasons = list(profile.seasons)
        mech_notes = list(profile.mechanization_notes)

        if district_lower is None:
            coverage_status = "STATE_LEVEL_FALLBACK"
            uncertainty_disclosure = (
                f"No specific district was provided; returning state-level seasonal and "
                f"mechanization guidance for {state_name} ({normalized_code}). Local soil, "
                f"plot size, and micro-climate variations are not calibrated at block/village level."
            )
            limitations.append(
                f"District not specified: showing state-level guidance across {len(available_districts)} seeded districts in {state_name}."
            )
        else:
            matched_seeded = next(
                (d for d in available_districts if d.lower() == district_lower), None
            )
            curated_note = profile.district_notes.get(district_lower)
            if matched_seeded and curated_note:
                coverage_status = "DISTRICT_COVERED"
                district_covered = True
                district_clean = matched_seeded
                district_note = curated_note
                uncertainty_disclosure = (
                    f"Regional seasonal calendars and seeded district records cover {matched_seeded}, "
                    f"{state_name}, but village-level soil moisture, slope, and hyper-local KVK "
                    f"advisories are not modeled."
                )
            elif matched_seeded:
                coverage_status = "STATE_LEVEL_FALLBACK"
                district_covered = False
                district_clean = matched_seeded
                limitations.append(
                    f"District '{matched_seeded}' exists in AgriRentDB core.Districts, but granular "
                    f"district-specific mechanization calibration is unavailable; falling back to "
                    f"{state_name} state-level guidance."
                )
                uncertainty_disclosure = (
                    f"District-specific mechanization notes are unavailable for {matched_seeded}; "
                    f"state-level guidance for {state_name} ({normalized_code}) is provided instead."
                )
            else:
                coverage_status = "STATE_LEVEL_FALLBACK"
                district_covered = False
                limitations.append(
                    f"District '{district_clean}' is outside the {len(available_districts)} seeded "
                    f"{state_name} districts in AgriRentDB; district-specific data is unavailable, so "
                    f"state-level fallback guidance is returned."
                )
                uncertainty_disclosure = (
                    f"District-specific data for '{district_clean}' is unavailable. "
                    f"Returning state-level seasonal and equipment guidance for {state_name} ({normalized_code})."
                )
    else:
        state_name = db_state_name or normalized_code
        available_districts = db_districts
        seasons = []
        mech_notes = []
        coverage_status = "OUTSIDE_REGIONAL_CURATION"
        limitations.append(
            f"Localized regional seasonal calendars are curated only for Karnataka (KA), "
            f"Tamil Nadu (TN), and Kerala (KL). Regional calendar data for '{state_name}' "
            f"({normalized_code}) is unavailable."
        )
        uncertainty_disclosure = (
            f"Regional seasonal and district mechanization calibration is unavailable for "
            f"{state_name} ({normalized_code}); only database-grounded crop operations (if queried) "
            f"are returned."
        )

    # Resolve crop operations from AgriRentDB if crop is specified
    crop_resolved: str | None = None
    crop_operations: list[CropOperationGuide] = []
    if crop and crop.strip():
        crop_query = crop.strip()
        if db is not None:
            crop_row = db.execute(
                select(Crop)
                .where(
                    Crop.IsActive == True,  # noqa: E712
                    func.lower(Crop.CropName).contains(crop_query.lower()),
                )
                .order_by(Crop.CropId.asc())
            ).scalars().first()

            if crop_row is None:
                limitations.append(
                    f"Crop calendar and operation taxonomy for '{crop_query}' are not currently "
                    f"seeded in AgriRentDB (17 supported crops); browse general equipment categories instead."
                )
            else:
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
        else:
            limitations.append(
                "Database session unavailable; crop operation mappings could not be queried."
            )

    return RegionalContextResponse(
        state_code=normalized_code,
        state_name=state_name,
        district=district_clean,
        district_covered=district_covered,
        coverage_status=coverage_status,
        seasons=seasons,
        mechanization_notes=mech_notes,
        district_note=district_note,
        seeded_districts_in_db=available_districts,
        crop_resolved=crop_resolved,
        crop_operations=crop_operations,
        limitations=limitations,
        uncertainty_disclosure=uncertainty_disclosure,
    )
