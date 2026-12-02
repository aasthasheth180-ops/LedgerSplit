from datetime import datetime, timedelta, timezone

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.account_security import normalize_email
from app.core.security import (
    generate_password_reset_token,
    hash_password_reset_token,
)
from app.models.password_reset_token import PasswordResetToken
from app.models.user import User
from app.core.security import hash_password
from app.models.auth_session import AuthSession

PASSWORD_RESET_EXPIRE_MINUTES = 15


def create_password_reset_token(
    db: Session,
    email: str,
) -> str | None:

    normalized_email = normalize_email(email)

    try:
        user = db.scalar(
            select(User)
            .where(User.email == normalized_email)
            .with_for_update()
            .execution_options(populate_existing=True)
        )

        if (
            user is None
            or not user.is_active
            or user.hashed_password is None
        ):
            db.rollback()
            return None

        now = datetime.now(timezone.utc)

        # Invalidate previously issued reset tokens.
        db.execute(
            update(PasswordResetToken)
            .where(
                PasswordResetToken.user_id == user.id,
                PasswordResetToken.used_at.is_(None),
            )
            .values(used_at=now)
        )

        raw_token = generate_password_reset_token()

        reset_token = PasswordResetToken(
            user_id=user.id,
            token_hash=hash_password_reset_token(raw_token),
            expires_at=now + timedelta(
                minutes=PASSWORD_RESET_EXPIRE_MINUTES
            ),
        )

        db.add(reset_token)
        db.commit()

        return raw_token

    except Exception:
        db.rollback()
        raise

class InvalidPasswordResetTokenError(Exception):
    pass


def reset_password(
    db: Session,
    raw_token: str,
    new_password: str,
) -> None:

    try:
        if not raw_token or len(raw_token) != 43:
            raise InvalidPasswordResetTokenError()

        if not 12 <= len(new_password) <= 128:
            raise ValueError(
                "Password must contain 12 to 128 characters"
            )

        token_hash = hash_password_reset_token(raw_token)

        user_id = db.scalar(
            select(PasswordResetToken.user_id)
            .where(
                PasswordResetToken.token_hash == token_hash
            )
        )

        if user_id is None:
            raise InvalidPasswordResetTokenError()

        # Lock the user first to maintain consistent lock ordering.
        user = db.scalar(
            select(User)
            .where(User.id == user_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )

        if (
            user is None
            or not user.is_active
            or user.hashed_password is None
        ):
            raise InvalidPasswordResetTokenError()

        reset_token = db.scalar(
            select(PasswordResetToken)
            .where(
                PasswordResetToken.token_hash == token_hash,
                PasswordResetToken.user_id == user.id,
            )
            .with_for_update()
            .execution_options(populate_existing=True)
        )

        now = datetime.now(timezone.utc)

        if (
            reset_token is None
            or reset_token.used_at is not None
            or reset_token.expires_at <= now
        ):
            raise InvalidPasswordResetTokenError()

        # Update the password.
        user.hashed_password = hash_password(new_password)

        # Invalidate all outstanding password-reset tokens.
        db.execute(
            update(PasswordResetToken)
            .where(
                PasswordResetToken.user_id == user.id,
                PasswordResetToken.used_at.is_(None),
            )
            .values(used_at=now)
        )

        # Revoke all existing authentication sessions.
        db.execute(
            update(AuthSession)
            .where(
                AuthSession.user_id == user.id,
                AuthSession.revoked_at.is_(None),
            )
            .values(revoked_at=now)
        )

        db.commit()

    except Exception:
        db.rollback()
        raise