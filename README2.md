OAuth2 Authorization Server

# Endpoints Implemented

```
Endpoint | Description
POST /oauth/token | Token endpoint (all grant types)
GET/POST /oauth/authorize | Authorization endpoint with login UI
POST /oauth/revoke | Token revocation (RFC 7009)
POST /oauth/introspect | Token introspection (RFC 7662)
GET /oauth/userinfo | OIDC UserInfo
GET /.well-known/jwks.json | JWKS for JWT validation
GET /.well-known/openid-configuration | OIDC Discovery
```

# Supported Grant Types

- Authorization Code (with PKCE support)
- Resource Owner Password Credentials (ROPC)
- Client Credentials
- Refresh Token

# Quick Start

```sh
cd python-oauth2-server
uv venv && source .venv/bin/activate
uv pip install -e ".[dev]"
mkdir -p data
alembic upgrade head
python scripts/seed.py
uvicorn app.main:app --reload --port 8000
```

# Test Credentials

- Users: `testuser` / `password123`, `admin` / `admin123`
- Clients: `test-web-client` / `test-web-secret` (auth_code), `test-service-client` / `test-service-secret` (password, client_credentials)

# Features

- JWT tokens with RS256 signing
- Jinja2 login/consent UI
- SQLite + SQLAlchemy async
- Alembic migrations
- Loguru logging
- Ruff linting
- Swagger at `/docs`