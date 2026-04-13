"""Authentication API - register, login, JWT management."""

import logging
import re
from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AuthenticationError, ValidationError
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.database import get_db
from app.models.tenant import Tenant
from app.models.user import User
from app.schemas.auth import (
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["auth"])

LOCALE_DEFAULTS = {
    "en_IN": {
        "currency": "INR",
        "timezone": "Asia/Kolkata",
        "date_format": "DD/MM/YYYY",
        "number_format": "indian",
        "tax_regime": "india_gst",
        "fiscal_year_start_month": 4,
    },
    "en_US": {
        "currency": "USD",
        "timezone": "America/New_York",
        "date_format": "MM/DD/YYYY",
        "number_format": "western",
        "tax_regime": "us_quarterly",
        "fiscal_year_start_month": 1,
    },
}


@router.post("/register", response_model=TokenResponse)
async def register(body: RegisterRequest, db: AsyncSession = Depends(get_db)):
    """Create a new tenant + owner user."""
    # Check if email already exists
    existing = await db.execute(select(User).where(User.email == body.email))
    if existing.scalar_one_or_none():
        raise ValidationError("Email already registered")

    # Create slug from tenant name
    slug = re.sub(r"[^a-z0-9]+", "-", body.tenant_name.lower()).strip("-")
    existing_slug = await db.execute(select(Tenant).where(Tenant.slug == slug))
    if existing_slug.scalar_one_or_none():
        import uuid
        slug = f"{slug}-{str(uuid.uuid4())[:8]}"

    # Get locale defaults
    defaults = LOCALE_DEFAULTS.get(body.locale, LOCALE_DEFAULTS["en_IN"])

    tenant = Tenant(
        name=body.tenant_name,
        slug=slug,
        locale=body.locale,
        currency=defaults["currency"],
        timezone=body.timezone or defaults["timezone"],
        date_format=defaults["date_format"],
        number_format=defaults["number_format"],
        tax_regime=defaults["tax_regime"],
        fiscal_year_start_month=defaults["fiscal_year_start_month"],
    )
    db.add(tenant)
    await db.flush()

    user = User(
        tenant_id=tenant.id,
        email=body.email,
        password_hash=hash_password(body.password),
        full_name=body.full_name,
        role="owner",
    )
    db.add(user)
    await db.flush()
    await db.refresh(user)

    tokens = _create_tokens(user)
    logger.info("Registered tenant %s (user %s)", tenant.slug, user.email)
    return tokens


@router.post("/login", response_model=TokenResponse)
async def login(body: LoginRequest, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).where(User.email == body.email))
    user = result.scalar_one_or_none()

    if not user or not verify_password(body.password, user.password_hash):
        raise AuthenticationError("Invalid email or password")

    if not user.is_active:
        raise AuthenticationError("Account is disabled")

    user.last_login_at = datetime.now(timezone.utc)
    await db.flush()

    tokens = _create_tokens(user)
    logger.info("Login: %s", user.email)
    return tokens


@router.post("/refresh", response_model=TokenResponse)
async def refresh_token(body: RefreshRequest, db: AsyncSession = Depends(get_db)):
    try:
        payload = decode_token(body.refresh_token)
    except Exception:
        raise AuthenticationError("Invalid refresh token")

    if payload.get("type") != "refresh":
        raise AuthenticationError("Invalid token type")

    user_id = payload.get("sub")
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()

    if not user or not user.is_active:
        raise AuthenticationError("User not found or disabled")

    return _create_tokens(user)


@router.get("/me", response_model=UserResponse)
async def get_current_user_profile(db: AsyncSession = Depends(get_db)):
    """Placeholder - requires auth middleware to extract user from JWT."""
    # In full implementation, this reads from the JWT dependency
    # For now, return a helpful message
    raise AuthenticationError("Authentication required. Pass Authorization: Bearer <token> header.")


def _create_tokens(user: User) -> TokenResponse:
    data = {"sub": user.id, "tenant_id": user.tenant_id, "role": user.role}
    return TokenResponse(
        access_token=create_access_token(data),
        refresh_token=create_refresh_token(data),
    )
