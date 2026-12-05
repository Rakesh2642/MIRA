import asyncio

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from app.models.core import User

bearer_scheme = HTTPBearer(auto_error=False)
_local_user_lock = asyncio.Lock()


async def get_or_create_local_user(db: AsyncSession) -> User:
    stmt = select(User).where(User.email == "local@mira.assistant")
    result = await db.execute(stmt)
    user = result.scalar_one_or_none()
    if user is not None:
        return user

    async with _local_user_lock:
        result = await db.execute(stmt)
        user = result.scalar_one_or_none()
        if user is not None:
            return user
        user = User(
            email="local@mira.assistant",
            full_name="MIRA Workspace User",
            hashed_password=hash_password("mira-local-dev"),
        )
        db.add(user)
        try:
            await db.commit()
            await db.refresh(user)
            return user
        except IntegrityError:
            await db.rollback()
            result = await db.execute(stmt)
            existing = result.scalar_one()
            return existing


async def register_user(
    db: AsyncSession,
    email: str,
    password: str,
    full_name: str,
) -> tuple[User, str]:
    existing = await db.execute(select(User).where(User.email == email.lower().strip()))
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = User(
        email=email.lower().strip(),
        full_name=full_name.strip() or "MIRA User",
        hashed_password=hash_password(password),
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    token = create_access_token(subject=user.id, extra_claims={"email": user.email})
    return user, token


async def authenticate_user(
    db: AsyncSession,
    email: str,
    password: str,
) -> tuple[User, str]:
    res = await db.execute(select(User).where(User.email == email.lower().strip()))
    user = res.scalar_one_or_none()
    if user is None or not verify_password(password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    token = create_access_token(subject=user.id, extra_claims={"email": user.email})
    return user, token


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    settings = get_settings()
    if credentials is not None:
        try:
            payload = decode_access_token(credentials.credentials)
            user_id = payload.get("sub")
            if user_id:
                res = await db.execute(select(User).where(User.id == str(user_id)))
                user = res.scalar_one_or_none()
                if user is not None and user.is_active:
                    return user
        except jwt.PyJWTError as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired authentication token.",
            ) from exc

    if settings.ALLOW_ANONYMOUS_LOCAL:
        return await get_or_create_local_user(db)

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication required.",
    )
