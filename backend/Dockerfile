FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY requirements.txt ./
RUN pip install --upgrade pip \
    && pip install -r requirements.txt psycopg[binary]==3.2.6 \
    && python -m spacy download en_core_web_sm

COPY . .

RUN useradd --create-home --shell /bin/bash veritas \
    && mkdir -p /app/storage/uploads \
    && chown -R veritas:veritas /app

USER veritas

EXPOSE 8000

CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
