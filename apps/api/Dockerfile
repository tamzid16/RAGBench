FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /app

COPY pyproject.toml ./
COPY ragbench ./ragbench
RUN pip install --no-cache-dir . \
    && useradd --create-home --uid 10001 ragbench \
    && mkdir -p /app/data/uploads \
    && chown -R ragbench:ragbench /app
COPY alembic.ini ./
COPY alembic ./alembic
RUN chown -R ragbench:ragbench /app/alembic /app/alembic.ini

USER ragbench
EXPOSE 8000
CMD ["sh", "-c", "alembic upgrade head && uvicorn ragbench.main:app --host 0.0.0.0 --port 8000"]
