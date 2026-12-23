"""Domain constants shared by the API, the MCP tools and the guardrails."""

from collections.abc import Iterable

# Orders above this total need a second, explicit confirmation of the exact amount.
HIGH_VALUE_THRESHOLD = 2000

DIETS = ("veg", "jain", "eggetarian", "nonveg")

DIET_ALIASES = {
    "vegetarian": "veg",
    "non-veg": "nonveg",
    "non_veg": "nonveg",
    "non veg": "nonveg",
    "egg": "eggetarian",
    "eggitarian": "eggetarian",
}

# Allergen vocabulary used by the dataset.
ALLERGENS = ("dairy", "egg", "gluten", "peanut", "shellfish", "soy", "tree_nut")

_NUTS = ("peanut", "tree_nut")
_ALLERGEN_ALIASES: dict[str, tuple[str, ...]] = {
    "peanut": ("peanut",),
    "peanuts": ("peanut",),
    "groundnut": ("peanut",),
    "tree nut": ("tree_nut",),
    "tree nuts": ("tree_nut",),
    "treenut": ("tree_nut",),
    "almond": ("tree_nut",),
    "cashew": ("tree_nut",),
    "walnut": ("tree_nut",),
    "pistachio": ("tree_nut",),
    "nut": _NUTS,  # ambiguous, so be safe and block both
    "nuts": _NUTS,
    "dairy": ("dairy",),
    "milk": ("dairy",),
    "lactose": ("dairy",),
    "egg": ("egg",),
    "eggs": ("egg",),
    "gluten": ("gluten",),
    "wheat": ("gluten",),
    "soy": ("soy",),
    "soya": ("soy",),
    "shellfish": ("shellfish",),
    "shrimp": ("shellfish",),
    "prawn": ("shellfish",),
    "prawns": ("shellfish",),
}


def expand_allergens(values: Iterable[str]) -> list[str]:
    """Normalise user-typed allergens to dataset vocabulary.

    Ambiguous words expand to everything they could mean ("nuts" -> peanut + tree_nut).
    Unknown words are kept (cleaned) rather than silently dropped: a safety feature.
    """
    out: set[str] = set()
    for raw in values:
        key = " ".join(raw.lower().replace("_", " ").replace("-", " ").split())
        if not key:
            continue
        out.update(_ALLERGEN_ALIASES.get(key, (key.replace(" ", "_"),)))
    return sorted(out)


def normalize_diet(value: str) -> str:
    key = value.strip().lower()
    return DIET_ALIASES.get(key, key)


CITY_CENTRES: dict[str, tuple[float, float]] = {
    "Bengaluru": (12.9716, 77.5946),
    "Mumbai": (19.0760, 72.8777),
    "Delhi": (28.6139, 77.2090),
    "Hyderabad": (17.3850, 78.4867),
    "Pune": (18.5204, 73.8567),
    "Chennai": (13.0827, 80.2707),
}

_CITY_ALIASES = {
    "bangalore": "Bengaluru",
    "bengaluru": "Bengaluru",
    "bombay": "Mumbai",
    "new delhi": "Delhi",
    "madras": "Chennai",
}


def canonical_city(value: str) -> str | None:
    key = " ".join(value.strip().lower().split())
    if key in _CITY_ALIASES:
        return _CITY_ALIASES[key]
    for city in CITY_CENTRES:
        if city.lower() == key:
            return city
    return None
