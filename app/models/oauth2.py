"""OAuth2 models for authlib integration."""

import time
from typing import TYPE_CHECKING

from authlib.oauth2.rfc6749 import (
    AuthorizationCodeMixin,
    ClientMixin,
    TokenMixin,
)
from sqlalchemy import Boolean, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.user import User


class OAuth2Client(Base, TimestampMixin, ClientMixin):
    """OAuth2 Client model."""

    __tablename__ = "oauth2_clients"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    client_id: Mapped[str] = mapped_column(String(48), unique=True, index=True, nullable=False)
    client_secret: Mapped[str | None] = mapped_column(String(120), nullable=True)
    client_name: Mapped[str] = mapped_column(String(100), nullable=False)

    redirect_uris: Mapped[str] = mapped_column(Text, default="", nullable=False)
    default_redirect_uri: Mapped[str | None] = mapped_column(String(512), nullable=True)
    scope: Mapped[str] = mapped_column(Text, default="", nullable=False)
    response_types: Mapped[str] = mapped_column(Text, default="code", nullable=False)
    grant_types: Mapped[str] = mapped_column(
        Text,
        default="authorization_code",
        nullable=False,
    )
    token_endpoint_auth_method: Mapped[str] = mapped_column(
        String(48),
        default="client_secret_basic",
        nullable=False,
    )

    is_confidential: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    tokens: Mapped[list["OAuth2Token"]] = relationship(
        "OAuth2Token",
        back_populates="client",
        cascade="all, delete-orphan",
    )
    authorization_codes: Mapped[list["OAuth2AuthorizationCode"]] = relationship(
        "OAuth2AuthorizationCode",
        back_populates="client",
        cascade="all, delete-orphan",
    )

    def get_client_id(self) -> str:
        return self.client_id

    def get_default_redirect_uri(self) -> str | None:
        return self.default_redirect_uri

    def get_allowed_scope(self, scope: str) -> str:
        if not scope:
            return self.scope
        allowed = set(self.scope.split())
        requested = set(scope.split())
        return " ".join(allowed & requested)

    def check_redirect_uri(self, redirect_uri: str) -> bool:
        if not redirect_uri:
            return False
        uris = self.redirect_uris.split()
        return redirect_uri in uris

    def check_client_secret(self, client_secret: str) -> bool:
        return self.client_secret == client_secret

    def check_endpoint_auth_method(self, method: str, endpoint: str) -> bool:
        if endpoint == "token":
            return self.token_endpoint_auth_method == method
        return True

    def check_response_type(self, response_type: str) -> bool:
        allowed = self.response_types.split()
        return response_type in allowed

    def check_grant_type(self, grant_type: str) -> bool:
        allowed = self.grant_types.split()
        return grant_type in allowed

    def __repr__(self) -> str:
        return f"<OAuth2Client(id={self.id}, client_id={self.client_id})>"


class OAuth2Token(Base, TimestampMixin, TokenMixin):
    """OAuth2 Token model."""

    __tablename__ = "oauth2_tokens"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=True,
    )
    client_id: Mapped[str] = mapped_column(
        String(48),
        ForeignKey("oauth2_clients.client_id", ondelete="CASCADE"),
        nullable=False,
    )

    token_type: Mapped[str] = mapped_column(String(40), default="Bearer", nullable=False)
    access_token: Mapped[str] = mapped_column(String(2048), unique=True, index=True, nullable=False)
    refresh_token: Mapped[str | None] = mapped_column(
        String(512), unique=True, index=True, nullable=True
    )
    scope: Mapped[str] = mapped_column(Text, default="", nullable=False)
    expires_in: Mapped[int] = mapped_column(Integer, default=3600, nullable=False)
    issued_at: Mapped[int] = mapped_column(
        Integer, default=lambda: int(time.time()), nullable=False
    )
    revoked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    user: Mapped["User"] = relationship("User", back_populates="tokens")
    client: Mapped["OAuth2Client"] = relationship("OAuth2Client", back_populates="tokens")

    def get_client_id(self) -> str:
        return self.client_id

    def get_scope(self) -> str:
        return self.scope

    def get_expires_in(self) -> int:
        return self.expires_in

    def get_expires_at(self) -> int:
        return self.issued_at + self.expires_in

    def is_refresh_token_active(self) -> bool:
        if self.revoked:
            return False
        expires_at = self.issued_at + self.expires_in * 2
        return int(time.time()) < expires_at

    def is_expired(self) -> bool:
        return int(time.time()) >= self.get_expires_at()

    def is_revoked(self) -> bool:
        return self.revoked

    def __repr__(self) -> str:
        return f"<OAuth2Token(id={self.id}, client_id={self.client_id})>"


class OAuth2AuthorizationCode(Base, TimestampMixin, AuthorizationCodeMixin):
    """OAuth2 Authorization Code model."""

    __tablename__ = "oauth2_authorization_codes"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    client_id: Mapped[str] = mapped_column(
        String(48),
        ForeignKey("oauth2_clients.client_id", ondelete="CASCADE"),
        nullable=False,
    )

    code: Mapped[str] = mapped_column(String(120), unique=True, index=True, nullable=False)
    redirect_uri: Mapped[str] = mapped_column(Text, default="", nullable=False)
    scope: Mapped[str] = mapped_column(Text, default="", nullable=False)
    nonce: Mapped[str | None] = mapped_column(String(120), nullable=True)
    auth_time: Mapped[int] = mapped_column(
        Integer, default=lambda: int(time.time()), nullable=False
    )

    code_challenge: Mapped[str | None] = mapped_column(String(128), nullable=True)
    code_challenge_method: Mapped[str | None] = mapped_column(String(10), nullable=True)

    user: Mapped["User"] = relationship("User", back_populates="authorization_codes")
    client: Mapped["OAuth2Client"] = relationship(
        "OAuth2Client", back_populates="authorization_codes"
    )

    def get_redirect_uri(self) -> str:
        return self.redirect_uri

    def get_scope(self) -> str:
        return self.scope

    def get_nonce(self) -> str | None:
        return self.nonce

    def get_auth_time(self) -> int:
        return self.auth_time

    def is_expired(self) -> bool:
        from app.core.config import settings

        return int(time.time()) > self.auth_time + settings.authorization_code_expire_seconds

    def __repr__(self) -> str:
        return f"<OAuth2AuthorizationCode(id={self.id}, client_id={self.client_id})>"
