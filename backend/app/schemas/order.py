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


class PlaceOrderIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    confirmation_id: str = Field(min_length=1, max_length=64)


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
