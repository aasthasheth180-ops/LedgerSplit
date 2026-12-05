import math
import os
from urllib.parse import urlsplit

from dotenv import load_dotenv

load_dotenv()


class Settings:
    def __init__(self):
        self.APP_NAME = os.getenv("APP_NAME", "LedgerSplit API")
        self.APP_ENV = os.getenv("APP_ENV", "development")
        self.APP_VERSION = os.getenv("APP_VERSION", "0.1.0")
        self.GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "").strip()

        self.DATABASE_URL = os.getenv("DATABASE_URL")
        self.TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL")

        # Database connection pool configuration
        self.DB_POOL_SIZE = int(os.getenv("DB_POOL_SIZE", "20"))
        self.DB_MAX_OVERFLOW = int(os.getenv("DB_MAX_OVERFLOW", "10"))
        self.DB_POOL_TIMEOUT = int(os.getenv("DB_POOL_TIMEOUT", "30"))

        if self.DB_POOL_SIZE <= 0:
            raise ValueError("DB_POOL_SIZE must be greater than zero")

        if self.DB_MAX_OVERFLOW < 0:
            raise ValueError("DB_MAX_OVERFLOW must be nonnegative")

        if self.DB_POOL_TIMEOUT <= 0:
            raise ValueError("DB_POOL_TIMEOUT must be greater than zero")

        self.JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY")
        self.JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
        if self.JWT_SECRET_KEY is not None:
            if len(self.JWT_SECRET_KEY) < 32:
                raise ValueError(
                    "JWT_SECRET_KEY must contain at least 32 characters"
                )

        self.ACCESS_TOKEN_EXPIRE_MINUTES = int(
            os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30")
        )

        if self.ACCESS_TOKEN_EXPIRE_MINUTES <= 0:
            raise ValueError(
                "ACCESS_TOKEN_EXPIRE_MINUTES must be greater than zero"
            )

        if self.JWT_ALGORITHM != "HS256":
            raise ValueError("JWT_ALGORITHM must be HS256")
        if self.APP_ENV.lower() == "production":
            secret = self.JWT_SECRET_KEY or ""
            if len(secret) < 32 or len(set(secret)) < 12 or secret == "replace-with-a-long-random-secret":
                raise ValueError("Production requires a strong JWT secret")
            if not 1 <= self.ACCESS_TOKEN_EXPIRE_MINUTES <= 60:
                raise ValueError("Production access tokens must expire within 60 minutes")
            if not self.DATABASE_URL:
                raise ValueError("Production requires DATABASE_URL")

        # Refresh-token session configuration
        self.REFRESH_COOKIE_NAME = "ledgersplit_refresh"

        self.REFRESH_COOKIE_SECURE = self.APP_ENV.lower() != "development"

        self.REFRESH_COOKIE_SAMESITE = "lax"

        self.REFRESH_COOKIE_PATH = os.getenv( "REFRESH_COOKIE_PATH", "/auth")

        self.SESSION_EXPIRE_DAYS = int(
            os.getenv("SESSION_EXPIRE_DAYS", "7")
        )

        self.REMEMBER_ME_EXPIRE_DAYS = int(
            os.getenv("REMEMBER_ME_EXPIRE_DAYS", "30")
        )

        if self.SESSION_EXPIRE_DAYS <= 0:
            raise ValueError(
                "SESSION_EXPIRE_DAYS must be greater than zero"
            )

        if self.REMEMBER_ME_EXPIRE_DAYS < self.SESSION_EXPIRE_DAYS:
            raise ValueError(
                "REMEMBER_ME_EXPIRE_DAYS must be at least SESSION_EXPIRE_DAYS"
            )


        # Redis configuration
        redis_enabled = os.getenv(
            "REDIS_ENABLED", "false"
        ).strip().lower()

        if redis_enabled not in ("true", "false"):
            raise ValueError(
                "REDIS_ENABLED must be true or false"
            )

        self.REDIS_ENABLED = redis_enabled == "true"

        self.REDIS_URL = os.getenv(
            "REDIS_URL", ""
        ).strip()

        self.REDIS_CONNECT_TIMEOUT_SECONDS = float(
            os.getenv("REDIS_CONNECT_TIMEOUT_SECONDS", "2")
        )

        self.REDIS_SOCKET_TIMEOUT_SECONDS = float(
            os.getenv("REDIS_SOCKET_TIMEOUT_SECONDS", "2")
        )

        self.REDIS_MAX_CONNECTIONS = int(
            os.getenv("REDIS_MAX_CONNECTIONS", "20")
        )

        self.REDIS_KEY_PREFIX = os.getenv(
            "REDIS_KEY_PREFIX", "ledgersplit"
        ).strip()

        if self.REDIS_ENABLED:
            parsed_redis = urlsplit(self.REDIS_URL)

            if (
                parsed_redis.scheme not in ("redis", "rediss")
                or not parsed_redis.hostname
                or parsed_redis.fragment
            ):
                raise ValueError(
                    "REDIS_URL must be a valid Redis URL"
                )

            _ = parsed_redis.port

        if (
            not math.isfinite(self.REDIS_CONNECT_TIMEOUT_SECONDS)
            or self.REDIS_CONNECT_TIMEOUT_SECONDS <= 0
        ):
            raise ValueError(
                "REDIS_CONNECT_TIMEOUT_SECONDS must be positive and finite"
            )

        if (
            not math.isfinite(self.REDIS_SOCKET_TIMEOUT_SECONDS)
            or self.REDIS_SOCKET_TIMEOUT_SECONDS <= 0
        ):
            raise ValueError(
                "REDIS_SOCKET_TIMEOUT_SECONDS must be positive and finite"
            )

        if self.REDIS_MAX_CONNECTIONS <= 0:
            raise ValueError(
                "REDIS_MAX_CONNECTIONS must be greater than zero"
            )

        if (
            not self.REDIS_KEY_PREFIX
            or any(char.isspace() for char in self.REDIS_KEY_PREFIX)
        ):
            raise ValueError(
                "REDIS_KEY_PREFIX must be nonempty and contain no whitespace"
            )


        # Authentication rate limiting
        rate_limit_enabled = os.getenv(
            "RATE_LIMIT_ENABLED", "false"
        ).strip().lower()

        if rate_limit_enabled not in ("true", "false"):
            raise ValueError(
                "RATE_LIMIT_ENABLED must be true or false"
            )

        self.RATE_LIMIT_ENABLED = (
            rate_limit_enabled == "true"
        )

        if self.RATE_LIMIT_ENABLED and not self.REDIS_ENABLED:
            raise ValueError(
                "Rate limiting requires Redis to be enabled"
            )

        rate_limit_defaults = {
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

        for name, default in rate_limit_defaults.items():
            value = int(os.getenv(name, str(default)))

            maximum = (
                604800
                if name.endswith("_WINDOW_SECONDS")
                else 1_000_000
            )

            if not 1 <= value <= maximum:
                raise ValueError(
                    f"{name} must be between 1 and {maximum}"
                )

            setattr(self, name, value)

        # Local/configurable password recovery email delivery
        self.EMAIL_PROVIDER = os.getenv("EMAIL_PROVIDER", "smtp").strip().lower()
        if self.EMAIL_PROVIDER not in {"smtp", "brevo"}:
            raise ValueError("EMAIL_PROVIDER must be smtp or brevo")
        self.BREVO_API_KEY = os.getenv("BREVO_API_KEY", "").strip()
        self.SMTP_HOST = os.getenv("SMTP_HOST", "").strip()
        self.SMTP_PORT = int(os.getenv("SMTP_PORT", "1025"))
        self.SMTP_USERNAME = os.getenv("SMTP_USERNAME", "").strip()
        self.SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
        self.SMTP_USE_TLS = os.getenv(
            "SMTP_USE_TLS", "false"
        ).strip().lower() == "true"
        self.SMTP_USE_SSL = os.getenv(
            "SMTP_USE_SSL", "false"
        ).strip().lower() == "true"
        self.EMAIL_FROM_ADDRESS = os.getenv(
            "EMAIL_FROM_ADDRESS",
            "" if self.EMAIL_PROVIDER == "brevo" else "no-reply@ledgersplit.local",
        ).strip()
        self.PASSWORD_RESET_URL_BASE = os.getenv(
            "PASSWORD_RESET_URL_BASE",
            "http://localhost:5173/reset-password",
        ).rstrip("/")

        if not 1 <= self.SMTP_PORT <= 65535:
            raise ValueError("SMTP_PORT must be between 1 and 65535")
        if self.SMTP_USE_TLS and self.SMTP_USE_SSL:
            raise ValueError("SMTP_USE_TLS and SMTP_USE_SSL cannot both be true")

        # Safe non-authoritative Redis cache TTL
        self.CACHE_TTL_SECONDS = int(
            os.getenv("CACHE_TTL_SECONDS", "300")
        )
        if not 1 <= self.CACHE_TTL_SECONDS <= 3600:
            raise ValueError(
                "CACHE_TTL_SECONDS must be between 1 and 3600"
            )

        # Trusted frontend origins
        self.TRUSTED_ORIGINS = [
            origin.strip()
            for origin in os.getenv(
                "TRUSTED_ORIGINS",
                "http://localhost:5173",
            ).split(",")
            if origin.strip()
        ]

        if not self.TRUSTED_ORIGINS:
            raise ValueError("TRUSTED_ORIGINS must not be empty")

        if "*" in self.TRUSTED_ORIGINS:
            raise ValueError("Wildcard trusted origins are not allowed")

        for origin in self.TRUSTED_ORIGINS:
            parsed = urlsplit(origin)

            if (
                parsed.scheme not in ("http", "https")
                or not parsed.hostname
                or parsed.username is not None
                or parsed.password is not None
                or parsed.path
                or parsed.query
                or parsed.fragment
                or origin != f"{parsed.scheme}://{parsed.netloc}"
                or any(char.isspace() for char in origin)
                or "*" in origin
            ):
                raise ValueError(
                    "TRUSTED_ORIGINS must contain valid HTTP or HTTPS origins"
                )

            _ = parsed.port
            if self.APP_ENV.lower() == "production" and parsed.scheme != "https":
                raise ValueError("Production trusted origins must use HTTPS")



settings = Settings()
