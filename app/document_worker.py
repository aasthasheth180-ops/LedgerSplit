import logging
import os
import time

from app.core.worker_lifecycle import WorkerLifecycle
from app.db.database import SessionLocal, engine
from app.services.document_ocr import TesseractOCR
from app.services.document_service import (
    expire_documents,
    limit,
    process_next,
)

LOGGER = logging.getLogger(__name__)


def main():
    lifecycle = WorkerLifecycle()
    lifecycle.install_signal_handlers()

    try:
        provider = TesseractOCR(
            os.getenv("DOCUMENT_TESSERACT", "tesseract"),
            limit("DOCUMENT_OCR_TIMEOUT", 15, 60),
        )

        next_cleanup = 0

        while not lifecycle.stopping:
            try:
                if time.monotonic() >= next_cleanup:
                    with SessionLocal.begin() as db:
                        expire_documents(db)

                    next_cleanup = time.monotonic() + 60

                if lifecycle.stopping:
                    break

                with SessionLocal.begin() as db:
                    processed = process_next(db, provider)

                lifecycle.mark_progress()

                if processed:
                    continue

            except Exception as exc:
                LOGGER.warning(
                    "Document processing failed (%s)",
                    type(exc).__name__,
                )

            lifecycle.wait(2)

    finally:
        engine.dispose()
        LOGGER.info("Document worker stopped")


if __name__ == "__main__":
    main()