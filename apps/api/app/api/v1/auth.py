import uuid
from datetime import UTC, datetime

import jwt
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import bearer, get_current_user
from app.core.security import create_token, decode_token, hash_password, verify_password
from app.db.session import get_db
from app.models.organization import Organization
from app.models.revoked_token import RevokedToken
from app.models.user import User, UserRole
from app.schemas.auth import (
    LoginRequest,
    LogoutRequest,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)

router = APIRouter(prefix="/auth", tags=["authentication"])


def issue_tokens(user: User) -> tuple[str, str]:
    access_token, _, _ = create_token(user.id, user.organization_id, "access")
    refresh_token, _, _ = create_token(user.id, user.organization_id, "refresh")
    return access_token, refresh_token


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register(payload: RegisterRequest, db: AsyncSession = Depends(get_db)) -> TokenResponse:
    normalized_email = payload.email.lower()
    if await db.scalar(select(User.id).where(func.lower(User.email) == normalized_email)):
        raise HTTPException(status_code=409, detail="An account with this email already exists")

    organization = Organization(
        name=payload.organization_name,
        email=normalized_email,
        default_currency=payload.default_currency,
    )
    db.add(organization)
    await db.flush()
    user = User(
        organization_id=organization.id,
        full_name=payload.full_name,
        email=normalized_email,
        password_hash=hash_password(payload.password),
        role=UserRole.ADMIN,
    )
    db.add(user)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status_code=409, detail="An account with this email already exists") from None
    await db.refresh(user)
    access_token, refresh_token = issue_tokens(user)
    return TokenResponse(access_token=access_token, refresh_token=refresh_token, user=user)


@router.post("/login", response_model=TokenResponse)
async def login(payload: LoginRequest, db: AsyncSession = Depends(get_db)) -> TokenResponse:
    user = await db.scalar(select(User).where(func.lower(User.email) == payload.email.lower()))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="User account is inactive")
    access_token, refresh_token = issue_tokens(user)
    return TokenResponse(access_token=access_token, refresh_token=refresh_token, user=user)


@router.post("/refresh", response_model=TokenResponse)
async def refresh(payload: RefreshRequest, db: AsyncSession = Depends(get_db)) -> TokenResponse:
    try:
        claims = decode_token(payload.refresh_token)
        if claims.get("type") != "refresh":
            raise ValueError("Invalid token type")
        user_id = uuid.UUID(claims["sub"])
        organization_id = uuid.UUID(claims["org"])
        jti = claims["jti"]
        expires_at = datetime.fromtimestamp(claims["exp"], UTC)
    except (jwt.PyJWTError, KeyError, ValueError):
        raise HTTPException(status_code=401, detail="Invalid or expired refresh token") from None

    if await db.get(RevokedToken, jti):
        raise HTTPException(status_code=401, detail="Refresh token has been revoked")
    user = await db.scalar(
        select(User).where(
            User.id == user_id,
            User.organization_id == organization_id,
            User.is_active.is_(True),
        )
    )
    if user is None:
        raise HTTPException(status_code=401, detail="User is unavailable")

    db.add(RevokedToken(jti=jti, expires_at=expires_at))
    await db.commit()
    access_token, refresh_token = issue_tokens(user)
    return TokenResponse(access_token=access_token, refresh_token=refresh_token, user=user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    payload: LogoutRequest,
    credentials: HTTPAuthorizationCredentials = Depends(bearer),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    tokens = [credentials.credentials]
    if payload.refresh_token:
        tokens.append(payload.refresh_token)
    for token in tokens:
        try:
            claims = decode_token(token)
            if claims["sub"] != str(user.id):
                continue
            if not await db.get(RevokedToken, claims["jti"]):
                db.add(
                    RevokedToken(
                        jti=claims["jti"],
                        expires_at=datetime.fromtimestamp(claims["exp"], UTC),
                    )
                )
        except (jwt.PyJWTError, KeyError, ValueError):
            continue
    await db.commit()


@router.get("/me", response_model=UserResponse)
async def me(user: User = Depends(get_current_user)) -> User:
    return user
