FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app \
    EXAM4CET6WAI_DB_PATH=/app/data/exam4cet6wai.db

WORKDIR /app

# Install espeak-ng as an offline Linux TTS fallback behind edge-tts
RUN apt-get update \
    && apt-get install -y --no-install-recommends espeak-ng \
    && rm -rf /var/lib/apt/lists/*

ARG PIP_INDEX_URL=https://pypi.org/simple
COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir -i ${PIP_INDEX_URL} -r /app/backend/requirements.txt

COPY backend /app/backend
COPY cet6_studio /app/cet6_studio
COPY examples /app/examples
COPY benchmarks /app/benchmarks
COPY skills /app/skills

RUN mkdir -p /app/data

EXPOSE 8000

CMD ["sh", "-c", "uvicorn backend.app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
