"""Offline JWT compatibility and authentication regression tests."""
from datetime import datetime, timedelta, timezone

import jwt
from app.core.config import settings
from app.core.security import (
    create_access_token,
    create_refresh_token,
    generate_password_reset_token,
    verify_password_reset_token,
    verify_refresh_token,
    verify_token,
)


def test_signed_token_round_trip():
    token = create_access_token({"sub": "42"})
    assert verify_token(token)["sub"] == "42"


def test_invalid_signatures_and_expiry_rejected():
    assert verify_token(create_access_token({"sub": "42"}, timedelta(seconds=-60))) is None
    wrong = jwt.encode({"sub": "42", "exp": datetime.now(timezone.utc) + timedelta(minutes=5)},
                       "other-test-key-at-least-thirty-two-bytes", algorithm="HS256")
    assert verify_token(wrong) is None
    no_exp = jwt.encode({"sub": "42"}, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    assert verify_token(no_exp) is None
    assert verify_token("not-a-token") is None


def test_purpose_specific_token_round_trip():
    refresh = create_refresh_token(42)
    reset = generate_password_reset_token("fixture@example.invalid")
    assert verify_refresh_token(refresh) == 42
    assert verify_password_reset_token(reset) == "fixture@example.invalid"
    assert verify_refresh_token(reset) is None
    assert verify_password_reset_token(refresh) is None
