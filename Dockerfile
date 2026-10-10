FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HOST=0.0.0.0

WORKDIR /app

COPY app.py webpage_server.py logic_manager.py index.html styles.css background.js ./

USER 10001:10001
EXPOSE 8000

CMD ["python", "app.py"]
