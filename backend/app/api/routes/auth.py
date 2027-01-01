from fastapi import APIRouter, status
from sqlalchemy import select

from app.api.deps import CurrentUser, SessionDep
from app.core.errors import ApiError
from app.core.security import (
    InvalidToken,
    create_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.models import PatientProfile, User
from app.models.enums import UserRole
from app.schemas.auth import (
    AuthResponse,
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    TokenPair,
    UserOut,
)

router = APIRouter(prefix="/auth", tags=["auth"])


def _tokens(user: User) -> dict[str, str]:
    return {
        "access_token": create_token(user.id, "access"),
        "refresh_token": create_token(user.id, "refresh"),
    }


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
async def register(body: RegisterRequest, session: SessionDep):
    email = body.email.lower()
    if await session.scalar(select(User.id).where(User.email == email)):
        raise ApiError(409, "email_taken", "Bu e-posta adresiyle bir hesap zaten var.")

    user = User(
        email=email,
        password_hash=hash_password(body.password),
        full_name=body.full_name.strip(),
        role=body.role,
    )
    if body.role == UserRole.patient:
        user.patient_profile = PatientProfile()
    session.add(user)
    await session.commit()
    await session.refresh(user)
    return AuthResponse(user=UserOut.model_validate(user), **_tokens(user))


@router.post("/login", response_model=AuthResponse)
async def login(body: LoginRequest, session: SessionDep):
    user = await session.scalar(select(User).where(User.email == body.email.lower()))
    if user is None or not verify_password(body.password, user.password_hash):
        raise ApiError(401, "invalid_credentials", "E-posta veya şifre hatalı.")
    return AuthResponse(user=UserOut.model_validate(user), **_tokens(user))


@router.post("/refresh", response_model=TokenPair)
async def refresh(body: RefreshRequest, session: SessionDep):
    try:
        user_id = decode_token(body.refresh_token, "refresh")
    except InvalidToken as exc:
        raise ApiError(401, "invalid_token", "Oturumunuzun süresi doldu.") from exc
    user = await session.get(User, user_id)
    if user is None:
        raise ApiError(401, "invalid_token", "Oturumunuzun süresi doldu.")
    return TokenPair(**_tokens(user))


@router.get("/me", response_model=UserOut)
async def me(user: CurrentUser):
    return user
