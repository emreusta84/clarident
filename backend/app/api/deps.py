from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_session
from app.core.errors import ApiError
from app.core.security import InvalidToken, decode_token
from app.models import User
from app.models.enums import UserRole

_bearer = HTTPBearer(auto_error=False)

SessionDep = Annotated[AsyncSession, Depends(get_session)]


async def get_current_user(
    session: SessionDep,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> User:
    if credentials is None:
        raise ApiError(401, "not_authenticated", "Oturum açmanız gerekiyor.")
    try:
        user_id = decode_token(credentials.credentials, "access")
    except InvalidToken as exc:
        raise ApiError(401, "invalid_token", "Oturumunuzun süresi doldu.") from exc
    user = await session.get(User, user_id)
    if user is None:
        raise ApiError(401, "invalid_token", "Oturumunuzun süresi doldu.")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def _require(role: UserRole):
    async def dependency(user: CurrentUser) -> User:
        if user.role != role:
            raise ApiError(403, "forbidden", "Bu işlem için yetkiniz yok.")
        return user

    return dependency


CurrentPatient = Annotated[User, Depends(_require(UserRole.patient))]
CurrentDentist = Annotated[User, Depends(_require(UserRole.dentist))]
