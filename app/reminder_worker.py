import logging

from app.core.worker_lifecycle import WorkerLifecycle
from app.db.database import SessionLocal, engine
from app.services.notification_service import generate_reminders


def main():
    logging.basicConfig(level=logging.INFO)

    lifecycle = WorkerLifecycle()
    lifecycle.install_signal_handlers()

    try:
        while not lifecycle.stopping:
            try:
                with SessionLocal() as db:
                    generate_reminders(db)

                lifecycle.mark_progress()
            except Exception:
                logging.error(
                    "Reminder cycle failed; will retry"
                )

            lifecycle.wait(60)

    finally:
        engine.dispose()
        logging.info("Reminder worker stopped")


if __name__ == "__main__":
    main()