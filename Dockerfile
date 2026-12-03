FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    APP_ENV=production \
    DATA_DIR=/var/data \
    PORT=8000

RUN apt-get update \
    && apt-get install -y --no-install-recommends fonts-dejavu-core curl g++ default-jdk-headless \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
RUN useradd --create-home --uid 10001 appuser \
    && mkdir -p /var/data \
    && chown -R appuser:appuser /var/data
USER appuser

VOLUME ["/var/data"]
EXPOSE 8000
CMD ["sh", "-c", "uvicorn run_prog_eval_app:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers"]
