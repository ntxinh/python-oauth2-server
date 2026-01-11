#!/usr/bin/env python3
"""Seed script to create initial test data."""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlalchemy import select

from app.core.security import get_password_hash
from app.db.session import async_session_maker
from app.models.oauth2 import OAuth2Client
from app.models.tenant import Tenant, TenantUser
from app.models.user import User


async def seed_database():
    """Create initial users, tenants, and clients for testing."""
    async with async_session_maker() as db:
        # Create Tenants
        tenants_data = [
            {"name": "Acme Corp (US)", "timezone": "America/New_York"},
            {"name": "Tokyo Office", "timezone": "Asia/Tokyo"},
            {"name": "London Branch", "timezone": "Europe/London"},
            {"name": "Sydney Division", "timezone": "Australia/Sydney"},
        ]

        created_tenants = {}
        for tenant_data in tenants_data:
            stmt = select(Tenant).where(Tenant.name == tenant_data["name"])
            result = await db.execute(stmt)
            existing = result.scalar_one_or_none()
            if not existing:
                tenant = Tenant(name=tenant_data["name"], timezone=tenant_data["timezone"])
                db.add(tenant)
                await db.flush()
                created_tenants[tenant_data["name"]] = tenant
                print(f"✓ Created tenant: {tenant_data['name']} ({tenant_data['timezone']})")
            else:
                created_tenants[tenant_data["name"]] = existing
                print(f"• Tenant '{tenant_data['name']}' already exists")

        # Create Users
        users_data = [
            {
                "username": "testuser",
                "email": "testuser@example.com",
                "password": "password123",
                "full_name": "Test User",
                "tenant": "Acme Corp (US)",
            },
            {
                "username": "admin",
                "email": "admin@example.com",
                "password": "admin123",
                "full_name": "Admin User",
                "is_superuser": True,
                "tenant": "Acme Corp (US)",
            },
            {
                "username": "tokyo_user",
                "email": "tokyo@example.com",
                "password": "password123",
                "full_name": "Tokyo User",
                "tenant": "Tokyo Office",
            },
            {
                "username": "london_user",
                "email": "london@example.com",
                "password": "password123",
                "full_name": "London User",
                "tenant": "London Branch",
            },
            {
                "username": "sydney_user",
                "email": "sydney@example.com",
                "password": "password123",
                "full_name": "Sydney User",
                "tenant": "Sydney Division",
            },
        ]

        for user_data in users_data:
            stmt = select(User).where(User.username == user_data["username"])
            result = await db.execute(stmt)
            existing_user = result.scalar_one_or_none()

            if not existing_user:
                user = User(
                    username=user_data["username"],
                    email=user_data["email"],
                    hashed_password=get_password_hash(user_data["password"]),
                    full_name=user_data["full_name"],
                    is_active=True,
                    is_superuser=user_data.get("is_superuser", False),
                )
                db.add(user)
                await db.flush()

                # Associate user with tenant
                tenant = created_tenants.get(user_data["tenant"])
                if tenant:
                    tenant_user = TenantUser(tenant_id=tenant.id, user_id=user.id)
                    db.add(tenant_user)

                print(
                    f"✓ Created user: {user_data['username']} / {user_data['password']} "
                    f"(tenant: {user_data['tenant']})"
                )
            else:
                print(f"• User '{user_data['username']}' already exists")

        # Create OAuth2 Clients
        stmt = select(OAuth2Client).where(OAuth2Client.client_name == "Test Web App")
        result = await db.execute(stmt)
        if not result.scalar_one_or_none():
            web_client = OAuth2Client(
                client_id="test-web-client",
                client_secret="test-web-secret",
                client_name="Test Web App",
                redirect_uris="http://localhost:3000/callback http://localhost:8080/callback",
                default_redirect_uri="http://localhost:3000/callback",
                scope="openid profile email offline_access",
                grant_types="authorization_code refresh_token",
                response_types="code",
                token_endpoint_auth_method="client_secret_basic",
                is_confidential=True,
                is_active=True,
            )
            db.add(web_client)
            print("✓ Created OAuth2 client: Test Web App")
            print("  client_id: test-web-client")
            print("  client_secret: test-web-secret")
        else:
            print("• OAuth2 client 'Test Web App' already exists")

        stmt = select(OAuth2Client).where(OAuth2Client.client_name == "Test Mobile App")
        result = await db.execute(stmt)
        if not result.scalar_one_or_none():
            mobile_client = OAuth2Client(
                client_id="test-mobile-client",
                client_secret=None,
                client_name="Test Mobile App",
                redirect_uris="myapp://callback",
                default_redirect_uri="myapp://callback",
                scope="openid profile email offline_access",
                grant_types="authorization_code refresh_token",
                response_types="code",
                token_endpoint_auth_method="none",
                is_confidential=False,
                is_active=True,
            )
            db.add(mobile_client)
            print("✓ Created OAuth2 client: Test Mobile App (public, PKCE)")
            print("  client_id: test-mobile-client")
        else:
            print("• OAuth2 client 'Test Mobile App' already exists")

        stmt = select(OAuth2Client).where(OAuth2Client.client_name == "Test Backend Service")
        result = await db.execute(stmt)
        if not result.scalar_one_or_none():
            service_client = OAuth2Client(
                client_id="test-service-client",
                client_secret="test-service-secret",
                client_name="Test Backend Service",
                redirect_uris="",
                scope="openid profile email",
                grant_types="client_credentials password",
                response_types="",
                token_endpoint_auth_method="client_secret_basic",
                is_confidential=True,
                is_active=True,
            )
            db.add(service_client)
            print("✓ Created OAuth2 client: Test Backend Service")
            print("  client_id: test-service-client")
            print("  client_secret: test-service-secret")
        else:
            print("• OAuth2 client 'Test Backend Service' already exists")

        await db.commit()
        print("\n✅ Database seeding complete!")
        print("\n📋 Multi-tenancy Summary:")
        print("  • testuser, admin → Acme Corp (US) - America/New_York")
        print("  • tokyo_user → Tokyo Office - Asia/Tokyo")
        print("  • london_user → London Branch - Europe/London")
        print("  • sydney_user → Sydney Division - Australia/Sydney")
        print("\n⏰ ROPC tokens expire at midnight in each tenant's timezone")


if __name__ == "__main__":
    print("Seeding database with test data...\n")
    asyncio.run(seed_database())
