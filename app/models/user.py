"""User model."""

from sqlalchemy import Boolean, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class User(Base, TimestampMixin):
    """User model for resource owners."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_superuser: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    tokens: Mapped[list["OAuth2Token"]] = relationship(  # noqa: F821
        "OAuth2Token",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    authorization_codes: Mapped[list["OAuth2AuthorizationCode"]] = relationship(  # noqa: F821
        "OAuth2AuthorizationCode",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    tenant_memberships: Mapped[list["TenantUser"]] = relationship(  # noqa: F821
        "TenantUser",
        back_populates="user",
        cascade="all, delete-orphan",
    )

    def get_user_id(self) -> int:
        """Get user ID for authlib."""
        return self.id

    def __repr__(self) -> str:
        return f"<User(id={self.id}, username={self.username})>"
