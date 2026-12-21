import pytest

from app.core.constants import canonical_city, expand_allergens, normalize_diet


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (["Peanuts"], ["peanut"]),
        (["tree nut"], ["tree_nut"]),
        (["tree_nut"], ["tree_nut"]),
        (["nuts"], ["peanut", "tree_nut"]),
        (["wheat", "Milk", "Prawn"], ["dairy", "gluten", "shellfish"]),
        (["mustard"], ["mustard"]),  # unknown allergens are kept, never dropped
        ([" ", ""], []),
    ],
)
def test_expand_allergens(raw, expected):
    assert expand_allergens(raw) == expected


def test_normalize_diet_and_city():
    assert normalize_diet("Non-Veg") == "nonveg"
    assert normalize_diet("vegetarian") == "veg"
    assert canonical_city("bangalore") == "Bengaluru"
    assert canonical_city("  new   delhi ") == "Delhi"
    assert canonical_city("Atlantis") is None
