FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app

RUN useradd -m -u 10001 botuser && chown -R botuser:botuser /app
USER botuser

EXPOSE 8081

HEALTHCHECK --interval=15s --timeout=5s --retries=3 \
    CMD python -c "import os, urllib.request; port=os.getenv('NOTIFY_PORT','8081'); urllib.request.urlopen(f'http://127.0.0.1:{port}/health')"

CMD ["python", "-m", "app.main"]
