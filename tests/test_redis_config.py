import pytest

from app.core.config import Settings


@pytest.fixture(autouse=True)
def clean_redis_environment(monkeypatch):
    variables = [
        "REDIS_ENABLED",
        "REDIS_URL",
        "REDIS_CONNECT_TIMEOUT_SECONDS",
        "REDIS_SOCKET_TIMEOUT_SECONDS",
        "REDIS_MAX_CONNECTIONS",
        "REDIS_KEY_PREFIX",
    ]

    for variable in variables:
        monkeypatch.delenv(variable, raising=False)


def test_redis_disabled_by_default():
    config = Settings()

    assert config.REDIS_ENABLED is False
    assert config.REDIS_URL == ""
    assert config.REDIS_CONNECT_TIMEOUT_SECONDS == 2.0
    assert config.REDIS_SOCKET_TIMEOUT_SECONDS == 2.0
    assert config.REDIS_MAX_CONNECTIONS == 20
    assert config.REDIS_KEY_PREFIX == "ledgersplit"


@pytest.mark.parametrize(
    "url",
    [
        "redis://localhost:6379/0",
        "redis://redis:6379/0",
        "rediss://localhost:6379/0",
    ],
)
def test_accepts_valid_redis_configuration(monkeypatch, url):
    monkeypatch.setenv("REDIS_ENABLED", "true")
    monkeypatch.setenv("REDIS_URL", url)
    monkeypatch.setenv("REDIS_CONNECT_TIMEOUT_SECONDS", "3")
    monkeypatch.setenv("REDIS_SOCKET_TIMEOUT_SECONDS", "4")
    monkeypatch.setenv("REDIS_MAX_CONNECTIONS", "50")
    monkeypatch.setenv("REDIS_KEY_PREFIX", "ledger-test")

    config = Settings()

    assert config.REDIS_ENABLED is True
    assert config.REDIS_URL == url
    assert config.REDIS_CONNECT_TIMEOUT_SECONDS == 3.0
    assert config.REDIS_SOCKET_TIMEOUT_SECONDS == 4.0
    assert config.REDIS_MAX_CONNECTIONS == 50
    assert config.REDIS_KEY_PREFIX == "ledger-test"


@pytest.mark.parametrize(
    "value",
    ["yes", "no", "1", "0", "invalid", ""],
)
def test_rejects_invalid_redis_enabled(monkeypatch, value):
    monkeypatch.setenv("REDIS_ENABLED", value)

    with pytest.raises(ValueError, match="REDIS_ENABLED"):
        Settings()


@pytest.mark.parametrize(
    "url",
    [
        "",
        "localhost:6379",
        "http://localhost:6379",
        "redis://",
        "redis://localhost:6379/0#fragment",
        "redis://localhost:invalid",
        "redis://localhost:99999",
    ],
)
def test_rejects_invalid_redis_url(monkeypatch, url):
    monkeypatch.setenv("REDIS_ENABLED", "true")
    monkeypatch.setenv("REDIS_URL", url)

    with pytest.raises(ValueError):
        Settings()


@pytest.mark.parametrize(
    "variable",
    [
        "REDIS_CONNECT_TIMEOUT_SECONDS",
        "REDIS_SOCKET_TIMEOUT_SECONDS",
    ],
)
@pytest.mark.parametrize(
    "value",
    ["0", "-1", "nan", "inf", "-inf", "invalid"],
)
def test_rejects_invalid_redis_timeout(
    monkeypatch,
    variable,
    value,
):
    monkeypatch.setenv(variable, value)

    with pytest.raises(ValueError):
        Settings()


@pytest.mark.parametrize(
    "value",
    ["0", "-1", "1.5", "invalid"],
)
def test_rejects_invalid_connection_pool_size(
    monkeypatch,
    value,
):
    monkeypatch.setenv("REDIS_MAX_CONNECTIONS", value)

    with pytest.raises(ValueError):
        Settings()


@pytest.mark.parametrize(
    "value",
    ["", " ", "ledger split", "ledger\t split"],
)
def test_rejects_invalid_redis_key_prefix(
    monkeypatch,
    value,
):
    monkeypatch.setenv("REDIS_KEY_PREFIX", value)

    with pytest.raises(ValueError, match="REDIS_KEY_PREFIX"):
        Settings()