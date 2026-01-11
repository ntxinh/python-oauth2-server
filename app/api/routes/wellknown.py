"""Well-known endpoints for OIDC discovery."""

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.core.config import settings
from app.oauth2.token import token_generator

router = APIRouter(tags=["Discovery"])


@router.get(
    "/.well-known/openid-configuration",
    summary="OpenID Configuration",
    description="OIDC Discovery document for automatic client configuration.",
)
async def openid_configuration() -> JSONResponse:
    """OpenID Connect Discovery endpoint."""
    issuer = settings.issuer

    return JSONResponse(
        content={
            "issuer": issuer,
            "authorization_endpoint": f"{issuer}/oauth/authorize",
            "token_endpoint": f"{issuer}/oauth/token",
            "userinfo_endpoint": f"{issuer}/oauth/userinfo",
            "revocation_endpoint": f"{issuer}/oauth/revoke",
            "introspection_endpoint": f"{issuer}/oauth/introspect",
            "jwks_uri": f"{issuer}/.well-known/jwks.json",
            "response_types_supported": ["code"],
            "response_modes_supported": ["query"],
            "grant_types_supported": [
                "authorization_code",
                "password",
                "client_credentials",
                "refresh_token",
            ],
            "subject_types_supported": ["public"],
            "id_token_signing_alg_values_supported": [settings.jwt_algorithm],
            "token_endpoint_auth_methods_supported": [
                "client_secret_basic",
                "client_secret_post",
                "none",
            ],
            "scopes_supported": ["openid", "profile", "email", "offline_access"],
            "claims_supported": [
                "sub",
                "iss",
                "aud",
                "exp",
                "iat",
                "name",
                "email",
                "preferred_username",
            ],
            "code_challenge_methods_supported": ["plain", "S256"],
            "revocation_endpoint_auth_methods_supported": [
                "client_secret_basic",
                "client_secret_post",
            ],
            "introspection_endpoint_auth_methods_supported": [
                "client_secret_basic",
                "client_secret_post",
            ],
        }
    )


@router.get(
    "/.well-known/jwks.json",
    summary="JSON Web Key Set",
    description="Public keys for JWT validation.",
)
async def jwks_endpoint() -> JSONResponse:
    """JSON Web Key Set endpoint."""
    jwk = token_generator.jwk

    return JSONResponse(
        content={
            "keys": [
                {
                    "kty": jwk.get("kty", "RSA"),
                    "use": "sig",
                    "kid": jwk.get("kid", "oauth2-server-key-1"),
                    "alg": settings.jwt_algorithm,
                    "n": jwk.get("n"),
                    "e": jwk.get("e"),
                }
            ]
        }
    )
