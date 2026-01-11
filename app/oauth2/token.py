"""Token generation and management."""

import time

from authlib.jose import JsonWebKey, jwt
from authlib.oauth2.rfc6749 import TokenMixin
from loguru import logger

from app.core.config import settings
from app.core.security import load_private_key, load_public_key
from app.models.oauth2 import OAuth2Token


class JWTTokenGenerator:
    """JWT Token Generator for access tokens."""

    def __init__(self):
        self._private_key: bytes | None = None
        self._public_key: bytes | None = None
        self._jwk: dict | None = None

    @property
    def private_key(self) -> bytes:
        if self._private_key is None:
            self._private_key = load_private_key()
        return self._private_key

    @property
    def public_key(self) -> bytes:
        if self._public_key is None:
            self._public_key = load_public_key()
        return self._public_key

    @property
    def jwk(self) -> dict:
        if self._jwk is None:
            key = JsonWebKey.import_key(self.public_key, {"kty": "RSA"})
            self._jwk = key.as_dict()
            self._jwk["kid"] = "oauth2-server-key-1"
            self._jwk["use"] = "sig"
            self._jwk["alg"] = settings.jwt_algorithm
        return self._jwk

    def generate_access_token(
        self,
        client_id: str,
        user_id: int | None,
        scope: str,
        expires_in: int,
    ) -> str:
        """Generate a JWT access token."""
        now = int(time.time())
        payload = {
            "iss": settings.issuer,
            "sub": str(user_id) if user_id else client_id,
            "aud": client_id,
            "exp": now + expires_in,
            "iat": now,
            "nbf": now,
            "scope": scope,
            "client_id": client_id,
        }

        if user_id:
            payload["user_id"] = user_id

        header = {"alg": settings.jwt_algorithm, "kid": self.jwk["kid"]}
        token = jwt.encode(header, payload, self.private_key)
        return token.decode("utf-8")

    def generate_refresh_token(self) -> str:
        """Generate a random refresh token."""
        import secrets

        return secrets.token_urlsafe(48)

    def decode_token(self, token: str) -> dict | None:
        """Decode and verify a JWT token."""
        try:
            claims = jwt.decode(token, self.public_key)
            claims.validate()
            return dict(claims)
        except Exception as e:
            logger.warning(f"Token decode failed: {e}")
            return None


token_generator = JWTTokenGenerator()


def generate_token(
    client,
    grant_type: str,
    user=None,
    scope: str = "",
    expires_in: int | None = None,
    include_refresh_token: bool = True,
) -> dict:
    """Generate access and refresh tokens."""
    if expires_in is None:
        expires_in = settings.access_token_expire_minutes * 60

    access_token = token_generator.generate_access_token(
        client_id=client.client_id,
        user_id=user.id if user else None,
        scope=scope,
        expires_in=expires_in,
    )

    token_data = {
        "token_type": "Bearer",
        "access_token": access_token,
        "expires_in": expires_in,
        "scope": scope,
    }

    if include_refresh_token and grant_type != "client_credentials":
        token_data["refresh_token"] = token_generator.generate_refresh_token()

    return token_data


def save_token(token_data: dict, request) -> OAuth2Token:
    """Save token to database."""
    db = request.db
    user = request.user

    oauth2_token = OAuth2Token(
        client_id=request.client.client_id,
        user_id=user.id if user else None,
        token_type=token_data["token_type"],
        access_token=token_data["access_token"],
        refresh_token=token_data.get("refresh_token"),
        scope=token_data.get("scope", ""),
        expires_in=token_data["expires_in"],
        issued_at=int(time.time()),
    )

    db.add(oauth2_token)
    logger.info(f"Token saved for client: {request.client.client_id}")
    return oauth2_token


def query_token(access_token: str, token_type_hint: str | None = None) -> TokenMixin | None:
    """Query token from database (for introspection/revocation)."""
    pass
