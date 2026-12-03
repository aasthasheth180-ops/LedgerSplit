from urllib.parse import urlsplit

import pytest

from scripts import generate_k8s_secrets as generator


@pytest.fixture
def isolated_root(monkeypatch, tmp_path):
    monkeypatch.setattr(
        generator, "PROJECT_ROOT", tmp_path
    )

    return tmp_path


def read_values(path):
    return dict(
        line.split("=", 1)
        for line in path.read_text(
            encoding="utf-8"
        ).splitlines()
    )


def test_generate_local_secrets(isolated_root):
    path = generator.generate_secrets("local")

    assert path == (
        isolated_root
        / "k8s"
        / "overlays"
        / "local"
        / "secrets.env"
    )

    assert path.is_file()


def test_required_secret_keys(isolated_root):
    path = generator.generate_secrets("local")
    values = read_values(path)

    assert set(values) == {
        "POSTGRES_PASSWORD",
        "DATABASE_URL",
        "JWT_SECRET_KEY",
        "LEDGERSPLIT_PROXY_TOKEN",
    }


def test_secret_lengths(isolated_root):
    values = read_values(
        generator.generate_secrets("local")
    )

    assert len(values["POSTGRES_PASSWORD"]) == 64
    assert len(values["JWT_SECRET_KEY"]) == 96
    assert len(values["LEDGERSPLIT_PROXY_TOKEN"]) == 64


def test_database_password_matches(isolated_root):
    values = read_values(
        generator.generate_secrets("local")
    )

    database_url = urlsplit(values["DATABASE_URL"])

    assert database_url.username == "ledger"
    assert database_url.password == values["POSTGRES_PASSWORD"]
    assert database_url.hostname == "db"
    assert database_url.port == 5432
    assert database_url.path == "/ledger"


def test_local_and_ci_credentials_are_different(
    isolated_root,
):
    local = read_values(
        generator.generate_secrets("local")
    )

    ci = read_values(
        generator.generate_secrets("ci")
    )

    assert local["POSTGRES_PASSWORD"] != ci["POSTGRES_PASSWORD"]
    assert local["JWT_SECRET_KEY"] != ci["JWT_SECRET_KEY"]


def test_existing_secrets_cannot_be_overwritten(
    isolated_root,
):
    path = generator.generate_secrets("local")
    original = path.read_bytes()

    with pytest.raises(FileExistsError):
        generator.generate_secrets("local")

    assert path.read_bytes() == original


@pytest.mark.parametrize(
    "environment",
    ["production", "staging", "../invalid"],
)
def test_invalid_environment(
    isolated_root, environment
):
    with pytest.raises(ValueError):
        generator.generate_secrets(environment)