import logging
import os
import time

from app.db.database import SessionLocal
from app.services.document_ocr import TesseractOCR
from app.services.document_service import expire_documents, limit, process_next

LOGGER = logging.getLogger(__name__)


def main():
    provider = TesseractOCR(
        os.getenv("DOCUMENT_TESSERACT", "tesseract"),
        limit("DOCUMENT_OCR_TIMEOUT", 15, 60),
    )
    next_cleanup = 0
    while True:
        try:
            if time.monotonic() >= next_cleanup:
                with SessionLocal.begin() as db:
                    expire_documents(db)
                next_cleanup = time.monotonic() + 60
            with SessionLocal.begin() as db:
                processed = process_next(db, provider)
            if processed:
                continue
        except Exception as exc:
            LOGGER.warning("Document processing failed (%s)", type(exc).__name__)
        time.sleep(2)


if __name__ == "__main__":
    main()
