# Backend image: FastAPI + Chroma + local BGE-small embeddings and a cross-encoder reranker (CPU).
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 \
    HF_HOME=/app/.cache/huggingface

WORKDIR /app
RUN pip install torch --index-url https://download.pytorch.org/whl/cpu
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY app ./app
COPY data ./data
# Build the index at image build time (uses the free local embedding model by default),
# so the container starts ready to answer.
RUN python -m app.ingest
# Download the reranker now too, so the first question does not wait for it.
RUN python -c "from app.config import get_settings; from app.store import get_reranker; get_reranker(get_settings())"

RUN useradd --create-home appuser && chown -R appuser /app
USER appuser
EXPOSE 8000
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
