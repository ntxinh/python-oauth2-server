# OAuth2 Authorization Server

A production-grade OAuth2/OIDC Authorization Server built with Python, FastAPI, and Authlib.

## Features

- **OAuth2 Grant Types**
  - Authorization Code (with PKCE support)
  - Resource Owner Password Credentials (ROPC)
  - Client Credentials
  - Refresh Token

- **OpenID Connect (OIDC)**
  - Discovery endpoint (`/.well-known/openid-configuration`)
  - JWKS endpoint (`/.well-known/jwks.json`)
  - UserInfo endpoint (`/oauth/userinfo`)

- **Token Management**
  - JWT access tokens with RS256 signing
  - Token introspection (RFC 7662)
  - Token revocation (RFC 7009)

- **Multi-Tenancy**
  - Tenant-based user organization
  - Per-tenant timezone configuration
  - ROPC tokens expire at midnight in tenant's timezone (daily re-login)

- **Modern Stack**
  - FastAPI with async/await
  - SQLAlchemy 2.0 with async support
  - SQLite with aiosqlite
  - Alembic for migrations
  - Loguru for logging
  - Ruff for linting
  - TailwindCSS for UI

## Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/oauth/token` | POST | Token endpoint (all grant types) |
| `/oauth/authorize` | GET/POST | Authorization endpoint (login/consent UI) |
| `/oauth/revoke` | POST | Token revocation (RFC 7009) |
| `/oauth/introspect` | POST | Token introspection (RFC 7662) |
| `/oauth/userinfo` | GET | OIDC UserInfo endpoint |
| `/.well-known/openid-configuration` | GET | OIDC Discovery document |
| `/.well-known/jwks.json` | GET | JSON Web Key Set |

## Database Schema

```
┌─────────────┐       ┌──────────────┐       ┌─────────────┐
│   tenants   │       │ tenant_users │       │    users    │
├─────────────┤       ├──────────────┤       ├─────────────┤
│ id          │───┐   │ id           │   ┌───│ id          │
│ name        │   └──▶│ tenant_id    │   │   │ username    │
│ timezone    │       │ user_id      │◀──┘   │ email       │
│ created_at  │       │ created_at   │       │ password    │
│ updated_at  │       │ updated_at   │       │ full_name   │
└─────────────┘       └──────────────┘       │ is_active   │
                                             │ created_at  │
┌─────────────────┐                          │ updated_at  │
│ oauth2_clients  │                          └─────────────┘
├─────────────────┤                                 │
│ id              │                                 │
│ client_id       │       ┌─────────────────┐       │
│ client_secret   │       │  oauth2_tokens  │       │
│ client_name     │       ├─────────────────┤       │
│ redirect_uris   │◀──────│ client_id       │       │
│ scope           │       │ user_id         │◀──────┘
│ grant_types     │       │ access_token    │
│ response_types  │       │ refresh_token   │
│ is_confidential │       │ scope           │
│ is_active       │       │ expires_in      │
└─────────────────┘       │ issued_at       │
                          │ revoked         │
                          └─────────────────┘
```

## Quick Start

### Prerequisites

- Python 3.11+
- [uv](https://github.com/astral-sh/uv) (recommended) or pip

### Installation

```bash
# Clone the repository
cd python-oauth2-server

# Create virtual environment and install dependencies
uv venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
uv pip install -e ".[dev]"

# Copy environment file
cp .env.example .env

# Create data directory
mkdir -p data

# Run database migrations
alembic upgrade head

# Seed test data
python scripts/seed.py

# Start the server
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### Test Credentials

After seeding, you'll have:

**Users & Tenants:**

| Username | Password | Tenant | Timezone |
|----------|----------|--------|----------|
| `testuser` | `password123` | Acme Corp (US) | America/New_York |
| `admin` | `admin123` | Acme Corp (US) | America/New_York |
| `tokyo_user` | `password123` | Tokyo Office | Asia/Tokyo |
| `london_user` | `password123` | London Branch | Europe/London |
| `sydney_user` | `password123` | Sydney Division | Australia/Sydney |

**OAuth2 Clients:**

| Client | client_id | client_secret | Grant Types |
|--------|-----------|---------------|-------------|
| Web App | `test-web-client` | `test-web-secret` | authorization_code, refresh_token |
| Mobile App | `test-mobile-client` | (none - public) | authorization_code, refresh_token |
| Service | `test-service-client` | `test-service-secret` | client_credentials, password |

## Multi-Tenancy & Timezone-Based Token Expiration

When using **Resource Owner Password Credentials (ROPC)** grant type:

1. The server looks up the user's tenant membership
2. Gets the tenant's configured timezone (e.g., `Asia/Tokyo`)
3. Calculates seconds until midnight in that timezone
4. Issues a token that expires at midnight (minimum 1 hour)
5. No refresh token is issued — **users must re-login daily**

This ensures users in different timezones experience consistent daily session expiration at their local midnight.

### Example: Token Expiration by Timezone

| User | Tenant Timezone | Current Time (UTC) | Token Expires At |
|------|-----------------|-------------------|------------------|
| testuser | America/New_York (UTC-5) | 14:00 UTC | 05:00 UTC (midnight ET) |
| tokyo_user | Asia/Tokyo (UTC+9) | 14:00 UTC | 15:00 UTC (midnight JST) |
| london_user | Europe/London (UTC+0) | 14:00 UTC | 00:00 UTC (midnight GMT) |

## Usage Examples

### Authorization Code Flow

1. Redirect user to:
```
http://localhost:8000/oauth/authorize?
  response_type=code&
  client_id=test-web-client&
  redirect_uri=http://localhost:3000/callback&
  scope=openid profile email&
  state=random-state
```

2. Exchange code for tokens:
```bash
curl -X POST http://localhost:8000/oauth/token \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "grant_type=authorization_code" \
  -d "code=<authorization_code>" \
  -d "redirect_uri=http://localhost:3000/callback" \
  -d "client_id=test-web-client" \
  -d "client_secret=test-web-secret"
```

### Authorization Code Flow with PKCE

```bash
# Generate code_verifier and code_challenge
CODE_VERIFIER=$(openssl rand -base64 32 | tr -dc 'a-zA-Z0-9-._~')
CODE_CHALLENGE=$(echo -n "$CODE_VERIFIER" | openssl sha256 -binary | base64 | tr '+/' '-_' | tr -d '=')

# Redirect to authorize with PKCE
http://localhost:8000/oauth/authorize?
  response_type=code&
  client_id=test-mobile-client&
  redirect_uri=myapp://callback&
  scope=openid profile&
  code_challenge=$CODE_CHALLENGE&
  code_challenge_method=S256

# Exchange code with verifier
curl -X POST http://localhost:8000/oauth/token \
  -d "grant_type=authorization_code" \
  -d "code=<authorization_code>" \
  -d "redirect_uri=myapp://callback" \
  -d "client_id=test-mobile-client" \
  -d "code_verifier=$CODE_VERIFIER"
```

### Resource Owner Password Credentials (ROPC)

```bash
# Token expires at midnight in user's tenant timezone
curl -X POST http://localhost:8000/oauth/token \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -u "test-service-client:test-service-secret" \
  -d "grant_type=password" \
  -d "username=tokyo_user" \
  -d "password=password123" \
  -d "scope=openid profile email"
```

Response includes `expires_in` calculated to midnight in Asia/Tokyo:
```json
{
  "access_token": "eyJ...",
  "token_type": "Bearer",
  "expires_in": 36000,
  "scope": "openid profile email"
}
```

### Client Credentials

```bash
curl -X POST http://localhost:8000/oauth/token \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -u "test-service-client:test-service-secret" \
  -d "grant_type=client_credentials" \
  -d "scope=openid"
```

### Token Introspection

```bash
curl -X POST http://localhost:8000/oauth/introspect \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -u "test-web-client:test-web-secret" \
  -d "token=<access_token>"
```

### Token Revocation

```bash
curl -X POST http://localhost:8000/oauth/revoke \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "token=<access_token>"
```

### UserInfo

```bash
curl http://localhost:8000/oauth/userinfo \
  -H "Authorization: Bearer <access_token>"
```

## Project Structure

```
python-oauth2-server/
├── alembic/                 # Database migrations
│   ├── versions/
│   │   ├── 001_initial.py
│   │   └── 002_add_tenants.py
│   └── env.py
├── app/
│   ├── api/
│   │   ├── routes/
│   │   │   ├── admin.py     # Admin endpoints
│   │   │   ├── oauth.py     # OAuth2 endpoints
│   │   │   └── wellknown.py # Discovery endpoints
│   │   ├── deps.py          # Dependencies
│   │   └── schemas.py       # Pydantic schemas
│   ├── core/
│   │   ├── config.py        # Settings
│   │   ├── logging.py       # Loguru setup
│   │   ├── security.py      # Password/JWT utils
│   │   └── timezone.py      # Timezone utilities
│   ├── db/
│   │   └── session.py       # Database session
│   ├── models/
│   │   ├── base.py          # Base model
│   │   ├── oauth2.py        # OAuth2 models
│   │   ├── tenant.py        # Tenant models
│   │   └── user.py          # User model
│   ├── oauth2/
│   │   ├── grants.py        # Grant implementations
│   │   ├── server.py        # Authorization server
│   │   └── token.py         # Token generation
│   ├── templates/           # Jinja2 + TailwindCSS templates
│   │   ├── base.html
│   │   ├── login.html
│   │   ├── consent.html
│   │   └── error.html
│   └── main.py              # FastAPI app
├── scripts/
│   └── seed.py              # Database seeding
├── keys/                    # RSA keys (auto-generated)
├── data/                    # SQLite database
├── .env                     # Environment variables
├── alembic.ini
├── pyproject.toml
└── README.md
```

## Development

```bash
# Run linting
ruff check .

# Run formatting
ruff format .

# Run migrations
alembic upgrade head

# Create new migration
alembic revision --autogenerate -m "description"
```

## API Documentation

- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc
- OpenAPI JSON: http://localhost:8000/openapi.json

## Security Considerations

- In production, use a proper secret key (`SECRET_KEY`)
- Store RSA keys securely
- Use HTTPS for all endpoints
- Implement rate limiting
- Consider using Redis for token storage
- Add proper client authentication for introspection/revocation
- Review and restrict CORS origins
- Validate timezone strings against known IANA timezones

## License

MIT
