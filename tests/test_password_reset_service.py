from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from sqlalchemy import select

from app.core.security import (
    hash_password,
    hash_password_reset_token,
    verify_password
)
from app.models.user import User
from app.models.password_reset_token import PasswordResetToken
from app.services.password_reset_service import (
    create_password_reset_token,
    reset_password,
    InvalidPasswordResetTokenError,
)
from app.models.auth_session import AuthSession
from app.services.session_service import (
    create_auth_session,
    validate_refresh_token,
    InvalidRefreshTokenError,
)


@pytest.fixture
def reset_user(db_session):
    user = User(
        full_name="Password Reset Test User",
        email=f"reset_{uuid4().hex}@example.com",
        hashed_password=hash_password("OldPassword123!"),
        is_active=True,
    )

    db_session.add(user)
    db_session.commit()

    return user


def test_create_password_reset_token(db_session, reset_user):
    raw_token = create_password_reset_token(
        db=db_session,
        email=reset_user.email,
    )

    assert raw_token is not None
    assert len(raw_token) == 43

    saved_token = db_session.scalar(
        select(PasswordResetToken).where(
            PasswordResetToken.user_id == reset_user.id
        )
    )

    assert saved_token is not None
    assert saved_token.used_at is None


def test_reset_token_stored_as_hash(db_session, reset_user):
    raw_token = create_password_reset_token(
        db=db_session,
        email=reset_user.email,
    )

    saved_token = db_session.scalar(
        select(PasswordResetToken).where(
            PasswordResetToken.user_id == reset_user.id
        )
    )

    assert saved_token is not None
    assert saved_token.token_hash != raw_token
    assert len(saved_token.token_hash) == 64

    assert saved_token.token_hash == (
        hash_password_reset_token(raw_token)
    )


def test_password_reset_token_expiration(db_session, reset_user):
    before = datetime.now(timezone.utc)

    create_password_reset_token(
        db=db_session,
        email=reset_user.email,
    )

    after = datetime.now(timezone.utc)

    saved_token = db_session.scalar(
        select(PasswordResetToken).where(
            PasswordResetToken.user_id == reset_user.id
        )
    )

    assert saved_token is not None

    assert (
        before + timedelta(minutes=15)
        <= saved_token.expires_at
        <= after + timedelta(minutes=15)
    )


def test_unknown_email_returns_no_token(db_session):
    raw_token = create_password_reset_token(
        db=db_session,
        email=f"unknown_{uuid4().hex}@example.com",
    )

    assert raw_token is None


def test_inactive_user_cannot_request_reset(
    db_session,
    reset_user,
):
    reset_user.is_active = False
    db_session.commit()

    raw_token = create_password_reset_token(
        db=db_session,
        email=reset_user.email,
    )

    assert raw_token is None


def test_google_only_user_cannot_request_reset(
    db_session,
    reset_user,
):
    reset_user.hashed_password = None
    db_session.commit()

    raw_token = create_password_reset_token(
        db=db_session,
        email=reset_user.email,
    )

    assert raw_token is None


def test_reset_email_normalization(db_session, reset_user):
    raw_token = create_password_reset_token(
        db=db_session,
        email=f"  {reset_user.email.upper()}  ",
    )

    assert raw_token is not None


def test_new_token_invalidates_previous_token(
    db_session,
    reset_user,
):
    first_token = create_password_reset_token(
        db=db_session,
        email=reset_user.email,
    )

    second_token = create_password_reset_token(
        db=db_session,
        email=reset_user.email,
    )

    assert first_token != second_token

    db_session.expire_all()

    tokens = db_session.scalars(
        select(PasswordResetToken).where(
            PasswordResetToken.user_id == reset_user.id
        )
    ).all()

    assert len(tokens) == 2

    first_saved_token = next(
        token for token in tokens
        if token.token_hash == hash_password_reset_token(first_token)
    )

    second_saved_token = next(
        token for token in tokens
        if token.token_hash == hash_password_reset_token(second_token)
    )

    assert first_saved_token.used_at is not None
    assert second_saved_token.used_at is None

    with pytest.raises(InvalidPasswordResetTokenError):
        reset_password(
            db=db_session,
            raw_token=first_token,
            new_password="NewPassword123!",
        )


def test_successful_password_reset(db_session, reset_user):
    user_id = reset_user.id
    old_hash = reset_user.hashed_password

    raw_token = create_password_reset_token(
        db=db_session,
        email=reset_user.email,
    )

    reset_password(
        db=db_session,
        raw_token=raw_token,
        new_password="NewPassword123!",
    )

    db_session.expire_all()

    saved_user = db_session.get(User, user_id)

    assert saved_user.hashed_password != old_hash

    assert verify_password(
        "NewPassword123!",
        saved_user.hashed_password,
    )

    assert not verify_password(
        "OldPassword123!",
        saved_user.hashed_password,
    )

    saved_token = db_session.scalar(
        select(PasswordResetToken).where(
            PasswordResetToken.token_hash
            == hash_password_reset_token(raw_token)
        )
    )

    assert saved_token.used_at is not None


def test_invalid_password_reset_token(
    db_session,
    reset_user,
):
    user_id = reset_user.id
    original_hash = reset_user.hashed_password

    with pytest.raises(InvalidPasswordResetTokenError):
        reset_password(
            db=db_session,
            raw_token="x" * 43,
            new_password="NewPassword123!",
        )

    db_session.expire_all()

    saved_user = db_session.get(User, user_id)

    assert saved_user.hashed_password == original_hash


def test_expired_password_reset_token(
    db_session,
    reset_user,
):
    user_id = reset_user.id
    original_hash = reset_user.hashed_password

    raw_token = create_password_reset_token(
        db=db_session,
        email=reset_user.email,
    )

    saved_token = db_session.scalar(
        select(PasswordResetToken).where(
            PasswordResetToken.token_hash
            == hash_password_reset_token(raw_token)
        )
    )

    saved_token.expires_at = (
        datetime.now(timezone.utc)
        - timedelta(minutes=1)
    )

    db_session.commit()

    with pytest.raises(InvalidPasswordResetTokenError):
        reset_password(
            db=db_session,
            raw_token=raw_token,
            new_password="NewPassword123!",
        )

    db_session.expire_all()

    saved_user = db_session.get(User, user_id)

    assert saved_user.hashed_password == original_hash


def test_password_reset_token_cannot_be_reused(
    db_session,
    reset_user,
):
    user_id = reset_user.id

    raw_token = create_password_reset_token(
        db=db_session,
        email=reset_user.email,
    )

    reset_password(
        db=db_session,
        raw_token=raw_token,
        new_password="NewPassword123!",
    )

    with pytest.raises(InvalidPasswordResetTokenError):
        reset_password(
            db=db_session,
            raw_token=raw_token,
            new_password="AnotherPassword123!",
        )

    db_session.expire_all()

    saved_user = db_session.get(User, user_id)

    assert verify_password(
        "NewPassword123!",
        saved_user.hashed_password,
    )

    assert not verify_password(
        "AnotherPassword123!",
        saved_user.hashed_password,
    )


def test_password_reset_revokes_all_sessions(
    db_session,
    reset_user,
):
    user_id = reset_user.id

    first_session, first_refresh_token = (
        create_auth_session(
            db=db_session,
            user_id=user_id,
            remember_me=False,
        )
    )

    second_session, second_refresh_token = (
        create_auth_session(
            db=db_session,
            user_id=user_id,
            remember_me=True,
        )
    )

    first_session_id = first_session.id
    second_session_id = second_session.id

    raw_token = create_password_reset_token(
        db=db_session,
        email=reset_user.email,
    )

    reset_password(
        db=db_session,
        raw_token=raw_token,
        new_password="NewPassword123!",
    )

    db_session.expire_all()

    first_saved_session = db_session.get(
        AuthSession,
        first_session_id,
    )

    second_saved_session = db_session.get(
        AuthSession,
        second_session_id,
    )

    assert first_saved_session.revoked_at is not None
    assert second_saved_session.revoked_at is not None

    for refresh_token in [
        first_refresh_token,
        second_refresh_token,
    ]:
        with pytest.raises(InvalidRefreshTokenError):
            validate_refresh_token(
                db=db_session,
                raw_refresh_token=refresh_token,
            )


def test_password_reset_atomic_rollback(
    db_session,
    reset_user,
    monkeypatch,
):
    user_id = reset_user.id
    original_hash = reset_user.hashed_password

    # Create an active authentication session.
    auth_session, refresh_token = create_auth_session(
        db=db_session,
        user_id=user_id,
        remember_me=False,
    )

    session_id = auth_session.id

    # Create a valid password reset token.
    raw_token = create_password_reset_token(
        db=db_session,
        email=reset_user.email,
    )

    token_hash = hash_password_reset_token(raw_token)

    assert raw_token is not None

    # Simulate a failure immediately before commit.
    def failing_commit():
        db_session.flush()
        raise RuntimeError("Simulated commit failure")

    with monkeypatch.context() as patch:
        patch.setattr(
            db_session,
            "commit",
            failing_commit,
        )

        with pytest.raises(
            RuntimeError,
            match="Simulated commit failure",
        ):
            reset_password(
                db=db_session,
                raw_token=raw_token,
                new_password="NewPassword123!",
            )

    # Reload database state after rollback.
    db_session.expire_all()

    saved_user = db_session.get(User, user_id)

    saved_token = db_session.scalar(
        select(PasswordResetToken).where(
            PasswordResetToken.token_hash == token_hash
        )
    )

    saved_session = db_session.get(
        AuthSession,
        session_id,
    )

    # Verify that the password was not changed.
    assert saved_user is not None
    assert saved_user.hashed_password == original_hash

    assert verify_password(
        "OldPassword123!",
        saved_user.hashed_password,
    )

    assert not verify_password(
        "NewPassword123!",
        saved_user.hashed_password,
    )

    # Verify that the token was not consumed.
    assert saved_token is not None
    assert saved_token.used_at is None

    # Verify that the session was not revoked.
    assert saved_session is not None
    assert saved_session.revoked_at is None

    # Retry after the simulated failure is removed.
    reset_password(
        db=db_session,
        raw_token=raw_token,
        new_password="NewPassword123!",
    )

    db_session.expire_all()

    saved_user = db_session.get(User, user_id)

    assert verify_password(
        "NewPassword123!",
        saved_user.hashed_password,
    )

    saved_token = db_session.scalar(
        select(PasswordResetToken).where(
            PasswordResetToken.token_hash == token_hash
        )
    )

    assert saved_token.used_at is not None

    saved_session = db_session.get(
        AuthSession,
        session_id,
    )

    assert saved_session.revoked_at is not None