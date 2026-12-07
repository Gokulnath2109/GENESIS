from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import UnauthorizedError
from app.core.security import decode_access_token
from app.db.models.entities import UserModel
from app.db.session import get_db_session

bearer_scheme = HTTPBearer(auto_error=False)


async def get_optional_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db_session),
) -> UserModel | None:
    if not credentials:
        return None
    claims = decode_access_token(credentials.credentials)
    user_id = claims.get("sub")
    if not user_id:
        raise UnauthorizedError("Invalid token subject.")
    user = await db.get(UserModel, user_id)
    if not user or not user.is_active:
        raise UnauthorizedError("User account is inactive or does not exist.")
    return user


async def get_current_user(
    user: UserModel | None = Depends(get_optional_user),
) -> UserModel:
    if user is None:
        raise UnauthorizedError("Bearer authentication token is required.")
    return user
