from fastapi import APIRouter, Depends, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user
from app.core.exceptions import ConflictError, UnauthorizedError
from app.core.security import create_access_token, hash_password, verify_password
from app.db.models.entities import UserModel
from app.db.session import get_db_session
from app.schemas.api import (
    AuthSessionResponse,
    LoginRequest,
    RegisterRequest,
    UserResponse,
)

router = APIRouter(tags=["Authentication"])


def _to_user_response(user: UserModel) -> UserResponse:
    initials = "".join(p[0].upper() for p in user.full_name.split() if p)[:2] or "GR"
    return UserResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        institution=user.institution,
        role=user.role,
        avatar_initials=initials,
        created_at=user.created_at,
    )


@router.post("/auth/register", response_model=AuthSessionResponse, status_code=status.HTTP_201_CREATED)
async def register(
    payload: RegisterRequest,
    db: AsyncSession = Depends(get_db_session),
) -> AuthSessionResponse:
    existing = await db.scalar(select(UserModel).where(UserModel.email == payload.email))
    if existing:
        raise ConflictError("An account with this email already exists.")

    user = UserModel(
        email=payload.email,
        full_name=payload.full_name,
        institution=payload.institution,
        hashed_password=hash_password(payload.password),
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)

    token, expires_at = create_access_token(user.id, {"email": user.email, "role": user.role})
    return AuthSessionResponse(
        access_token=token,
        expires_at=expires_at,
        user=_to_user_response(user),
    )


@router.post("/auth/login", response_model=AuthSessionResponse)
async def login(
    payload: LoginRequest,
    db: AsyncSession = Depends(get_db_session),
) -> AuthSessionResponse:
    user = await db.scalar(select(UserModel).where(UserModel.email == payload.email))
    if not user or not verify_password(payload.password, user.hashed_password):
        raise UnauthorizedError("Invalid email or password.")

    token, expires_at = create_access_token(user.id, {"email": user.email, "role": user.role})
    return AuthSessionResponse(
        access_token=token,
        expires_at=expires_at,
        user=_to_user_response(user),
    )


@router.post("/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(_: UserModel = Depends(get_current_user)) -> Response:
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/users/me", response_model=UserResponse)
async def get_me(user: UserModel = Depends(get_current_user)) -> UserResponse:
    return _to_user_response(user)
