from types import SimpleNamespace

from app.services.dietary import dish_conflicts


def dish(veg_type="veg", jain=False, allergens=()):
    return SimpleNamespace(veg_type=veg_type, jain_friendly=jain, allergens=list(allergens))


def test_veg_user_blocks_egg_and_nonveg():
    assert dish_conflicts("veg", [], dish("veg")) == []
    assert dish_conflicts("veg", [], dish("egg"))
    assert dish_conflicts("veg", [], dish("nonveg"))


def test_eggetarian_allows_egg_but_not_nonveg():
    assert dish_conflicts("eggetarian", [], dish("egg")) == []
    assert dish_conflicts("eggetarian", [], dish("nonveg"))


def test_nonveg_user_allows_everything_without_allergens():
    for kind in ("veg", "egg", "nonveg"):
        assert dish_conflicts("nonveg", [], dish(kind)) == []


def test_jain_needs_veg_and_jain_friendly():
    assert dish_conflicts("jain", [], dish("veg", jain=True)) == []
    assert any("Jain" in r for r in dish_conflicts("jain", [], dish("veg", jain=False)))
    assert dish_conflicts("jain", [], dish("nonveg", jain=True))


def test_allergens_are_reported_by_name():
    reasons = dish_conflicts(
        "nonveg", ["peanut", "soy"], dish("veg", allergens=["peanut", "dairy"])
    )
    assert reasons == ["allergen: contains peanut"]


def test_egg_allergy_blocks_egg_dishes_even_if_the_list_forgot_it():
    reasons = dish_conflicts("eggetarian", ["egg"], dish("egg", allergens=[]))
    assert reasons == ["allergen: contains egg"]


def test_unknown_diet_falls_back_to_strictest():
    assert dish_conflicts("mystery", [], dish("nonveg"))
    assert dish_conflicts("mystery", [], dish("veg")) == []
