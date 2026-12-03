import pytest

from app.core.config import Settings


RATE_LIMIT_DEFAULTS = {
    "LOGIN_IP_LIMIT": 30,
    "LOGIN_IP_WINDOW_SECONDS": 300,
    "LOGIN_ACCOUNT_LIMIT": 5,
    "LOGIN_ACCOUNT_WINDOW_SECONDS": 900,
    "REGISTER_IP_LIMIT": 10,
    "REGISTER_IP_WINDOW_SECONDS": 3600,
    "GOOGLE_LOGIN_IP_LIMIT": 30,
    "GOOGLE_LOGIN_IP_WINDOW_SECONDS": 300,
    "GOOGLE_CHALLENGE_IP_LIMIT": 30,
    "GOOGLE_CHALLENGE_IP_WINDOW_SECONDS": 300,
    "FORGOT_PASSWORD_IP_LIMIT": 10,
    "FORGOT_PASSWORD_IP_WINDOW_SECONDS": 900,
    "FORGOT_PASSWORD_ACCOUNT_LIMIT": 3,
    "FORGOT_PASSWORD_ACCOUNT_WINDOW_SECONDS": 3600,
    "RESET_PASSWORD_IP_LIMIT": 10,
    "RESET_PASSWORD_IP_WINDOW_SECONDS": 900,
}


@pytest.fixture(autouse=True)
def clean_rate_limit_environment(monkeypatch):
    monkeypatch.setenv("REDIS_ENABLED", "false")
    monkeypatch.delenv("RATE_LIMIT_ENABLED", raising=False)

    for name in RATE_LIMIT_DEFAULTS:
        monkeypatch.delenv(name, raising=False)


def test_rate_limiting_disabled_by_default():
    config = Settings()

    assert config.RATE_LIMIT_ENABLED is False


@pytest.mark.parametrize(
    "name, expected",
    RATE_LIMIT_DEFAULTS.items(),
)
def test_default_rate_limit_values(name, expected):
    config = Settings()

    assert getattr(config, name) == expected


@pytest.mark.parametrize(
    "value",
    ["yes", "no", "1", "0", "invalid", ""],
)
def test_invalid_rate_limit_enabled(monkeypatch, value):
    monkeypatch.setenv("RATE_LIMIT_ENABLED", value)

    with pytest.raises(
        ValueError,
        match="RATE_LIMIT_ENABLED",
    ):
        Settings()


def test_rate_limiting_requires_redis(monkeypatch):
    monkeypatch.setenv("RATE_LIMIT_ENABLED", "true")

    with pytest.raises(
        ValueError,
        match="Rate limiting requires Redis",
    ):
        Settings()


def test_rate_limiting_enabled_with_redis(monkeypatch):
    monkeypatch.setenv("REDIS_ENABLED", "true")
    monkeypatch.setenv("RATE_LIMIT_ENABLED", "true")
    monkeypatch.setenv("REDIS_URL", "redis://127.0.0.1:6379/15")

    config = Settings()

    assert config.REDIS_ENABLED is True
    assert config.RATE_LIMIT_ENABLED is True


@pytest.mark.parametrize("name", RATE_LIMIT_DEFAULTS)
@pytest.mark.parametrize("value", ["0", "-1", "abc", "1.5"])
def test_invalid_rate_limit_values(
    monkeypatch,
    name,
    value,
):
    monkeypatch.setenv(name, value)

    with pytest.raises(ValueError):
        Settings()


@pytest.mark.parametrize("name", RATE_LIMIT_DEFAULTS)
def test_rate_limit_minimum(monkeypatch, name):
    monkeypatch.setenv(name, "1")

    config = Settings()

    assert getattr(config, name) == 1


@pytest.mark.parametrize("name", RATE_LIMIT_DEFAULTS)
def test_rate_limit_maximum(monkeypatch, name):
    maximum = (
        604800
        if name.endswith("_WINDOW_SECONDS")
        else 1_000_000
    )

    monkeypatch.setenv(name, str(maximum))

    config = Settings()

    assert getattr(config, name) == maximum


@pytest.mark.parametrize("name", RATE_LIMIT_DEFAULTS)
def test_rate_limit_above_maximum(monkeypatch, name):
    maximum = (
        604800
        if name.endswith("_WINDOW_SECONDS")
        else 1_000_000
    )

    monkeypatch.setenv(name, str(maximum + 1))

    with pytest.raises(ValueError, match=name):
        Settings()


def test_custom_login_configuration(monkeypatch):
    monkeypatch.setenv("LOGIN_IP_LIMIT", "15")
    monkeypatch.setenv("LOGIN_IP_WINDOW_SECONDS", "120")

    config = Settings()

    assert config.LOGIN_IP_LIMIT == 15
    assert config.LOGIN_IP_WINDOW_SECONDS == 120
