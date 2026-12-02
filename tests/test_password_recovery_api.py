from uuid import uuid4

from sqlalchemy import select

from app.core.security import hash_password
from app.models.password_reset_token import PasswordResetToken
from app.models.user import User
from app.services.password_reset_service import create_password_reset_token


def test_forgot_password_is_generic_for_unknown_account(client):
    response = client.post(
        "/auth/forgot-password",
        json={"email": f"unknown_{uuid4().hex}@example.com"},
    )

    assert response.status_code == 200
    assert "eligible account" in response.json()["message"]


def test_forgot_password_creates_token_for_normalized_account(
    client,
    db_session,
):
    email = f"forgot_{uuid4().hex}@example.com"
    db_session.add(
        User(
            full_name="Forgot Password User",
            email=email,
            hashed_password=hash_password("OldPassword123!"),
            is_active=True,
        )
    )
    db_session.commit()

    response = client.post(
        "/auth/forgot-password",
        json={"email": f"  {email.upper()}  "},
    )

    assert response.status_code == 200
    token_count = db_session.scalar(
        select(PasswordResetToken).join(User)
        .where(User.email == email)
    )
    assert token_count is not None


def test_reset_password_api_single_use(
    client,
    db_session,
):
    email = f"reset_api_{uuid4().hex}@example.com"
    user = User(
        full_name="Reset API User",
        email=email,
        hashed_password=hash_password("OldPassword123!"),
        is_active=True,
    )
    db_session.add(user)
    db_session.commit()

    raw_token = create_password_reset_token(
        db=db_session,
        email=email,
    )
    assert raw_token is not None

    first = client.post(
        "/auth/reset-password",
        json={
            "token": raw_token,
            "new_password": "NewPassword123!",
        },
    )
    assert first.status_code == 200

    second = client.post(
        "/auth/reset-password",
        json={
            "token": raw_token,
            "new_password": "AnotherPassword123!",
        },
    )
    assert second.status_code == 400


def test_reset_password_api_rejects_invalid_token(client):
    response = client.post(
        "/auth/reset-password",
        json={
            "token": "A" * 43,
            "new_password": "NewPassword123!",
        },
    )

    assert response.status_code == 400
    assert "invalid or has expired" in response.json()["detail"]
