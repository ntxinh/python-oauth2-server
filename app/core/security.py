"""Security utilities for password hashing and JWT keys."""

from pathlib import Path

import bcrypt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from loguru import logger

from app.core.config import settings


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plain password against a hashed password."""
    return bcrypt.checkpw(
        plain_password.encode("utf-8"),
        hashed_password.encode("utf-8"),
    )


def get_password_hash(password: str) -> str:
    """Hash a password."""
    return bcrypt.hashpw(
        password.encode("utf-8"),
        bcrypt.gensalt(),
    ).decode("utf-8")


def generate_rsa_keys() -> tuple[bytes, bytes]:
    """Generate RSA key pair for JWT signing."""
    private_key = rsa.generate_private_key(
        public_exponent=65537,
        key_size=2048,
    )

    private_pem = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )

    public_pem = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )

    return private_pem, public_pem


def ensure_keys_exist() -> tuple[Path, Path]:
    """Ensure RSA keys exist, generate if not."""
    keys_dir = settings.keys_dir
    keys_dir.mkdir(parents=True, exist_ok=True)

    private_key_path = keys_dir / "private.pem"
    public_key_path = keys_dir / "public.pem"

    if not private_key_path.exists() or not public_key_path.exists():
        logger.info("Generating new RSA key pair...")
        private_pem, public_pem = generate_rsa_keys()

        private_key_path.write_bytes(private_pem)
        public_key_path.write_bytes(public_pem)
        logger.info("RSA keys generated successfully")
    else:
        logger.debug("RSA keys already exist")

    return private_key_path, public_key_path


def load_private_key() -> bytes:
    """Load the private key for JWT signing."""
    private_key_path, _ = ensure_keys_exist()
    return private_key_path.read_bytes()


def load_public_key() -> bytes:
    """Load the public key for JWT verification."""
    _, public_key_path = ensure_keys_exist()
    return public_key_path.read_bytes()
