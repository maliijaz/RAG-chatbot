# ── Stage 1: build the React frontend ────────────────────────────────────
FROM node:20-alpine AS frontend-build

WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci

COPY frontend/ ./
RUN npm run build

# ── Stage 2: Python backend, serving the built frontend ─────────────────
FROM python:3.12-slim AS backend

WORKDIR /app

# CPU-only torch by default for portability; see README for GPU notes.
COPY requirements.txt .
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu \
 && pip install --no-cache-dir -r requirements.txt

COPY app/ ./app/
COPY scripts/ ./scripts/
COPY --from=frontend-build /frontend/dist/ ./frontend/dist/

RUN mkdir -p data/documents data/vectorstore

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
