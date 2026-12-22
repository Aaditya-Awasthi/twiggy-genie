"""Diet and allergen rules. The single source of truth for 'is this dish OK for this user?'.

Search and menus use it to hide unsafe dishes; the cart and order preview use it to refuse them.
"""

from typing import Protocol

ALL_VEG_TYPES = frozenset({"veg", "egg", "nonveg"})

ALLOWED_VEG_TYPES: dict[str, frozenset[str]] = {
    "veg": frozenset({"veg"}),
    "jain": frozenset({"veg"}),  # plus jain_friendly, checked separately
    "eggetarian": frozenset({"veg", "egg"}),
    "nonveg": ALL_VEG_TYPES,
}


class DishLike(Protocol):
    veg_type: str
    jain_friendly: bool
    allergens: list[str]


def allowed_veg_types(diet: str) -> frozenset[str]:
    """Unknown diets fall back to the strictest rule (veg only)."""
    return ALLOWED_VEG_TYPES.get(diet, frozenset({"veg"}))


def dish_conflicts(diet: str, allergens: list[str], dish: DishLike) -> list[str]:
    """Reasons this dish is not OK for the user. An empty list means it is safe."""
    reasons: list[str] = []
    if dish.veg_type not in allowed_veg_types(diet):
        reasons.append(f"diet: {dish.veg_type} dish is not allowed on a {diet} diet")
    if diet == "jain" and not dish.jain_friendly:
        reasons.append("diet: dish is not Jain-friendly")
    blocked = set(allergens)
    reasons.extend(f"allergen: contains {a}" for a in sorted(blocked & set(dish.allergens)))
    if "egg" in blocked and dish.veg_type == "egg" and "allergen: contains egg" not in reasons:
        reasons.append("allergen: contains egg")
    return reasons
