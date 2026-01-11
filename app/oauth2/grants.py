"""OAuth2 grant implementations."""

from authlib.oauth2.rfc6749 import grants
from authlib.oauth2.rfc7636 import CodeChallenge
from loguru import logger

from app.core.security import verify_password
from app.models.oauth2 import OAuth2AuthorizationCode, OAuth2Token
from app.models.user import User


class AuthorizationCodeGrant(grants.AuthorizationCodeGrant):
    """Authorization Code Grant with PKCE support."""

    TOKEN_ENDPOINT_AUTH_METHODS = ["client_secret_basic", "client_secret_post", "none"]

    def save_authorization_code(self, code: str, request) -> OAuth2AuthorizationCode:
        """Save authorization code to database."""
        code_challenge = request.data.get("code_challenge")
        code_challenge_method = request.data.get("code_challenge_method")

        auth_code = OAuth2AuthorizationCode(
            code=code,
            client_id=request.client.client_id,
            redirect_uri=request.redirect_uri or "",
            scope=request.scope or "",
            user_id=request.user.id,
            nonce=request.data.get("nonce"),
            code_challenge=code_challenge,
            code_challenge_method=code_challenge_method,
        )

        db = request.db
        db.add(auth_code)
        logger.info(f"Authorization code created for client: {request.client.client_id}")
        return auth_code

    def query_authorization_code(self, code: str, client) -> OAuth2AuthorizationCode | None:
        """Query authorization code from database."""
        from sqlalchemy import select

        db = self.request.db
        stmt = select(OAuth2AuthorizationCode).where(
            OAuth2AuthorizationCode.code == code,
            OAuth2AuthorizationCode.client_id == client.client_id,
        )
        result = db.execute(stmt)
        auth_code = result.scalar_one_or_none()

        if auth_code and not auth_code.is_expired():
            return auth_code
        return None

    def delete_authorization_code(self, authorization_code: OAuth2AuthorizationCode) -> None:
        """Delete authorization code after use."""
        db = self.request.db
        db.delete(authorization_code)
        logger.info(f"Authorization code deleted: {authorization_code.code[:8]}...")

    def authenticate_user(self, authorization_code: OAuth2AuthorizationCode) -> User | None:
        """Authenticate user from authorization code."""
        from sqlalchemy import select

        db = self.request.db
        stmt = select(User).where(User.id == authorization_code.user_id)
        result = db.execute(stmt)
        return result.scalar_one_or_none()


class PasswordGrant(grants.ResourceOwnerPasswordCredentialsGrant):
    """Resource Owner Password Credentials Grant."""

    TOKEN_ENDPOINT_AUTH_METHODS = ["client_secret_basic", "client_secret_post"]

    def authenticate_user(self, username: str, password: str) -> User | None:
        """Authenticate user by username and password."""
        from sqlalchemy import select

        db = self.request.db
        stmt = select(User).where(User.username == username)
        result = db.execute(stmt)
        user = result.scalar_one_or_none()

        if user and user.is_active and verify_password(password, user.hashed_password):
            logger.info(f"User authenticated via ROPC: {username}")
            return user

        logger.warning(f"Failed ROPC authentication for user: {username}")
        return None


class ClientCredentialsGrant(grants.ClientCredentialsGrant):
    """Client Credentials Grant."""

    TOKEN_ENDPOINT_AUTH_METHODS = ["client_secret_basic", "client_secret_post"]

    def authenticate_user(self, client) -> None:
        """Client credentials don't have a user."""
        return None


class RefreshTokenGrant(grants.RefreshTokenGrant):
    """Refresh Token Grant."""

    TOKEN_ENDPOINT_AUTH_METHODS = ["client_secret_basic", "client_secret_post", "none"]
    INCLUDE_NEW_REFRESH_TOKEN = True

    def authenticate_refresh_token(self, refresh_token: str) -> OAuth2Token | None:
        """Authenticate refresh token."""
        from sqlalchemy import select

        db = self.request.db
        stmt = select(OAuth2Token).where(OAuth2Token.refresh_token == refresh_token)
        result = db.execute(stmt)
        token = result.scalar_one_or_none()

        if token and token.is_refresh_token_active():
            return token
        return None

    def authenticate_user(self, credential: OAuth2Token) -> User | None:
        """Get user from token."""
        if credential.user_id:
            from sqlalchemy import select

            db = self.request.db
            stmt = select(User).where(User.id == credential.user_id)
            result = db.execute(stmt)
            return result.scalar_one_or_none()
        return None

    def revoke_old_credential(self, credential: OAuth2Token) -> None:
        """Revoke the old refresh token."""
        credential.revoked = True
        logger.info(f"Revoked old refresh token for client: {credential.client_id}")


class PKCECodeChallenge(CodeChallenge):
    """PKCE Code Challenge extension."""

    SUPPORTED_CODE_CHALLENGE_METHOD = ["plain", "S256"]
