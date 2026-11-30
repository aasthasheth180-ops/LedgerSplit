from concurrent.futures import ThreadPoolExecutor
from threading import Barrier, Event
from time import monotonic, sleep
from uuid import uuid4

import pytest
from sqlalchemy import select, text

from app.core.security import (
    hash_password,
    verify_password,
    hash_password_reset_token,
)
from app.models.user import User
from app.models.password_reset_token import PasswordResetToken

from app.services.password_reset_service import (
    create_password_reset_token,
    reset_password,
    InvalidPasswordResetTokenError,
)

from tests.conftest import (
    TestingSessionLocal,
    test_engine,
)


@pytest.fixture
def committed_reset_user():
    with test_engine.connect() as connection:
        database_name = connection.execute(
            text("SELECT current_database()")
        ).scalar_one()

    assert database_name == "ledgersplit_test_db"

    user_id = None

    try:
        with TestingSessionLocal() as db:
            user = User(
                full_name="Reset Concurrency User",
                email=f"reset_{uuid4().hex}@example.com",
                hashed_password=hash_password(
                    "OldPassword123!"
                ),
                is_active=True,
            )

            db.add(user)
            db.commit()

            user_id = user.id

            raw_token = create_password_reset_token(
                db=db,
                email=user.email,
            )

            assert raw_token is not None

        yield {
            "user_id": user_id,
            "raw_token": raw_token,
        }

    finally:
        if user_id is not None:
            with TestingSessionLocal() as db:
                user = db.get(User, user_id)

                if user is not None:
                    db.delete(user)

                db.commit()


def test_simultaneous_password_reset_requests(
    committed_reset_user,
):
    user_id = committed_reset_user["user_id"]
    raw_token = committed_reset_user["raw_token"]

    barrier = Barrier(2, timeout=10)

    passwords = [
        "ConcurrentPasswordA123!",
        "ConcurrentPasswordB123!",
    ]

    def reset_worker(new_password):
        with TestingSessionLocal() as db:
            db.execute(
                text("SET LOCAL lock_timeout = '10s'")
            )

            db.execute(
                text("SET LOCAL statement_timeout = '15s'")
            )

            barrier.wait()

            try:
                reset_password(
                    db=db,
                    raw_token=raw_token,
                    new_password=new_password,
                )

                return "success", new_password

            except InvalidPasswordResetTokenError:
                return "invalid", new_password

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [
            executor.submit(reset_worker, password)
            for password in passwords
        ]

        results = [
            future.result(timeout=20)
            for future in futures
        ]

    statuses = sorted(
        status for status, password in results
    )

    assert statuses == ["invalid", "success"]

    winning_password = next(
        password
        for status, password in results
        if status == "success"
    )

    rejected_password = next(
        password
        for status, password in results
        if status == "invalid"
    )

    with TestingSessionLocal() as db:
        saved_user = db.get(User, user_id)

        assert saved_user is not None

        assert verify_password(
            winning_password,
            saved_user.hashed_password,
        )

        assert not verify_password(
            rejected_password,
            saved_user.hashed_password,
        )

        assert not verify_password(
            "OldPassword123!",
            saved_user.hashed_password,
        )

        saved_token = db.scalar(
            select(PasswordResetToken).where(
                PasswordResetToken.token_hash
                == hash_password_reset_token(raw_token)
            )
        )

        assert saved_token is not None
        assert saved_token.used_at is not None




def test_password_reset_user_row_lock_contention(
    committed_reset_user,
):
    user_id = committed_reset_user["user_id"]
    raw_token = committed_reset_user["raw_token"]

    worker_started = Event()
    worker_pid = {}

    first_password = "FirstResetPassword123!"
    second_password = "SecondResetPassword123!"

    def second_worker():
        with TestingSessionLocal() as db:
            db.execute(
                text("SET LOCAL lock_timeout = '10s'")
            )

            db.execute(
                text("SET LOCAL statement_timeout = '15s'")
            )

            worker_pid["pid"] = db.scalar(
                text("SELECT pg_backend_pid()")
            )

            worker_started.set()

            try:
                reset_password(
                    db=db,
                    raw_token=raw_token,
                    new_password=second_password,
                )

                return "success"

            except InvalidPasswordResetTokenError:
                return "invalid"

    with ThreadPoolExecutor(max_workers=1) as executor:

        with TestingSessionLocal() as db:

            db.execute(
                text("SET LOCAL lock_timeout = '10s'")
            )

            db.execute(
                text("SET LOCAL statement_timeout = '15s'")
            )

            first_pid = db.scalar(
                text("SELECT pg_backend_pid()")
            )

            # Acquire the user row lock.
            db.execute(
                select(User)
                .where(User.id == user_id)
                .with_for_update()
            ).scalar_one()

            future = executor.submit(second_worker)

            try:
                assert worker_started.wait(timeout=5)

                blocked = False
                deadline = monotonic() + 5

                # Verify actual PostgreSQL lock contention.
                with test_engine.connect() as connection:

                    while monotonic() < deadline:

                        blocking_pids = connection.execute(
                            text(
                                "SELECT pg_blocking_pids(:pid)"
                            ),
                            {"pid": worker_pid["pid"]},
                        ).scalar_one()

                        if first_pid in blocking_pids:
                            blocked = True
                            break

                        if future.done():
                            break

                        sleep(0.05)

                assert blocked, (
                    "Second password reset request "
                    "did not wait for the user row lock"
                )

                # Complete the first password reset.
                reset_password(
                    db=db,
                    raw_token=raw_token,
                    new_password=first_password,
                )

            finally:
                db.rollback()

        result = future.result(timeout=20)

    assert result == "invalid"

    # Verify the final committed database state.
    with TestingSessionLocal() as db:

        saved_user = db.get(User, user_id)

        assert saved_user is not None

        assert verify_password(
            first_password,
            saved_user.hashed_password,
        )

        assert not verify_password(
            second_password,
            saved_user.hashed_password,
        )

        saved_token = db.scalar(
            select(PasswordResetToken).where(
                PasswordResetToken.token_hash
                == hash_password_reset_token(raw_token)
            )
        )

        assert saved_token is not None
        assert saved_token.used_at is not None