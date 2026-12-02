"""Password policy, JWT claims and configuration safety."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from app.core.config import Settings
from app.core.errors import UnauthorizedError, UnprocessableError
from app.core.security import (
    JWT_ALGORITHM,
    assert_password_policy,
    create_access_token,
    decode_access_token,
    generate_refresh_token,
    hash_password,
    hash_refresh_token,
    password_policy_errors,
    token_type,
    verify_dummy_password,
    verify_password,
)

SECRET = "unit-test-secret-key-that-is-long-enough"


def settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "_env_file": None,
        "environment": "test",
        "secret_key": SECRET,
    }
    values.update(overrides)
    return Settings(**values)  # type: ignore[arg-type]


def test_managed_database_urls_gain_the_psycopg_driver() -> None:
    assert (
        settings(database_url="postgres://u:p@host:5432/db").database_url
        == "postgresql+psycopg://u:p@host:5432/db"
    )
    assert (
        settings(database_url="postgresql://u:p@host/db").database_url
        == "postgresql+psycopg://u:p@host/db"
    )
    assert (
        settings(database_url="postgresql+psycopg://u:p@host/db").database_url
        == "postgresql+psycopg://u:p@host/db"
    )


def test_password_hash_roundtrip_and_rejection() -> None:
    digest = hash_password("CorrectHorse123")
    assert digest != "CorrectHorse123"
    assert verify_password("CorrectHorse123", digest)
    assert not verify_password("WrongHorse123", digest)
    assert not verify_password("CorrectHorse123", "not-a-hash")


def test_dummy_verification_does_not_raise() -> None:
    assert verify_dummy_password("anything") is None


def test_password_policy_accepts_strong_password() -> None:
    assert password_policy_errors("StrongPass123", "asha@example.com") == []
    assert_password_policy("StrongPass123", "asha@example.com")


@pytest.mark.parametrize(
    ("password", "fragment"),
    [
        ("Short1", "at least 10"),
        ("1234567890", "letter"),
        ("onlyletters", "digit"),
        ("x" * 129 + "1", "at most 128"),
        ("Asha@Example.com", "email"),
    ],
)
def test_password_policy_errors(password: str, fragment: str) -> None:
    errors = password_policy_errors(password, "asha@example.com")
    assert any(fragment in error for error in errors)
    with pytest.raises(UnprocessableError) as caught:
        assert_password_policy(password, "asha@example.com")
    assert caught.value.status_code == 422
    assert caught.value.code == "VALIDATION_ERROR"


def test_access_token_claims() -> None:
    user_id = uuid.uuid4()
    issued = datetime.now(UTC).replace(microsecond=0)
    token = create_access_token(user_id, "ADMIN", settings(), now=issued)
    claims = decode_access_token(token.token, settings())
    assert claims.subject == user_id
    assert claims.role == "ADMIN"
    expected_ttl = settings().access_token_ttl_minutes
    assert claims.expires_at == issued + timedelta(minutes=expected_ttl)
    assert claims.jti == token.jti
    assert token.expires_in == settings().access_token_ttl_seconds


def test_expired_token_is_rejected() -> None:
    issued = datetime.now(UTC) - timedelta(hours=2)
    payload = {
        "sub": str(uuid.uuid4()),
        "role": "CUSTOMER",
        "iat": int(issued.timestamp()),
        "exp": int((issued + timedelta(minutes=5)).timestamp()),
        "jti": str(uuid.uuid4()),
        "type": "access",
    }
    token = jwt.encode(payload, SECRET, algorithm=JWT_ALGORITHM)
    with pytest.raises(UnauthorizedError) as caught:
        decode_access_token(token, settings())
    assert caught.value.code == "TOKEN_EXPIRED"


def test_wrong_signature_and_garbage_are_invalid() -> None:
    token = create_access_token(uuid.uuid4(), "CUSTOMER", settings()).token
    tampered = token[:-2] + ("AA" if not token.endswith("AA") else "BB")
    for value in (tampered, "garbage", ""):
        with pytest.raises(UnauthorizedError) as caught:
            decode_access_token(value, settings())
        assert caught.value.code == "TOKEN_INVALID"


def test_wrong_token_type_is_invalid() -> None:
    payload = {
        "sub": str(uuid.uuid4()),
        "role": "CUSTOMER",
        "iat": int(datetime.now(UTC).timestamp()),
        "exp": int((datetime.now(UTC) + timedelta(minutes=5)).timestamp()),
        "jti": str(uuid.uuid4()),
        "type": "refresh",
    }
    token = jwt.encode(payload, SECRET, algorithm=JWT_ALGORITHM)
    assert token_type(token) == "unknown"
    with pytest.raises(UnauthorizedError) as caught:
        decode_access_token(token, settings())
    assert caught.value.code == "TOKEN_INVALID"


def test_bad_subject_and_missing_claims_are_invalid() -> None:
    base = {
        "sub": "not-a-uuid",
        "role": "CUSTOMER",
        "iat": int(datetime.now(UTC).timestamp()),
        "exp": int((datetime.now(UTC) + timedelta(minutes=5)).timestamp()),
        "jti": str(uuid.uuid4()),
        "type": "access",
    }
    token = jwt.encode(base, SECRET, algorithm=JWT_ALGORITHM)
    with pytest.raises(UnauthorizedError):
        decode_access_token(token, settings())

    missing = dict(base)
    missing.pop("jti")
    missing["sub"] = str(uuid.uuid4())
    token = jwt.encode(missing, SECRET, algorithm=JWT_ALGORITHM)
    with pytest.raises(UnauthorizedError):
        decode_access_token(token, settings())


def test_refresh_tokens_are_random_and_hashed() -> None:
    first = generate_refresh_token()
    second = generate_refresh_token()
    assert first != second
    assert len(first) >= 40
    assert hash_refresh_token(first) == hash_refresh_token(first)
    assert hash_refresh_token(first) != hash_refresh_token(second)
    assert len(hash_refresh_token(first)) == 64


def test_production_configuration_rejects_unsafe_values() -> None:
    base: dict[str, object] = {
        "_env_file": None,
        "environment": "production",
        "secret_key": "a" * 40,
        "cookie_secure": True,
        "cors_origins": ["https://app.example.com"],
    }
    assert Settings(**base).is_production  # type: ignore[arg-type]

    with pytest.raises(ValueError, match="SECRET_KEY"):
        Settings(**{**base, "secret_key": "short"})  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="COOKIE_SECURE"):
        Settings(**{**base, "cookie_secure": False})  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="CORS_ORIGINS"):
        Settings(**{**base, "cors_origins": ["*"]})  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="seed passwords"):
        Settings(**{**base, "seed_on_start": True})  # type: ignore[arg-type]
    assert Settings(
        **{  # type: ignore[arg-type]
            **base,
            "seed_on_start": True,
            "allow_weak_demo_credentials": True,
        }
    ).is_production
    with pytest.raises(ValueError, match="METRICS_TOKEN"):
        Settings(**{**base, "metrics_enabled": True})  # type: ignore[arg-type]


def test_cors_origins_parse_comma_separated_string() -> None:
    parsed = settings(cors_origins="https://a.example, https://b.example")
    assert parsed.cors_origins == ["https://a.example", "https://b.example"]
