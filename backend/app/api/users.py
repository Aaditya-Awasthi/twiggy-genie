from fastapi import APIRouter

from app.api.auth import default_address
from app.api.deps import CurrentUser, SessionDep
from app.core.constants import CITY_CENTRES
from app.schemas.user import AddressIn, ProfileUpdate, UserOut

router = APIRouter(prefix="/api/me", tags=["profile"])


@router.get("", response_model=UserOut)
async def get_me(user: CurrentUser) -> UserOut:
    return UserOut.from_user(user)


@router.patch("", response_model=UserOut)
async def update_me(body: ProfileUpdate, user: CurrentUser, session: SessionDep) -> UserOut:
    for field, value in body.model_dump(exclude_unset=True).items():
        if value is not None:  # a null never erases a required profile field
            setattr(user, field, value)
    await session.commit()
    return UserOut.from_user(user)


@router.put("/address", response_model=UserOut)
async def set_address(body: AddressIn, user: CurrentUser, session: SessionDep) -> UserOut:
    """Replace the user's default delivery address (lat/lng default to the city centre)."""
    lat, lng = (body.lat, body.lng) if body.lat is not None else CITY_CENTRES[user.city]
    addr = user.default_address
    if addr is None:
        addr = default_address(user.city, body.line1)
        user.addresses.append(addr)
    addr.label, addr.line1, addr.city, addr.lat, addr.lng = (
        body.label,
        body.line1,
        user.city,
        lat,
        lng,
    )
    await session.commit()
    return UserOut.from_user(user)
