FROM python:3.14.7-slim-trixie@sha256:51dafde81dbdb6ebde285137a295cf18a47ca95234fe388a343719cb97305b3d

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

RUN apt-get update && apt-get upgrade -y && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-eng \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
# Keep build-time package installers and their vendored libraries out of the runtime.
RUN pip install --no-cache-dir -r requirements.txt \
    && python -m pip uninstall --yes pip \
    && rm -f /usr/local/lib/python3.14/ensurepip/_bundled/pip-*.whl

COPY app app
COPY alembic alembic
COPY alembic.ini .

RUN useradd --create-home ledger
USER ledger

CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --no-access-log --proxy-headers --forwarded-allow-ips ${FORWARDED_ALLOW_IPS:-127.0.0.1}"]
