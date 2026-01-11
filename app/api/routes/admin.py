"""Admin endpoints for managing users and clients."""

import secrets
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from loguru import logger
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.schemas import ClientCreate, ClientResponse, UserCreate, UserResponse
from app.core.security import get_password_hash
from app.db.session import get_db
from app.models.oauth2 import OAuth2Client
from app.models.user import User

router = APIRouter(prefix="/admin", tags=["Admin"])


@router.post(
    "/users",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create User",
    description="Create a new user account.",
)
async def create_user(
    user_data: UserCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> User:
    """Create a new user."""
    stmt = select(User).where(
        (User.username == user_data.username) | (User.email == user_data.email)
    )
    result = await db.execute(stmt)
    existing = result.scalar_one_or_none()

    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username or email already registered",
        )

    user = User(
        username=user_data.username,
        email=user_data.email,
        hashed_password=get_password_hash(user_data.password),
        full_name=user_data.full_name,
        is_active=True,
    )
    db.add(user)
    await db.flush()
    await db.refresh(user)

    logger.info(f"User created: {user.username}")
    return user


@router.get(
    "/users",
    response_model=list[UserResponse],
    summary="List Users",
    description="List all users.",
)
async def list_users(
    db: Annotated[AsyncSession, Depends(get_db)],
    skip: int = 0,
    limit: int = 100,
) -> list[User]:
    """List all users."""
    stmt = select(User).offset(skip).limit(limit)
    result = await db.execute(stmt)
    return list(result.scalars().all())


@router.post(
    "/clients",
    response_model=ClientResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create OAuth2 Client",
    description="Register a new OAuth2 client application.",
)
async def create_client(
    client_data: ClientCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> OAuth2Client:
    """Create a new OAuth2 client."""
    client_id = secrets.token_urlsafe(24)
    client_secret = secrets.token_urlsafe(32) if client_data.is_confidential else None

    client = OAuth2Client(
        client_id=client_id,
        client_secret=client_secret,
        client_name=client_data.client_name,
        redirect_uris=" ".join(client_data.redirect_uris),
        default_redirect_uri=client_data.redirect_uris[0] if client_data.redirect_uris else None,
        scope=client_data.scope,
        grant_types=" ".join(client_data.grant_types),
        response_types=" ".join(client_data.response_types),
        token_endpoint_auth_method=client_data.token_endpoint_auth_method,
        is_confidential=client_data.is_confidential,
        is_active=True,
    )
    db.add(client)
    await db.flush()
    await db.refresh(client)

    logger.info(f"OAuth2 client created: {client.client_name} ({client.client_id})")
    return client


@router.get(
    "/clients",
    response_model=list[ClientResponse],
    summary="List OAuth2 Clients",
    description="List all registered OAuth2 clients.",
)
async def list_clients(
    db: Annotated[AsyncSession, Depends(get_db)],
    skip: int = 0,
    limit: int = 100,
) -> list[OAuth2Client]:
    """List all OAuth2 clients."""
    stmt = select(OAuth2Client).offset(skip).limit(limit)
    result = await db.execute(stmt)
    return list(result.scalars().all())


@router.delete(
    "/clients/{client_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete OAuth2 Client",
    description="Delete an OAuth2 client.",
)
async def delete_client(
    client_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    """Delete an OAuth2 client."""
    stmt = select(OAuth2Client).where(OAuth2Client.client_id == client_id)
    result = await db.execute(stmt)
    client = result.scalar_one_or_none()

    if not client:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Client not found",
        )

    await db.delete(client)
    logger.info(f"OAuth2 client deleted: {client_id}")
