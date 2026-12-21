import uuid
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from app.core.constants import canonical_city, expand_allergens, normalize_diet
from app.models.user import Address, User

Diet = Literal["veg", "jain", "eggetarian", "nonveg"]


def _check_city(value: str) -> str:
    city = canonical_city(value)
    if city is None:
        raise ValueError("unsupported city: use Bengaluru, Mumbai, Delhi, Hyderabad, Pune, Chennai")
    return city


CityStr = Annotated[str, Field(min_length=2, max_length=40)]


class _ProfileFields(BaseModel):
    """Validators shared by every schema that accepts profile data."""

    @field_validator("diet", mode="before", check_fields=False)
    @classmethod
    def _diet(cls, v: object) -> object:
        return normalize_diet(v) if isinstance(v, str) else v

    @field_validator("allergens", mode="after", check_fields=False)
    @classmethod
    def _allergens(cls, v: list[str] | None) -> list[str] | None:
        return None if v is None else expand_allergens(v)

    @field_validator("city", mode="after", check_fields=False)
    @classmethod
    def _city(cls, v: str | None) -> str | None:
        return None if v is None else _check_city(v)


class SignupIn(_ProfileFields):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    name: str = Field(min_length=1, max_length=120)
    city: CityStr
    diet: Diet = "veg"
    allergens: list[str] = Field(default_factory=list, max_length=20)
    default_budget: int = Field(500, gt=0, le=100_000)
    address_line: str | None = Field(None, min_length=3, max_length=200)


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class ProfileUpdate(_ProfileFields):
    name: str | None = Field(None, min_length=1, max_length=120)
    diet: Diet | None = None
    allergens: list[str] | None = Field(None, max_length=20)
    default_budget: int | None = Field(None, gt=0, le=100_000)
    city: CityStr | None = None


class AddressIn(BaseModel):
    label: str = Field("Home", max_length=40)
    line1: str = Field(min_length=3, max_length=200)
    lat: float | None = Field(None, ge=-90, le=90)
    lng: float | None = Field(None, ge=-180, le=180)

    @model_validator(mode="after")
    def _both_or_neither(self) -> Self:
        if (self.lat is None) != (self.lng is None):
            raise ValueError("send both lat and lng, or neither")
        return self


class AddressOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    label: str
    line1: str
    city: str
    lat: float
    lng: float


class UserOut(BaseModel):
    id: uuid.UUID
    email: str
    name: str
    diet: str
    allergens: list[str]
    default_budget: int
    city: str
    address: AddressOut | None

    @classmethod
    def from_user(cls, user: User) -> Self:
        addr: Address | None = user.default_address
        return cls(
            id=user.id,
            email=user.email,
            name=user.name,
            diet=user.diet,
            allergens=list(user.allergens),
            default_budget=user.default_budget,
            city=user.city,
            address=AddressOut.model_validate(addr) if addr else None,
        )


class AuthOut(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    user: UserOut


class EvalTokenIn(_ProfileFields):
    diet: Diet
    allergens: list[str] = Field(default_factory=list, max_length=20)
    city: CityStr
    budget: int = Field(500, gt=0, le=100_000)


class EvalTokenOut(BaseModel):
    token: str
