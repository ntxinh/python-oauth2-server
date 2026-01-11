"""OAuth2 Authorization Server configuration."""

from authlib.oauth2 import AuthorizationServer as BaseAuthorizationServer
from authlib.oauth2.rfc6750 import BearerTokenValidator as BaseBearerTokenValidator
from authlib.oauth2.rfc7009 import RevocationEndpoint as BaseRevocationEndpoint
from authlib.oauth2.rfc7662 import IntrospectionEndpoint as BaseIntrospectionEndpoint
from loguru import logger
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.oauth2 import OAuth2Client, OAuth2Token
from app.models.user import User
from app.oauth2.grants import (
    AuthorizationCodeGrant,
    ClientCredentialsGrant,
    PasswordGrant,
    PKCECodeChallenge,
    RefreshTokenGrant,
)
from app.oauth2.token import generate_token, save_token


class RevocationEndpoint(BaseRevocationEndpoint):
    """Token Revocation Endpoint (RFC 7009)."""

    def query_token(self, token: str, token_type_hint: str | None) -> OAuth2Token | None:
        """Query token for revocation."""
        db = self.request.db

        if token_type_hint == "refresh_token":
            stmt = select(OAuth2Token).where(OAuth2Token.refresh_token == token)
        else:
            stmt = select(OAuth2Token).where(OAuth2Token.access_token == token)

        result = db.execute(stmt)
        found_token = result.scalar_one_or_none()

        if found_token is None and token_type_hint is None:
            stmt = select(OAuth2Token).where(OAuth2Token.refresh_token == token)
            result = db.execute(stmt)
            found_token = result.scalar_one_or_none()

        return found_token

    def revoke_token(self, token: OAuth2Token, request) -> None:
        """Revoke the token."""
        token.revoked = True
        logger.info(f"Token revoked for client: {token.client_id}")


class IntrospectionEndpoint(BaseIntrospectionEndpoint):
    """Token Introspection Endpoint (RFC 7662)."""

    def query_token(self, token: str, token_type_hint: str | None) -> OAuth2Token | None:
        """Query token for introspection."""
        db = self.request.db

        if token_type_hint == "refresh_token":
            stmt = select(OAuth2Token).where(OAuth2Token.refresh_token == token)
        else:
            stmt = select(OAuth2Token).where(OAuth2Token.access_token == token)

        result = db.execute(stmt)
        found_token = result.scalar_one_or_none()

        if found_token is None and token_type_hint is None:
            stmt = select(OAuth2Token).where(OAuth2Token.refresh_token == token)
            result = db.execute(stmt)
            found_token = result.scalar_one_or_none()

        return found_token

    def introspect_token(self, token: OAuth2Token) -> dict:
        """Return introspection response."""
        if token.is_revoked() or token.is_expired():
            return {"active": False}

        return {
            "active": True,
            "client_id": token.client_id,
            "token_type": token.token_type,
            "scope": token.scope,
            "sub": str(token.user_id) if token.user_id else token.client_id,
            "aud": token.client_id,
            "iss": settings.issuer,
            "exp": token.get_expires_at(),
            "iat": token.issued_at,
        }

    def check_permission(self, token, client, request) -> bool:
        """Check if client has permission to introspect."""
        return True


class BearerTokenValidator(BaseBearerTokenValidator):
    """Bearer Token Validator for resource protection."""

    def authenticate_token(self, token_string: str) -> OAuth2Token | None:
        """Authenticate bearer token."""
        stmt = select(OAuth2Token).where(OAuth2Token.access_token == token_string)
        result = self.request.db.execute(stmt)
        return result.scalar_one_or_none()

    def request_invalid(self, request) -> bool:
        """Check if request is invalid."""
        return False

    def token_revoked(self, token: OAuth2Token) -> bool:
        """Check if token is revoked."""
        return token.is_revoked()


class AuthorizationServer(BaseAuthorizationServer):
    """Custom Authorization Server with SQLAlchemy integration."""

    def __init__(self):
        super().__init__()
        self._setup_grants()

    def _setup_grants(self) -> None:
        """Register OAuth2 grants."""
        self.register_grant(AuthorizationCodeGrant, [PKCECodeChallenge(required=False)])
        self.register_grant(PasswordGrant)
        self.register_grant(ClientCredentialsGrant)
        self.register_grant(RefreshTokenGrant)

        self.register_endpoint(RevocationEndpoint)
        self.register_endpoint(IntrospectionEndpoint)

        logger.info("OAuth2 grants registered: auth_code, password, client_credentials")

    def query_client(self, client_id: str, db: AsyncSession) -> OAuth2Client | None:
        """Query client by client_id."""
        from sqlalchemy import select

        stmt = select(OAuth2Client).where(
            OAuth2Client.client_id == client_id,
            OAuth2Client.is_active == True,  # noqa: E712
        )
        result = db.execute(stmt)
        return result.scalar_one_or_none()

    def save_token(self, token: dict, request) -> None:
        """Save token to database."""
        save_token(token, request)

    def generate_token(
        self,
        client,
        grant_type: str,
        user=None,
        scope: str = "",
        expires_in: int | None = None,
        include_refresh_token: bool = True,
    ) -> dict:
        """Generate token."""
        return generate_token(
            client=client,
            grant_type=grant_type,
            user=user,
            scope=scope,
            expires_in=expires_in,
            include_refresh_token=include_refresh_token,
        )


authorization_server = AuthorizationServer()


async def get_client(client_id: str, db: AsyncSession) -> OAuth2Client | None:
    """Get OAuth2 client by client_id."""
    stmt = select(OAuth2Client).where(
        OAuth2Client.client_id == client_id,
        OAuth2Client.is_active == True,  # noqa: E712
    )
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


async def get_user_by_id(user_id: int, db: AsyncSession) -> User | None:
    """Get user by ID."""
    stmt = select(User).where(User.id == user_id)
    result = await db.execute(stmt)
    return result.scalar_one_or_none()
