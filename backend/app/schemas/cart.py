from pydantic import BaseModel, ConfigDict, Field


class CartItemIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    dish_id: str = Field(min_length=1, max_length=8)
    quantity: int = Field(1, ge=1, le=50)
    replace_cart: bool = Field(
        False, description="if the cart holds another restaurant's dishes, empty it first"
    )


class CartItemPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    quantity: int = Field(ge=0, le=50, description="0 removes the dish")


class CartLineOut(BaseModel):
    dish_id: str
    name: str
    unit_price: int
    quantity: int
    line_total: int
    veg_type: str
    spice_level: int
    allergens: list[str]


class CartRestaurantOut(BaseModel):
    id: str
    name: str
    is_open: bool


class CartOut(BaseModel):
    restaurant: CartRestaurantOut | None
    items: list[CartLineOut]
    item_count: int
    total: int
    eta_minutes: int | None
