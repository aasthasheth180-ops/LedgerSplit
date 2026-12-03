
# Stage 1: Build the patched OCR engine
FROM python:3.14.7-alpine3.24@sha256:9e9fde4d32eedce0b661d9ab91e826b62dddf28e928c230ec55f1866cac66b01 AS ocr-builder

ARG TESSERACT_VERSION=5.5.5
ARG TESSERACT_COMMIT=4292f6890aa86ef64eba32090358f40f69dd6d28

RUN apk upgrade --no-cache \
    && apk add --no-cache \
        build-base \
        cmake \
        ninja \
        git \
        pkgconf \
        leptonica-dev \
        tesseract-ocr-data-eng

WORKDIR /src

RUN git init tesseract \
    && cd tesseract \
    && git remote add origin https://github.com/tesseract-ocr/tesseract.git \
    && git fetch --depth 1 origin "${TESSERACT_COMMIT}" \
    && git checkout --detach FETCH_HEAD \
    && test "$(git rev-parse HEAD)" = "${TESSERACT_COMMIT}"

RUN cmake -S /src/tesseract -B /src/build -G Ninja \
        -DCMAKE_BUILD_TYPE=Release \
        -DCMAKE_INSTALL_PREFIX=/opt/tesseract \
        -DCMAKE_INSTALL_RPATH=/opt/tesseract/lib \
        -DBUILD_SHARED_LIBS=ON \
        -DBUILD_TRAINING_TOOLS=OFF \
        -DBUILD_TESTS=OFF \
        -DDISABLED_LEGACY_ENGINE=OFF \
        -DCMAKE_DISABLE_FIND_PACKAGE_CURL=TRUE \
        -DCMAKE_DISABLE_FIND_PACKAGE_LibArchive=TRUE \
    && cmake --build /src/build --parallel 2 \
    && cmake --install /src/build


# Stage 2: Minimal application runtime
FROM python:3.14.7-alpine3.24@sha256:9e9fde4d32eedce0b661d9ab91e826b62dddf28e928c230ec55f1866cac66b01

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/tesseract/bin:${PATH}" \
    LD_LIBRARY_PATH="/opt/tesseract/lib" \
    TESSDATA_PREFIX="/opt/tesseract/share/tessdata"

LABEL org.ledgersplit.ocr.version="5.5.5" \
      org.ledgersplit.ocr.source="https://github.com/tesseract-ocr/tesseract" \
      org.ledgersplit.ocr.revision="4292f6890aa86ef64eba32090358f40f69dd6d28"

RUN apk upgrade --no-cache \
    && apk add --no-cache \
        leptonica \
        libstdc++ \
        libgcc \
        libgomp

COPY --from=ocr-builder /opt/tesseract /opt/tesseract

COPY --from=ocr-builder /usr/share/tessdata/eng.traineddata /opt/tesseract/share/tessdata/eng.traineddata

RUN tesseract --version \
    && tesseract --version 2>&1 | grep -E '^tesseract 5\.5\.5([[:space:]]|$)' \
    && tesseract --list-langs \
    && tesseract --list-langs | grep -Fxq eng \
    && ! apk info -e tesseract-ocr

COPY requirements.txt .

RUN pip install --no-cache-dir --only-binary=:all: -r requirements.txt \
    && python -m pip check \
    && python -m pip uninstall --yes pip \
    && rm -f /usr/local/lib/python3.14/ensurepip/_bundled/pip-*.whl

COPY app app
COPY alembic alembic
COPY alembic.ini .

RUN addgroup -S ledger \
    && adduser -S -G ledger -h /home/ledger ledger

USER ledger

CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --no-access-log --proxy-headers --forwarded-allow-ips ${FORWARDED_ALLOW_IPS:-127.0.0.1}"]
