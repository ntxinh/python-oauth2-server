"""API Pydantic schemas."""

from pydantic import BaseModel, EmailStr, Field


class TokenRequest(BaseModel):
    """Token request schema."""

    grant_type: str = Field(..., description="Grant type")
    code: str | None = Field(None, description="Authorization code")
    redirect_uri: str | None = Field(None, description="Redirect URI")
    client_id: str | None = Field(None, description="Client ID")
    client_secret: str | None = Field(None, description="Client secret")
    username: str | None = Field(None, description="Username for ROPC")
    password: str | None = Field(None, description="Password for ROPC")
    refresh_token: str | None = Field(None, description="Refresh token")
    scope: str | None = Field(None, description="Requested scope")
    code_verifier: str | None = Field(None, description="PKCE code verifier")


class TokenResponse(BaseModel):
    """Token response schema."""

    access_token: str
    token_type: str = "Bearer"
    expires_in: int
    refresh_token: str | None = None
    scope: str | None = None


class IntrospectionRequest(BaseModel):
    """Token introspection request."""

    token: str = Field(..., description="Token to introspect")
    token_type_hint: str | None = Field(None, description="Type hint")


class IntrospectionResponse(BaseModel):
    """Token introspection response."""

    active: bool
    scope: str | None = None
    client_id: str | None = None
    username: str | None = None
    token_type: str | None = None
    exp: int | None = None
    iat: int | None = None
    nbf: int | None = None
    sub: str | None = None
    aud: str | None = None
    iss: str | None = None


class RevocationRequest(BaseModel):
    """Token revocation request."""

    token: str = Field(..., description="Token to revoke")
    token_type_hint: str | None = Field(None, description="Type hint")


class UserInfo(BaseModel):
    """OIDC UserInfo response."""

    sub: str
    name: str | None = None
    preferred_username: str | None = None
    email: str | None = None
    email_verified: bool | None = None


class ErrorResponse(BaseModel):
    """OAuth2 error response."""

    error: str
    error_description: str | None = None
    error_uri: str | None = None


class UserCreate(BaseModel):
    """User creation schema."""

    username: str = Field(..., min_length=3, max_length=255)
    email: EmailStr
    password: str = Field(..., min_length=8)
    full_name: str | None = None


class UserResponse(BaseModel):
    """User response schema."""

    id: int
    username: str
    email: str
    full_name: str | None
    is_active: bool

    model_config = {"from_attributes": True}


class ClientCreate(BaseModel):
    """OAuth2 client creation schema."""

    client_name: str = Field(..., min_length=1, max_length=100)
    redirect_uris: list[str] = Field(default_factory=list)
    scope: str = "openid profile email"
    grant_types: list[str] = Field(default=["authorization_code", "refresh_token"])
    response_types: list[str] = Field(default=["code"])
    token_endpoint_auth_method: str = "client_secret_basic"
    is_confidential: bool = True


class ClientResponse(BaseModel):
    """OAuth2 client response schema."""

    client_id: str
    client_secret: str | None
    client_name: str
    redirect_uris: str
    scope: str
    grant_types: str
    response_types: str
    is_confidential: bool

    model_config = {"from_attributes": True}
