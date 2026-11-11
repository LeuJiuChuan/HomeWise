# syntax=docker/dockerfile:1
FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HDB_DATA_DIR=/app/data \
    HOST=0.0.0.0 \
    PORT=8000

WORKDIR /app

COPY requirements.txt ./
RUN python -m pip install --no-cache-dir -r requirements.txt

COPY main.py app.py cli_app.py web_app.py index.py config.py io_manager.py ai_manager.py data_manager.py logic_manager.py ./
COPY web ./web
COPY docker_entrypoint.py ./
COPY data/resale_flat_prices.csv ./data/resale_flat_prices.csv
RUN chown -R 10001:10001 /app/data

RUN --mount=type=secret,id=GEMINI_API_KEY \
    if [ -s /run/secrets/GEMINI_API_KEY ]; then \
        cp /run/secrets/GEMINI_API_KEY /app/.gemini_api_key && \
        chown 10001:10001 /app/.gemini_api_key && \
        chmod 0400 /app/.gemini_api_key; \
    fi

USER 10001:10001

EXPOSE 8000

ENTRYPOINT ["python", "/app/docker_entrypoint.py"]
CMD ["python", "main.py", "web"]
