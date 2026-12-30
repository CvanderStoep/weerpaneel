FROM python:3.14-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app
COPY server.py index.html ./

# Geen root in de container
RUN useradd --create-home appuser
USER appuser

CMD ["python", "server.py"]
