import argparse
import os
import secrets
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def generate_secrets(environment: str) -> Path:
    if environment not in ("local", "ci"):
        raise ValueError("Unsupported environment")

    output_path = (
        PROJECT_ROOT
        / "k8s"
        / "overlays"
        / environment
        / "secrets.env"
    )

    postgres_password = secrets.token_hex(32)
    jwt_secret = secrets.token_hex(48)
    proxy_token = secrets.token_hex(32)

    database_url = (
        "postgresql+psycopg://ledger:"
        f"{postgres_password}@db:5432/ledger"
    )

    content = (
        f"POSTGRES_PASSWORD={postgres_password}\n"
        f"DATABASE_URL={database_url}\n"
        f"JWT_SECRET_KEY={jwt_secret}\n"
        f"LEDGERSPLIT_PROXY_TOKEN={proxy_token}\n"
    )

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    descriptor = os.open(
        output_path,
        os.O_WRONLY | os.O_CREAT | os.O_EXCL,
        0o600,
    )

    with os.fdopen(
        descriptor, "w", encoding="utf-8"
    ) as secret_file:
        secret_file.write(content)

    return output_path


def main():
    parser = argparse.ArgumentParser(
        description="Generate isolated LedgerSplit Kubernetes secrets"
    )

    parser.add_argument(
        "--environment",
        choices=["local", "ci"],
        required=True,
    )

    args = parser.parse_args()

    try:
        path = generate_secrets(args.environment)

    except FileExistsError:
        parser.exit(
            1,
            "Secret file already exists. "
            "Refusing to overwrite existing credentials.\n",
        )

    print(
        "Secret file generated successfully: "
        f"{path.relative_to(PROJECT_ROOT)}"
    )


if __name__ == "__main__":
    main()