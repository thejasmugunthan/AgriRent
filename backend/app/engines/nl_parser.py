from __future__ import annotations

from decimal import Decimal
import re
from typing import Literal

from pydantic import Field

from app.schemas.intelligence_common import CamelModel, StrictCamelModel


class ParsedSearchFilters(CamelModel):
    """Validated structured search filters extracted from a natural language query."""

    crop: str | None = None
    operation_keyword: str | None = None
    category_slug: str | None = None
    location: str | None = None
    state_code: str | None = None
    postal_code: str | None = None
    max_price_per_day: Decimal | None = Field(default=None, gt=0, le=Decimal("1000000"))
    rental_days: int | None = Field(default=None, ge=1, le=365)
    unmapped_terms: list[str] = Field(default_factory=list)
    parser_mode: Literal["DETERMINISTIC_STRUCTURED"] = "DETERMINISTIC_STRUCTURED"


class SearchParseRequest(StrictCamelModel):
    query: str = Field(..., min_length=2, max_length=500)


class SearchParseResponse(CamelModel):
    raw_query: str
    filters: ParsedSearchFilters
    applied_filters: list[str]


# Ordered longest-phrase-first to prevent partial matches (e.g. "mini tractor" before "tractor")
_CATEGORY_PATTERNS: tuple[tuple[str, str], ...] = (
    ("heavy duty 4wd tractor", "heavy-duty-4wd-tractors"),
    ("heavy duty tractor", "heavy-duty-4wd-tractors"),
    ("4wd tractor", "heavy-duty-4wd-tractors"),
    ("mini tractor", "mini-orchard-tractors"),
    ("orchard tractor", "mini-orchard-tractors"),
    ("combine harvester", "combine-harvesters"),
    ("sugarcane harvester", "sugarcane-harvesters"),
    ("paddy transplanter", "paddy-transplanters"),
    ("rice transplanter", "paddy-transplanters"),
    ("transplanter", "paddy-transplanters"),
    ("laser land leveler", "laser-land-levelers"),
    ("laser leveler", "laser-land-levelers"),
    ("land leveler", "laser-land-levelers"),
    ("laser leveller", "laser-land-levelers"),
    ("land leveller", "laser-land-levelers"),
    ("seed drill", "seed-drills-planters"),
    ("planter", "seed-drills-planters"),
    ("irrigation pump", "irrigation-pumps"),
    ("water pump", "irrigation-pumps"),
    ("pump", "irrigation-pumps"),
    ("residue manager", "balers-residue-managers"),
    ("straw baler", "balers-residue-managers"),
    ("baler", "balers-residue-managers"),
    ("trailer", "trailers-loaders"),
    ("trolley", "trailers-loaders"),
    ("loader", "trailers-loaders"),
    ("rotavator", "rotavators"),
    ("rotovator", "rotavators"),
    ("cultivator", "cultivators"),
    ("plough", "ploughs"),
    ("plow", "ploughs"),
    ("sprayer", "sprayers"),
    ("thresher", "threshers"),
    ("harvester", "harvesters"),
    ("combine", "combine-harvesters"),
    ("tractor", "tractors"),
)

# Canonical crop names matching agri.Crops.CropName
_CROP_PATTERNS: tuple[tuple[str, str], ...] = (
    ("paddy", "Paddy (Rice)"),
    ("rice", "Paddy (Rice)"),
    ("wheat", "Wheat"),
    ("maize", "Maize"),
    ("corn", "Maize"),
    ("sorghum", "Sorghum (Jowar)"),
    ("jowar", "Sorghum (Jowar)"),
    ("pearl millet", "Pearl Millet (Bajra)"),
    ("bajra", "Pearl Millet (Bajra)"),
    ("millet", "Pearl Millet (Bajra)"),
    ("chickpea", "Chickpea (Chana)"),
    ("chana", "Chickpea (Chana)"),
    ("bengal gram", "Chickpea (Chana)"),
    ("pigeon pea", "Pigeon Pea (Tur)"),
    ("tur", "Pigeon Pea (Tur)"),
    ("arhar", "Pigeon Pea (Tur)"),
    ("soybean", "Soybean"),
    ("soya", "Soybean"),
    ("groundnut", "Groundnut"),
    ("peanut", "Groundnut"),
    ("mustard", "Mustard"),
    ("sugarcane", "Sugarcane"),
    ("sugar cane", "Sugarcane"),
    ("cotton", "Cotton"),
    ("potato", "Potato"),
    ("onion", "Onion"),
    ("tomato", "Tomato"),
    ("mango", "Mango"),
    ("grapes", "Grapes"),
    ("grape", "Grapes"),
)

# Canonical OperationCodes / keywords aligned with agri.CropOperations
_OPERATION_PATTERNS: tuple[tuple[str, str], ...] = (
    ("wet puddling", "PUDDLING"),
    ("puddling", "PUDDLING"),
    ("puddle", "PUDDLING"),
    ("land preparation", "LAND_PREP"),
    ("field preparation", "LAND_PREP"),
    ("preparing my", "LAND_PREP"),
    ("preparing the", "LAND_PREP"),
    ("preparing", "LAND_PREP"),
    ("prepare", "LAND_PREP"),
    ("land prep", "LAND_PREP"),
    ("field prep", "LAND_PREP"),
    ("ploughing", "LAND_PREP"),
    ("plowing", "LAND_PREP"),
    ("tillage", "LAND_PREP"),
    ("leveling", "LAND_PREP"),
    ("levelling", "LAND_PREP"),
    ("seedbed", "SEEDBED_PREP"),
    ("harrowing", "SEEDBED_PREP"),
    ("rotavation", "SEEDBED_PREP"),
    ("transplanting", "TRANSPLANTING"),
    ("transplant", "TRANSPLANTING"),
    ("sowing", "SOWING"),
    ("seeding", "SOWING"),
    ("planting", "PLANTING"),
    ("interculture", "INTERCULTURE"),
    ("weeding", "INTERCULTURE"),
    ("earthing", "INTERCULTURE"),
    ("crop protection", "CROP_PROTECTION"),
    ("spraying", "CROP_PROTECTION"),
    ("spray", "CROP_PROTECTION"),
    ("pest", "CROP_PROTECTION"),
    ("irrigation", "IRRIGATION"),
    ("pumping", "IRRIGATION"),
    ("watering", "IRRIGATION"),
    ("harvesting", "HARVESTING"),
    ("harvest", "HARVESTING"),
    ("threshing", "THRESHING"),
    ("thresh", "THRESHING"),
    ("residue", "RESIDUE_MGMT"),
    ("baling", "RESIDUE_MGMT"),
    ("stubble", "RESIDUE_MGMT"),
    ("haulage", "TRANSPORT"),
    ("transport", "TRANSPORT"),
    ("carrying", "TRANSPORT"),
)

# Seeded KA/TN/KL districts + major state names for deterministic location extraction
_DISTRICT_TO_STATE: dict[str, tuple[str, str]] = {
    # Karnataka (13 seeded districts)
    "ballari": ("Ballari", "KA"),
    "bellary": ("Ballari", "KA"),
    "belagavi": ("Belagavi", "KA"),
    "belgaum": ("Belagavi", "KA"),
    "bengaluru rural": ("Bengaluru Rural", "KA"),
    "bangalore rural": ("Bengaluru Rural", "KA"),
    "bengaluru urban": ("Bengaluru Urban", "KA"),
    "bengaluru": ("Bengaluru Urban", "KA"),
    "bangalore": ("Bengaluru Urban", "KA"),
    "dharwad": ("Dharwad", "KA"),
    "hassan": ("Hassan", "KA"),
    "kalaburagi": ("Kalaburagi", "KA"),
    "gulbarga": ("Kalaburagi", "KA"),
    "mandya": ("Mandya", "KA"),
    "mysuru": ("Mysuru", "KA"),
    "mysore": ("Mysuru", "KA"),
    "raichur": ("Raichur", "KA"),
    "shivamogga": ("Shivamogga", "KA"),
    "shimoga": ("Shivamogga", "KA"),
    "tumakuru": ("Tumakuru", "KA"),
    "tumkur": ("Tumakuru", "KA"),
    "vijayapura": ("Vijayapura", "KA"),
    "bijapur": ("Vijayapura", "KA"),
    # Tamil Nadu (10 seeded districts)
    "chennai": ("Chennai", "TN"),
    "coimbatore": ("Coimbatore", "TN"),
    "erode": ("Erode", "TN"),
    "kancheepuram": ("Kancheepuram", "TN"),
    "kanchipuram": ("Kancheepuram", "TN"),
    "madurai": ("Madurai", "TN"),
    "salem": ("Salem", "TN"),
    "thanjavur": ("Thanjavur", "TN"),
    "tanjore": ("Thanjavur", "TN"),
    "tiruchirappalli": ("Tiruchirappalli", "TN"),
    "trichy": ("Tiruchirappalli", "TN"),
    "tirunelveli": ("Tirunelveli", "TN"),
    "vellore": ("Vellore", "TN"),
    # Kerala (9 seeded districts)
    "alappuzha": ("Alappuzha", "KL"),
    "alleppey": ("Alappuzha", "KL"),
    "ernakulam": ("Ernakulam", "KL"),
    "kochi": ("Ernakulam", "KL"),
    "idukki": ("Idukki", "KL"),
    "kannur": ("Kannur", "KL"),
    "kozhikode": ("Kozhikode", "KL"),
    "calicut": ("Kozhikode", "KL"),
    "palakkad": ("Palakkad", "KL"),
    "palghat": ("Palakkad", "KL"),
    "thiruvananthapuram": ("Thiruvananthapuram", "KL"),
    "trivandrum": ("Thiruvananthapuram", "KL"),
    "thrissur": ("Thrissur", "KL"),
    "trichur": ("Thrissur", "KL"),
    "wayanad": ("Wayanad", "KL"),
}

_STATE_PATTERNS: tuple[tuple[str, str, str], ...] = (
    ("tamil nadu", "Tamil Nadu", "TN"),
    ("tamilnadu", "Tamil Nadu", "TN"),
    ("karnataka", "Karnataka", "KA"),
    ("kerala", "Kerala", "KL"),
)

_PRICE_REGEX = re.compile(
    r"(?:under|below|less\s+than|max(?:imum)?|within|upto|up\s+to|budget|<=?)\s*"
    r"(?:rs\.?|inr|₹)?\s*([\d,]+(?:\.\d{1,2})?)\s*"
    r"(?:/\s*day|per\s+day|a\s+day|daily)?",
    re.IGNORECASE,
)

_PRICE_PER_DAY_REGEX = re.compile(
    r"(?:rs\.?|inr|₹)\s*([\d,]+(?:\.\d{1,2})?)\s*(?:/\s*day|per\s+day|a\s+day|daily)",
    re.IGNORECASE,
)

_DAYS_REGEX = re.compile(
    r"\b(\d{1,3})\s*(?:-|\s)?(?:days?|day)\b",
    re.IGNORECASE,
)

_WEEKS_REGEX = re.compile(
    r"\b(\d{1,2})\s*(?:-|\s)?(?:weeks?|week)\b",
    re.IGNORECASE,
)

_PINCODE_REGEX = re.compile(r"\b([1-9]\d{5})\b")

_LOCATION_PREP_REGEX = re.compile(
    r"\b(?:near|in|around|at|from)\s+([A-Za-z][A-Za-z\s]{1,40}?)"
    r"(?=\s+(?:under|below|less|max|within|upto|up\s+to|budget|for|per|daily|with|<=|\d)|$|[,.?!])",
    re.IGNORECASE,
)

_STOP_LOCATION_WORDS = {
    "a",
    "an",
    "the",
    "my",
    "field",
    "farm",
    "land",
    "crop",
    "equipment",
    "machine",
    "machinery",
    "preparing",
    "prepare",
    "paddy",
    "rice",
    "wheat",
}


# Match a keyword or phrase against lowercased query text using word boundaries.
def _match_phrase(text_lower: str, phrase: str) -> bool:
    if " " in phrase:
        return re.search(rf"\b{re.escape(phrase)}\b", text_lower) is not None
    # Allow optional trailing 's' / 'es' for singular/plural matching
    return re.search(rf"\b{re.escape(phrase)}(?:e?s)?\b", text_lower) is not None


# Deterministically parse a natural language search string into structured filters.
def parse_natural_language_query(query: str) -> ParsedSearchFilters:
    """Deterministically parse a farmer search query into validated Pydantic filters.

    Zero LLM or raw SQL strings are generated; all extracted fields are strictly typed
    and validated before downstream parameterized SQLAlchemy queries.
    """
    cleaned = " ".join(query.strip().split())
    text_lower = cleaned.lower()

    category_slug: str | None = None
    for phrase, slug in _CATEGORY_PATTERNS:
        if _match_phrase(text_lower, phrase):
            category_slug = slug
            break

    crop: str | None = None
    for phrase, canonical_crop in _CROP_PATTERNS:
        if _match_phrase(text_lower, phrase):
            crop = canonical_crop
            break

    operation_keyword: str | None = None
    for phrase, op_code in _OPERATION_PATTERNS:
        if phrase in text_lower and (
            " " in phrase or re.search(rf"\b{re.escape(phrase)}\b", text_lower) is not None
        ):
            operation_keyword = op_code
            break

    max_price_per_day: Decimal | None = None
    price_match = _PRICE_REGEX.search(cleaned) or _PRICE_PER_DAY_REGEX.search(cleaned)
    if price_match:
        raw_amount = price_match.group(1).replace(",", "")
        parsed_price = Decimal(raw_amount)
        if parsed_price > 0:
            max_price_per_day = parsed_price

    rental_days: int | None = None
    days_match = _DAYS_REGEX.search(cleaned)
    if days_match:
        rental_days = int(days_match.group(1))
    else:
        weeks_match = _WEEKS_REGEX.search(cleaned)
        if weeks_match:
            rental_days = int(weeks_match.group(1)) * 7
        elif re.search(r"\bfor\s+a\s+day\b", text_lower):
            rental_days = 1

    postal_code: str | None = None
    pincode_match = _PINCODE_REGEX.search(cleaned)
    if pincode_match:
        postal_code = pincode_match.group(1)

    location: str | None = None
    state_code: str | None = None

    # 1. Check known districts (longest key first)
    for key in sorted(_DISTRICT_TO_STATE.keys(), key=len, reverse=True):
        if re.search(rf"\b{re.escape(key)}\b", text_lower):
            canonical_district, mapped_state = _DISTRICT_TO_STATE[key]
            location = canonical_district
            state_code = mapped_state
            break

    # 2. Check state names if no district matched (or enrich state_code)
    for phrase, state_name, code in _STATE_PATTERNS:
        if re.search(rf"\b{re.escape(phrase)}\b", text_lower):
            state_code = state_code or code
            if location is None:
                location = state_name
            break

    # 3. Fallback location preposition extraction ("near <Place>", "in <Place>")
    if location is None:
        for loc_match in _LOCATION_PREP_REGEX.finditer(cleaned):
            candidate = loc_match.group(1).strip()
            candidate_tokens = {tok.lower() for tok in candidate.split()}
            if candidate and not candidate_tokens.issubset(_STOP_LOCATION_WORDS):
                # Avoid capturing crop/category words as location
                if not any(_match_phrase(candidate.lower(), p) for p, _ in _CROP_PATTERNS) and not any(
                    _match_phrase(candidate.lower(), p) for p, _ in _CATEGORY_PATTERNS
                ):
                    location = candidate.title()
                    break

    if location is None and postal_code is not None:
        location = postal_code

    return ParsedSearchFilters(
        crop=crop,
        operation_keyword=operation_keyword,
        category_slug=category_slug,
        location=location,
        state_code=state_code,
        postal_code=postal_code,
        max_price_per_day=max_price_per_day,
        rental_days=rental_days,
        unmapped_terms=[],
    )


# Format parsed search filters into human-readable filter chip strings.
def summarize_applied_filters(filters: ParsedSearchFilters) -> list[str]:
    """Return human-readable filter tags for UI display and transparency."""
    chips: list[str] = []
    if filters.crop:
        chips.append(f"crop:{filters.crop}")
    if filters.operation_keyword:
        chips.append(f"operation:{filters.operation_keyword}")
    if filters.category_slug:
        chips.append(f"category:{filters.category_slug}")
    if filters.location:
        chips.append(f"location:{filters.location}")
    if filters.max_price_per_day is not None:
        chips.append(f"maxPricePerDay:{filters.max_price_per_day}")
    if filters.rental_days is not None:
        chips.append(f"rentalDays:{filters.rental_days}")
    return chips
