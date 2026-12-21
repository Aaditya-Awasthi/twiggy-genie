import uuid

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from starlette.concurrency import run_in_threadpool

from app.api.deps import SessionDep
from app.core.config import settings
from app.core.constants import CITY_CENTRES
from app.core.security import (
    DUMMY_HASH,
    create_access_token,
    hash_password,
    verify_password,
)
from app.models.user import Address, User
from app.schemas.user import AuthOut, EvalTokenIn, EvalTokenOut, LoginIn, SignupIn, UserOut

router = APIRouter(prefix="/api", tags=["auth"])


def default_address(city: str, line1: str | None = None) -> Address:
    lat, lng = CITY_CENTRES[city]
    return Address(label="Home", line1=line1 or f"Central {city}", city=city, lat=lat, lng=lng)


@router.post("/auth/signup", response_model=AuthOut, status_code=status.HTTP_201_CREATED)
async def signup(body: SignupIn, session: SessionDep) -> AuthOut:
    email = body.email.lower()
    if await session.scalar(select(User.id).where(User.email == email)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Email already registered")
    user = User(
        email=email,
        password_hash=await run_in_threadpool(hash_password, body.password),
        name=body.name,
        diet=body.diet,
        allergens=body.allergens,
        default_budget=body.default_budget,
        city=body.city,
        addresses=[default_address(body.city, body.address_line)],
    )
    session.add(user)
    try:
        await session.commit()
    except IntegrityError:  # two signups with the same email raced
        await session.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Email already registered") from None
    return AuthOut(access_token=create_access_token(user.id), user=UserOut.from_user(user))


@router.post("/auth/login", response_model=AuthOut)
async def login(body: LoginIn, session: SessionDep) -> AuthOut:
    user = await session.scalar(select(User).where(User.email == body.email.lower()))
    stored = user.password_hash if user and user.password_hash else DUMMY_HASH
    ok = await run_in_threadpool(verify_password, body.password, stored)
    if not (user and user.password_hash and ok):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid email or password")
    return AuthOut(access_token=create_access_token(user.id), user=UserOut.from_user(user))


@router.post("/eval/token", response_model=EvalTokenOut, tags=["eval"])
async def eval_token(body: EvalTokenIn, session: SessionDep) -> EvalTokenOut:
    """Organisers' contract: create a fresh user with this profile, return a bearer token.

    The same token works on the REST API and as the MCP bearer token.
    """
    if not settings.eval_token_enabled:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not found")
    user = User(
        email=f"eval-{uuid.uuid4().hex}@eval.twiggy.local",
        password_hash=None,
        name="Eval User",
        diet=body.diet,
        allergens=body.allergens or [],
        default_budget=body.budget,
        city=body.city,
        is_eval=True,
        addresses=[default_address(body.city)],
    )
    session.add(user)
    await session.commit()
    token = create_access_token(user.id, settings.eval_token_expire_minutes)
    return EvalTokenOut(token=token)
