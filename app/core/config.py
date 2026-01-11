"""Application configuration."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # Application
    app_name: str = "OAuth2 Authorization Server"
    app_env: str = "development"
    debug: bool = False
    secret_key: str = "change-me-in-production"

    # Database
    database_url: str = "sqlite+aiosqlite:///./data/oauth2.db"

    # JWT/Token
    jwt_algorithm: str = "RS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7
    authorization_code_expire_seconds: int = 600

    # Server
    host: str = "0.0.0.0"  # noqa: S104
    port: int = 8000

    # CORS
    cors_origins: str = "http://localhost:3000,http://localhost:8080"

    # Logging
    log_level: str = "INFO"
    log_format: str = (
        "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
        "<level>{level: <8}</level> | "
        "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - "
        "<level>{message}</level>"
    )

    @property
    def cors_origins_list(self) -> list[str]:
        """Parse CORS origins into a list."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def base_dir(self) -> Path:
        """Get the base directory of the project."""
        return Path(__file__).resolve().parent.parent.parent

    @property
    def keys_dir(self) -> Path:
        """Get the keys directory."""
        return self.base_dir / "keys"

    @property
    def templates_dir(self) -> Path:
        """Get the templates directory."""
        return self.base_dir / "app" / "templates"

    @property
    def issuer(self) -> str:
        """Get the OAuth2 issuer URL."""
        return f"http://{self.host}:{self.port}"


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()


settings = get_settings()
