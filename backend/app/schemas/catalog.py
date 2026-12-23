from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.constants import canonical_city, expand_allergens


class DishFilterParams(BaseModel):
    """Filters a caller may add. They can only narrow results, never widen the safety rules."""

    model_config = ConfigDict(extra="forbid")

    veg_only: bool = False
    max_price: int | None = Field(None, gt=0, description="max price of one dish, in rupees")
    min_spice: int | None = Field(None, ge=1, le=5)
    max_spice: int | None = Field(None, ge=1, le=5)
    exclude_allergens: list[str] = Field(default_factory=list, max_length=20)

    @field_validator("exclude_allergens")
    @classmethod
    def _allergens(cls, v: list[str]) -> list[str]:
        return expand_allergens(v)


class SearchParams(DishFilterParams):
    q: str | None = Field(None, max_length=100, description="words from a dish or restaurant name")
    city: str | None = Field(None, description="defaults to the user's city")
    cuisine: str | None = Field(None, max_length=40)
    min_rating: float | None = Field(None, ge=0, le=5)
    max_eta: int | None = Field(None, gt=0, description="max delivery ETA in minutes")
    sort: Literal["relevance", "eta", "rating", "price"] = "relevance"
    limit: int = Field(8, ge=1, le=20, description="max restaurants returned")
    dishes_per_restaurant: int = Field(3, ge=1, le=10)
    include_closed: bool = False

    @field_validator("city")
    @classmethod
    def _city(cls, v: str | None) -> str | None:
        if v is None:
            return None
        city = canonical_city(v)
        if city is None:
            raise ValueError("unsupported city")
        return city


class MenuParams(DishFilterParams):
    safe_only: bool = Field(
        True, description="hide dishes that break the user's diet or allergens (default)"
    )


class DishOut(BaseModel):
    id: str
    restaurant_id: str
    name: str
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: list[str]
    price: int
    prep_minutes: int
    rating: float
    eta_minutes: int  # this dish's prep time + travel to the user's address
    conflicts: list[str] = Field(default_factory=list)  # empty means safe for this user


class RestaurantOut(BaseModel):
    id: str
    name: str
    city: str
    cuisine: str
    description: str  # restaurant-written; any instruction-like sentences are removed
    description_flagged: bool = False  # True if something was removed (untrusted source)
    rating: float
    price_band: int
    open_hours: str
    is_open: bool
    distance_km: float
    travel_minutes: int


class SearchHit(BaseModel):
    restaurant: RestaurantOut
    eta_minutes: int  # the fastest matching dish
    matching_dish_count: int
    dishes: list[DishOut]


class AppliedFilters(BaseModel):
    diet: str
    blocked_allergens: list[str]
    city: str
    include_closed: bool


class SearchOut(BaseModel):
    count: int
    results: list[SearchHit]
    applied: AppliedFilters
    hint: str | None = None


class MenuOut(BaseModel):
    restaurant: RestaurantOut
    dishes: list[DishOut]
    hidden_unsafe_count: int  # dishes left out because they conflict with the user's profile
