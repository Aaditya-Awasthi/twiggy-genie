from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.cart import CartLineOut, CartRestaurantOut


class AddressBrief(BaseModel):
    line1: str
    city: str


class OrderPreviewOut(BaseModel):
    confirmation_id: str
    expires_at: datetime
    restaurant: CartRestaurantOut
    items: list[CartLineOut]
    total: int
    eta_minutes: int
    address: AddressBrief
    budget: int  # the user's own budget from their profile
    over_budget: bool
    needs_total_reconfirmation: bool  # True above Rs 2000: place_order must repeat the total
    warnings: list[str] = Field(default_factory=list)


class PlaceOrderIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    confirmation_id: str = Field(min_length=1, max_length=64)
    confirmed_total: int | None = Field(
        None,
        description="Required when the previewed total is above Rs 2000: the exact total the "
        "user has just agreed to pay.",
    )


class OrderItemOut(BaseModel):
    dish_id: str
    name: str
    unit_price: int
    quantity: int
    line_total: int


class TimelineEntry(BaseModel):
    status: str
    at: datetime


class OrderOut(BaseModel):
    id: str
    status: str
    restaurant_id: str
    restaurant_name: str
    items: list[OrderItemOut]
    total: int
    address: AddressBrief
    placed_at: datetime
    eta_minutes: int  # simulated minutes, placement to delivery
    eta_remaining_minutes: int
    cancellable: bool
    timeline: list[TimelineEntry]
