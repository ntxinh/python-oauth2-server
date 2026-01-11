"""OAuth2 endpoints."""

import secrets
import time
from typing import Annotated
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, Form, Query, Request, status
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from loguru import logger
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.api.schemas import (
    ErrorResponse,
    IntrospectionResponse,
    TokenResponse,
    UserInfo,
)
from app.core.config import settings
from app.core.security import verify_password
from app.core.timezone import get_seconds_until_midnight
from app.db.session import get_db
from app.models.oauth2 import OAuth2AuthorizationCode, OAuth2Client, OAuth2Token
from app.models.tenant import TenantUser
from app.models.user import User
from app.oauth2.token import generate_token

router = APIRouter(prefix="/oauth", tags=["OAuth2"])
templates = Jinja2Templates(directory=str(settings.templates_dir))


@router.post(
    "/token",
    response_model=TokenResponse,
    responses={400: {"model": ErrorResponse}},
    summary="Token Endpoint",
    description="Exchange credentials for access tokens.",
)
async def token_endpoint(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
    grant_type: str = Form(...),
    code: str | None = Form(None),
    redirect_uri: str | None = Form(None),
    client_id: str | None = Form(None),
    client_secret: str | None = Form(None),
    username: str | None = Form(None),
    password: str | None = Form(None),
    refresh_token: str | None = Form(None),
    scope: str | None = Form(None),
    code_verifier: str | None = Form(None),
) -> JSONResponse:
    """OAuth2 Token Endpoint."""
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Basic "):
        import base64

        try:
            decoded = base64.b64decode(auth_header[6:]).decode("utf-8")
            auth_client_id, auth_client_secret = decoded.split(":", 1)
            client_id = client_id or auth_client_id
            client_secret = client_secret or auth_client_secret
        except Exception:
            logger.debug("Failed to decode Basic auth header")

    if not client_id:
        return JSONResponse(
            status_code=400,
            content={"error": "invalid_request", "error_description": "client_id is required"},
        )

    stmt = select(OAuth2Client).where(
        OAuth2Client.client_id == client_id,
        OAuth2Client.is_active == True,  # noqa: E712
    )
    result = await db.execute(stmt)
    client = result.scalar_one_or_none()

    if not client:
        return JSONResponse(
            status_code=401,
            content={"error": "invalid_client", "error_description": "Client not found"},
        )

    if client.is_confidential and client_secret != client.client_secret:
        return JSONResponse(
            status_code=401,
            content={"error": "invalid_client", "error_description": "Invalid client credentials"},
        )

    if not client.check_grant_type(grant_type):
        return JSONResponse(
            status_code=400,
            content={
                "error": "unauthorized_client",
                "error_description": f"Grant type '{grant_type}' not allowed",
            },
        )

    user = None
    token_scope = scope or client.scope

    if grant_type == "authorization_code":
        if not code:
            return JSONResponse(
                status_code=400,
                content={"error": "invalid_request", "error_description": "code is required"},
            )

        stmt = select(OAuth2AuthorizationCode).where(
            OAuth2AuthorizationCode.code == code,
            OAuth2AuthorizationCode.client_id == client_id,
        )
        result = await db.execute(stmt)
        auth_code = result.scalar_one_or_none()

        if not auth_code:
            return JSONResponse(
                status_code=400,
                content={
                    "error": "invalid_grant",
                    "error_description": "Invalid authorization code",
                },
            )

        if auth_code.is_expired():
            await db.delete(auth_code)
            await db.commit()
            return JSONResponse(
                status_code=400,
                content={
                    "error": "invalid_grant",
                    "error_description": "Authorization code has expired",
                },
            )

        if auth_code.redirect_uri and redirect_uri != auth_code.redirect_uri:
            return JSONResponse(
                status_code=400,
                content={"error": "invalid_grant", "error_description": "redirect_uri mismatch"},
            )

        if auth_code.code_challenge:
            if not code_verifier:
                return JSONResponse(
                    status_code=400,
                    content={
                        "error": "invalid_request",
                        "error_description": "code_verifier required",
                    },
                )

            if auth_code.code_challenge_method == "S256":
                import base64
                import hashlib

                challenge = (
                    base64.urlsafe_b64encode(hashlib.sha256(code_verifier.encode()).digest())
                    .decode()
                    .rstrip("=")
                )
            else:
                challenge = code_verifier

            if challenge != auth_code.code_challenge:
                return JSONResponse(
                    status_code=400,
                    content={
                        "error": "invalid_grant",
                        "error_description": "Invalid code_verifier",
                    },
                )

        stmt = select(User).where(User.id == auth_code.user_id)
        result = await db.execute(stmt)
        user = result.scalar_one_or_none()
        token_scope = auth_code.scope

        await db.delete(auth_code)

    elif grant_type == "password":
        if not username or not password:
            return JSONResponse(
                status_code=400,
                content={
                    "error": "invalid_request",
                    "error_description": "username and password required",
                },
            )

        stmt = select(User).where(User.username == username)
        result = await db.execute(stmt)
        user = result.scalar_one_or_none()

        if not user or not user.is_active or not verify_password(password, user.hashed_password):
            return JSONResponse(
                status_code=400,
                content={
                    "error": "invalid_grant",
                    "error_description": "Invalid username or password",
                },
            )

        logger.info(f"ROPC authentication successful for user: {username}")

    elif grant_type == "client_credentials":
        pass

    elif grant_type == "refresh_token":
        if not refresh_token:
            return JSONResponse(
                status_code=400,
                content={"error": "invalid_request", "error_description": "refresh_token required"},
            )

        stmt = select(OAuth2Token).where(
            OAuth2Token.refresh_token == refresh_token,
            OAuth2Token.client_id == client_id,
        )
        result = await db.execute(stmt)
        old_token = result.scalar_one_or_none()

        if not old_token or not old_token.is_refresh_token_active():
            return JSONResponse(
                status_code=400,
                content={"error": "invalid_grant", "error_description": "Invalid refresh token"},
            )

        old_token.revoked = True

        if old_token.user_id:
            stmt = select(User).where(User.id == old_token.user_id)
            result = await db.execute(stmt)
            user = result.scalar_one_or_none()

        token_scope = old_token.scope

    else:
        return JSONResponse(
            status_code=400,
            content={
                "error": "unsupported_grant_type",
                "error_description": f"Grant type '{grant_type}' not supported",
            },
        )

    # ROPC grants expire at midnight in tenant's timezone (force daily re-login)
    if grant_type == "password" and user:
        # Get user's tenant timezone
        tenant_timezone = "UTC"
        stmt = select(TenantUser).where(TenantUser.user_id == user.id).limit(1)
        result = await db.execute(stmt)
        tenant_user = result.scalar_one_or_none()
        if tenant_user:
            await db.refresh(tenant_user, ["tenant"])
            if tenant_user.tenant:
                tenant_timezone = tenant_user.tenant.timezone
                logger.debug(f"User {user.username} in tenant timezone: {tenant_timezone}")

        expires_in = get_seconds_until_midnight(tenant_timezone)
        include_refresh_token = False
        logger.info(
            f"ROPC token for user {user.username} expires in {expires_in}s "
            f"(midnight in {tenant_timezone})"
        )
    else:
        expires_in = settings.access_token_expire_minutes * 60
        include_refresh_token = grant_type != "client_credentials"

    token_data = generate_token(
        client=client,
        grant_type=grant_type,
        user=user,
        scope=token_scope,
        expires_in=expires_in,
        include_refresh_token=include_refresh_token,
    )

    oauth2_token = OAuth2Token(
        client_id=client.client_id,
        user_id=user.id if user else None,
        token_type=token_data["token_type"],
        access_token=token_data["access_token"],
        refresh_token=token_data.get("refresh_token"),
        scope=token_data.get("scope", ""),
        expires_in=token_data["expires_in"],
        issued_at=int(time.time()),
    )
    db.add(oauth2_token)

    logger.info(f"Token issued for client: {client_id}, grant_type: {grant_type}")

    return JSONResponse(content=token_data)


@router.get(
    "/authorize",
    response_class=HTMLResponse,
    summary="Authorization Endpoint",
    description="User authorization endpoint for authorization code flow.",
)
async def authorize_get(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
    response_type: str = Query(...),
    client_id: str = Query(...),
    redirect_uri: str | None = Query(None),
    scope: str | None = Query(None),
    state: str | None = Query(None),
    code_challenge: str | None = Query(None),
    code_challenge_method: str | None = Query(None),
    nonce: str | None = Query(None),
) -> HTMLResponse:
    """Authorization endpoint - displays login form."""
    stmt = select(OAuth2Client).where(
        OAuth2Client.client_id == client_id,
        OAuth2Client.is_active == True,  # noqa: E712
    )
    result = await db.execute(stmt)
    client = result.scalar_one_or_none()

    if not client:
        return templates.TemplateResponse(
            "error.html",
            {
                "request": request,
                "error": "invalid_client",
                "error_description": "Client not found",
            },
        )

    if response_type != "code":
        return templates.TemplateResponse(
            "error.html",
            {
                "request": request,
                "error": "unsupported_response_type",
                "error_description": "Only 'code' response type is supported",
            },
        )

    if redirect_uri and not client.check_redirect_uri(redirect_uri):
        return templates.TemplateResponse(
            "error.html",
            {
                "request": request,
                "error": "invalid_redirect_uri",
                "error_description": "Redirect URI not registered",
            },
        )

    actual_redirect_uri = redirect_uri or client.get_default_redirect_uri()
    if not actual_redirect_uri:
        return templates.TemplateResponse(
            "error.html",
            {
                "request": request,
                "error": "invalid_request",
                "error_description": "No redirect URI provided or registered",
            },
        )

    requested_scope = scope or client.scope
    allowed_scope = client.get_allowed_scope(requested_scope)

    return templates.TemplateResponse(
        "login.html",
        {
            "request": request,
            "client": client,
            "scope": allowed_scope,
            "scopes": allowed_scope.split() if allowed_scope else [],
            "redirect_uri": actual_redirect_uri,
            "state": state,
            "code_challenge": code_challenge,
            "code_challenge_method": code_challenge_method,
            "nonce": nonce,
            "response_type": response_type,
        },
    )


@router.post(
    "/authorize",
    summary="Process Authorization",
    description="Process user login and consent, issue authorization code.",
)
async def authorize_post(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
    username: str = Form(...),
    password: str = Form(...),
    client_id: str = Form(...),
    redirect_uri: str = Form(...),
    scope: str = Form(""),
    state: str | None = Form(None),
    code_challenge: str | None = Form(None),
    code_challenge_method: str | None = Form(None),
    nonce: str | None = Form(None),
    consent: str = Form("deny"),
):
    """Process authorization request."""
    stmt = select(User).where(User.username == username)
    result = await db.execute(stmt)
    user = result.scalar_one_or_none()

    stmt = select(OAuth2Client).where(OAuth2Client.client_id == client_id)
    result = await db.execute(stmt)
    client = result.scalar_one_or_none()

    if not user or not verify_password(password, user.hashed_password):
        return templates.TemplateResponse(
            "login.html",
            {
                "request": request,
                "client": client,
                "scope": scope,
                "scopes": scope.split() if scope else [],
                "redirect_uri": redirect_uri,
                "state": state,
                "code_challenge": code_challenge,
                "code_challenge_method": code_challenge_method,
                "nonce": nonce,
                "response_type": "code",
                "error": "Invalid username or password",
            },
        )

    if consent == "deny":
        params = {"error": "access_denied", "error_description": "User denied access"}
        if state:
            params["state"] = state
        return RedirectResponse(
            url=f"{redirect_uri}?{urlencode(params)}",
            status_code=status.HTTP_302_FOUND,
        )

    code = secrets.token_urlsafe(32)
    auth_code = OAuth2AuthorizationCode(
        code=code,
        client_id=client_id,
        user_id=user.id,
        redirect_uri=redirect_uri,
        scope=scope,
        nonce=nonce,
        code_challenge=code_challenge,
        code_challenge_method=code_challenge_method,
        auth_time=int(time.time()),
    )
    db.add(auth_code)

    logger.info(f"Authorization code issued for user: {username}, client: {client_id}")

    params = {"code": code}
    if state:
        params["state"] = state

    return RedirectResponse(
        url=f"{redirect_uri}?{urlencode(params)}",
        status_code=status.HTTP_302_FOUND,
    )


@router.post(
    "/revoke",
    status_code=200,
    summary="Token Revocation Endpoint",
    description="Revoke an access or refresh token (RFC 7009).",
)
async def revoke_endpoint(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
    token: str = Form(...),
    token_type_hint: str | None = Form(None),
) -> JSONResponse:
    """Token Revocation Endpoint (RFC 7009)."""
    if token_type_hint == "refresh_token":
        stmt = select(OAuth2Token).where(OAuth2Token.refresh_token == token)
    else:
        stmt = select(OAuth2Token).where(OAuth2Token.access_token == token)

    result = await db.execute(stmt)
    found_token = result.scalar_one_or_none()

    if found_token is None and token_type_hint != "refresh_token":
        stmt = select(OAuth2Token).where(OAuth2Token.refresh_token == token)
        result = await db.execute(stmt)
        found_token = result.scalar_one_or_none()

    if found_token:
        found_token.revoked = True
        logger.info(f"Token revoked for client: {found_token.client_id}")

    return JSONResponse(content={})


@router.post(
    "/introspect",
    response_model=IntrospectionResponse,
    summary="Token Introspection Endpoint",
    description="Introspect an access or refresh token (RFC 7662).",
)
async def introspect_endpoint(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
    token: str = Form(...),
    token_type_hint: str | None = Form(None),
) -> JSONResponse:
    """Token Introspection Endpoint (RFC 7662)."""
    if token_type_hint == "refresh_token":
        stmt = select(OAuth2Token).where(OAuth2Token.refresh_token == token)
    else:
        stmt = select(OAuth2Token).where(OAuth2Token.access_token == token)

    result = await db.execute(stmt)
    found_token = result.scalar_one_or_none()

    if found_token is None and token_type_hint != "refresh_token":
        stmt = select(OAuth2Token).where(OAuth2Token.refresh_token == token)
        result = await db.execute(stmt)
        found_token = result.scalar_one_or_none()

    if not found_token or found_token.is_revoked() or found_token.is_expired():
        return JSONResponse(content={"active": False})

    username = None
    if found_token.user_id:
        stmt = select(User).where(User.id == found_token.user_id)
        result = await db.execute(stmt)
        user = result.scalar_one_or_none()
        if user:
            username = user.username

    return JSONResponse(
        content={
            "active": True,
            "client_id": found_token.client_id,
            "username": username,
            "token_type": found_token.token_type,
            "scope": found_token.scope,
            "sub": str(found_token.user_id) if found_token.user_id else found_token.client_id,
            "aud": found_token.client_id,
            "iss": settings.issuer,
            "exp": found_token.get_expires_at(),
            "iat": found_token.issued_at,
        }
    )


@router.get(
    "/userinfo",
    response_model=UserInfo,
    summary="UserInfo Endpoint",
    description="OIDC UserInfo endpoint - returns claims about the authenticated user.",
)
async def userinfo_endpoint(
    current_user: Annotated[User, Depends(get_current_user)],
) -> JSONResponse:
    """OIDC UserInfo Endpoint."""
    return JSONResponse(
        content={
            "sub": str(current_user.id),
            "name": current_user.full_name,
            "preferred_username": current_user.username,
            "email": current_user.email,
            "email_verified": True,
        }
    )
