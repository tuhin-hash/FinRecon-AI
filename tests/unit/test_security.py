"""Unit tests for security helpers (Argon2 hashing and JWT tokens)."""
import jwt
import pytest

from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)


def test_password_hashing_and_verification():
    raw = "StrongP@ssword123!"
    hashed = hash_password(raw)
    assert hashed != raw
    assert verify_password(raw, hashed) is True
    assert verify_password("WrongPassword!", hashed) is False


def test_jwt_create_and_decode():
    token = create_access_token(subject="42", role="analyst")
    payload = decode_access_token(token)
    assert payload["sub"] == "42"
    assert payload["role"] == "analyst"


def test_jwt_invalid_token_raises():
    with pytest.raises(jwt.PyJWTError):
        decode_access_token("not.a.valid.token")
