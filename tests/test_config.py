import pytest

from app.core.config import Settings


def test_email_configuration_defaults_to_smtp_and_supports_brevo(monkeypatch):
    for name in ("EMAIL_PROVIDER", "BREVO_API_KEY", "EMAIL_FROM_ADDRESS"):
        monkeypatch.delenv(name, raising=False)
    local = Settings()
    assert local.EMAIL_PROVIDER == "smtp"
    assert local.BREVO_API_KEY == ""
    assert local.EMAIL_FROM_ADDRESS == "no-reply@ledgersplit.local"

    monkeypatch.setenv("EMAIL_PROVIDER", " Brevo ")
    monkeypatch.setenv("BREVO_API_KEY", "synthetic-test-key")
    assert Settings().EMAIL_FROM_ADDRESS == ""
    monkeypatch.setenv("EMAIL_FROM_ADDRESS", "no-reply@example.com")
    config = Settings()
    assert config.EMAIL_PROVIDER == "brevo"
    assert config.BREVO_API_KEY == "synthetic-test-key"
    assert config.EMAIL_FROM_ADDRESS == "no-reply@example.com"

    monkeypatch.setenv("EMAIL_PROVIDER", "unsupported")
    with pytest.raises(ValueError, match="EMAIL_PROVIDER must be smtp or brevo"):
        Settings()


def test_rejects_zero_token_expiration(monkeypatch):
    monkeypatch.setenv("ACCESS_TOKEN_EXPIRE_MINUTES", "0")

    with pytest.raises(ValueError):
        Settings()

def test_rejects_negative_token_expiration(monkeypatch):
    monkeypatch.setenv("ACCESS_TOKEN_EXPIRE_MINUTES", "-10")

    with pytest.raises(ValueError):
        Settings()


def test_rejects_weak_jwt_secret(monkeypatch):
    monkeypatch.setenv("JWT_SECRET_KEY", "abc123")

    with pytest.raises(ValueError):
        Settings()


@pytest.mark.parametrize(
    "invalid_origin",
    [
        "*",
        "null",
        "",
        "example.com",
        "ftp://example.com",
        "https://example.com/path",
        "https://example.com?query=1",
        "https://example.com#fragment",
        "https://user:password@example.com",
        "https://example.com:invalid",
        "https://example.com:99999",
        "https://*.example.com",
        "https://example.com/",
        "https://exam ple.com",
    ],
)
def test_rejects_invalid_trusted_origin(
    monkeypatch,
    invalid_origin,
):
    monkeypatch.setenv(
        "TRUSTED_ORIGINS",
        invalid_origin,
    )

    with pytest.raises(ValueError):
        Settings()


def test_accepts_valid_trusted_origins(monkeypatch):
    monkeypatch.setenv(
        "TRUSTED_ORIGINS",
        "http://localhost:5173,https://example.com",
    )

    config = Settings()

    assert config.TRUSTED_ORIGINS == [
        "http://localhost:5173",
        "https://example.com",
    ]


def test_database_pool_defaults(monkeypatch):
    monkeypatch.delenv("DB_POOL_SIZE", raising=False)
    monkeypatch.delenv("DB_MAX_OVERFLOW", raising=False)
    monkeypatch.delenv("DB_POOL_TIMEOUT", raising=False)

    config = Settings()

    assert config.DB_POOL_SIZE == 20
    assert config.DB_MAX_OVERFLOW == 10
    assert config.DB_POOL_TIMEOUT == 30


def test_database_pool_custom_configuration(monkeypatch):
    monkeypatch.setenv("DB_POOL_SIZE", "5")
    monkeypatch.setenv("DB_MAX_OVERFLOW", "2")
    monkeypatch.setenv("DB_POOL_TIMEOUT", "10")

    config = Settings()

    assert config.DB_POOL_SIZE == 5
    assert config.DB_MAX_OVERFLOW == 2
    assert config.DB_POOL_TIMEOUT == 10


def test_database_pool_accepts_zero_overflow(monkeypatch):
    monkeypatch.setenv("DB_MAX_OVERFLOW", "0")

    assert Settings().DB_MAX_OVERFLOW == 0


@pytest.mark.parametrize(
    "name,value",
    [
        ("DB_POOL_SIZE", "0"),
        ("DB_POOL_SIZE", "-1"),
        ("DB_MAX_OVERFLOW", "-1"),
        ("DB_POOL_TIMEOUT", "0"),
        ("DB_POOL_TIMEOUT", "-1"),
        ("DB_POOL_SIZE", "invalid"),
        ("DB_MAX_OVERFLOW", "invalid"),
        ("DB_POOL_TIMEOUT", "invalid"),
    ],
)
def test_database_pool_rejects_invalid_configuration(
    monkeypatch, name, value
):
    monkeypatch.setenv(name, value)

    with pytest.raises(ValueError):
        Settings()
