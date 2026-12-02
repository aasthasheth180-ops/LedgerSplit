# Local-only backend for the Playwright financial document workflow.
import json
import os
import subprocess
from threading import Event, Thread

import uvicorn
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from app.core.config import settings


def main():
    test_url = make_url(settings.TEST_DATABASE_URL)
    assert test_url.database == "ledgersplit_test_db"
    assert test_url != make_url(settings.DATABASE_URL)
    engine = create_engine(test_url)
    with engine.connect() as connection:
        assert connection.scalar(text("select current_database()")) == "ledgersplit_test_db"
    engine.dispose()
    settings.DATABASE_URL = settings.TEST_DATABASE_URL
    settings.TRUSTED_ORIGINS = ["http://localhost:8080"]
    settings.REFRESH_COOKIE_PATH = "/api/auth"
    settings.REDIS_ENABLED = False
    settings.RATE_LIMIT_ENABLED = False
    container = os.environ["TEST_DOCUMENT_OCR_CONTAINER"]

    from app.db.database import SessionLocal
    from app.main import app
    from app.services.document_ocr import RecognizedLine
    from app.services.document_service import process_next

    class DockerOCR:
        def recognize(self, image):
            output = subprocess.run(
                ["docker", "exec", "-i", container, "python", "-c",
                 "import sys,json; from dataclasses import asdict; "
                 "from app.services.document_ocr import TesseractOCR; "
                 "print(json.dumps([asdict(x) for x in TesseractOCR().recognize(sys.stdin.buffer.read())]))"],
                input=image, capture_output=True, check=True, timeout=30,
            )
            return [RecognizedLine(**line) for line in json.loads(output.stdout)]

    stop = Event()

    def work():
        while not stop.wait(2):
            with SessionLocal.begin() as db:
                process_next(db, DockerOCR())

    thread = Thread(target=work, daemon=True)
    thread.start()
    try:
        uvicorn.run(app, host="127.0.0.1", port=18082, access_log=False)
    finally:
        stop.set()
        thread.join(35)


if __name__ == "__main__":
    main()
