# Stage 1: Build Python dependencies
FROM python:3.12-slim AS python-builder
WORKDIR /app
# libpq-dev for psycopg2; build tools for packages without wheels.
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc g++ libpq-dev cmake \
    && rm -rf /var/lib/apt/lists/*
COPY requirements.prod.txt .
RUN pip install --user --no-cache-dir -r requirements.prod.txt

# Stage 2: Final Runtime (backend only; frontend apps/web punya Dockerfile sendiri)
FROM python:3.12-slim
WORKDIR /app

# libpq5: psycopg2 runtime. tesseract-ocr: receipt OCR. libgomp1: sklearn/xgboost OpenMP.
# openssl+ca-certificates: Prisma query-engine + HTTPS.
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 tesseract-ocr libgomp1 openssl ca-certificates \
    && rm -rf /var/lib/apt/lists/*

COPY --from=python-builder /root/.local /root/.local
ENV PATH=/root/.local/bin:$PATH

COPY apps/ ./apps/
COPY packages/ ./packages/
COPY services/ ./services/

# Generate Prisma client (services import it at startup; generated code is
# intentionally untracked, so bake it into the image - same as CI's api job).
RUN prisma generate --schema=packages/database/schema.prisma

ENV PYTHONPATH=/app:/app/packages
ENV FINANCE_TRACKER_PORT=8444
EXPOSE 8444

# Default = gateway entry (canonical microservice topology); downstreams
# override via compose `command`
CMD ["python", "-m", "services.gateway.main"]
