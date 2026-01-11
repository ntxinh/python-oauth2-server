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
from app.models.user import User


async def seed_database():
    """Create initial users and clients for testing."""
    async with async_session_maker() as db:
        stmt = select(User).where(User.username == "testuser")
        result = await db.execute(stmt)
        if not result.scalar_one_or_none():
            user = User(
                username="testuser",
                email="testuser@example.com",
                hashed_password=get_password_hash("password123"),
                full_name="Test User",
                is_active=True,
            )
            db.add(user)
            print("✓ Created user: testuser / password123")
        else:
            print("• User 'testuser' already exists")

        stmt = select(User).where(User.username == "admin")
        result = await db.execute(stmt)
        if not result.scalar_one_or_none():
            admin = User(
                username="admin",
                email="admin@example.com",
                hashed_password=get_password_hash("admin123"),
                full_name="Admin User",
                is_active=True,
                is_superuser=True,
            )
            db.add(admin)
            print("✓ Created user: admin / admin123")
        else:
            print("• User 'admin' already exists")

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


if __name__ == "__main__":
    print("Seeding database with test data...\n")
    asyncio.run(seed_database())
