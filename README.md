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

- **Modern Stack**
  - FastAPI with async/await
  - SQLAlchemy 2.0 with async support
  - SQLite with aiosqlite
  - Alembic for migrations
  - Loguru for logging
  - Ruff for linting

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

# Run database migrations
alembic upgrade head

# Seed test data
python scripts/seed.py

# Start the server
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### Test Credentials

After seeding, you'll have:

**Users:**
- `testuser` / `password123`
- `admin` / `admin123`

**OAuth2 Clients:**

| Client | client_id | client_secret | Grant Types |
|--------|-----------|---------------|-------------|
| Web App | `test-web-client` | `test-web-secret` | authorization_code, refresh_token |
| Mobile App | `test-mobile-client` | (none - public) | authorization_code, refresh_token |
| Service | `test-service-client` | `test-service-secret` | client_credentials, password |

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
curl -X POST http://localhost:8000/oauth/token \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -u "test-service-client:test-service-secret" \
  -d "grant_type=password" \
  -d "username=testuser" \
  -d "password=password123" \
  -d "scope=openid profile email"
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
│   │   └── security.py      # Password/JWT utils
│   ├── db/
│   │   └── session.py       # Database session
│   ├── models/
│   │   ├── base.py          # Base model
│   │   ├── oauth2.py        # OAuth2 models
│   │   └── user.py          # User model
│   ├── oauth2/
│   │   ├── grants.py        # Grant implementations
│   │   ├── server.py        # Authorization server
│   │   └── token.py         # Token generation
│   ├── templates/           # Jinja2 templates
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

## License

MIT
