"""FastAPI OAuth2 Authorization Server application."""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from loguru import logger

from app.api.routes import admin, oauth, wellknown
from app.core.config import settings
from app.core.logging import setup_logging
from app.core.security import ensure_keys_exist
from app.db.session import engine
from app.models import Base


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan events."""
    setup_logging()
    logger.info(f"Starting {settings.app_name}")
    logger.info(f"Environment: {settings.app_env}")

    ensure_keys_exist()

    Path("data").mkdir(parents=True, exist_ok=True)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Database tables created/verified")

    yield

    logger.info("Shutting down OAuth2 Authorization Server")
    await engine.dispose()


app = FastAPI(
    title=settings.app_name,
    description="""
## OAuth2 Authorization Server

A production-grade OAuth2/OIDC Authorization Server built with FastAPI and Authlib.

### Supported Grant Types
- **Authorization Code** (with PKCE support)
- **Resource Owner Password Credentials (ROPC)**
- **Client Credentials**
- **Refresh Token**

### Features
- JWT access tokens with RS256 signing
- Token introspection (RFC 7662)
- Token revocation (RFC 7009)
- OpenID Connect Discovery
- JWKS endpoint for public key distribution
    """,
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Global exception handler."""
    logger.exception(f"Unhandled exception: {exc}")
    return JSONResponse(
        status_code=500,
        content={"error": "server_error", "error_description": "An internal error occurred"},
    )


app.include_router(oauth.router)
app.include_router(wellknown.router)
app.include_router(admin.router)


@app.get("/", tags=["Health"])
async def root():
    """Root endpoint with server information."""
    return {
        "name": settings.app_name,
        "version": "1.0.0",
        "status": "healthy",
        "docs": "/docs",
        "openid_configuration": "/.well-known/openid-configuration",
    }


@app.get("/health", tags=["Health"])
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy"}
