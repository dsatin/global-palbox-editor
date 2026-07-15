FROM python:3.12-bookworm AS builder

WORKDIR /build
COPY requirements.txt .
RUN apt-get update \
    && apt-get install --no-install-recommends -y build-essential cmake git \
    && rm -rf /var/lib/apt/lists/* \
    && python -m venv /opt/venv \
    && /opt/venv/bin/pip install --no-cache-dir --upgrade pip \
    && /opt/venv/bin/pip install --no-cache-dir -r requirements.txt

FROM python:3.12-slim-bookworm

WORKDIR /app
ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PALBOX_HOST=0.0.0.0 \
    PALBOX_PORT=8000

COPY --from=builder /opt/venv /opt/venv
COPY app ./app
COPY web ./web
COPY data ./data

RUN mkdir cache converted
EXPOSE 8000
CMD ["python", "-m", "app.server"]
