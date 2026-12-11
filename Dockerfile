FROM python:3.12-slim

RUN apt-get update && \
    apt-get install -y --no-install-recommends mediainfo libmediainfo0v5 ca-certificates curl && \
    ldconfig && \
    apt-get clean && \
    rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

COPY . .

RUN useradd --create-home --uid 10001 botuser && chown -R botuser:botuser /app
USER botuser

EXPOSE 8080
HEALTHCHECK --interval=60s --timeout=10s --retries=3 \
    CMD curl -fs http://127.0.0.1:${PORT:-8080}/health || exit 1

CMD ["python3", "bot.py"]
