FROM python:3.12-slim

WORKDIR /app

# Install system dependencies (libpq-dev for PostgreSQL / Supabase connectivity)
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libpq-dev \
    pkg-config \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install Python requirements
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy backend, database scripts, and static frontend assets
COPY backend/ /app/backend/
COPY database/ /app/database/
COPY frontend/public/ /app/frontend/public/

ENV PYTHONPATH=/app/backend \
    PYTHONUNBUFFERED=1 \
    HOST=0.0.0.0

WORKDIR /app/backend

EXPOSE 5000

CMD ["sh", "-c", "python seed_data.py && gunicorn --bind 0.0.0.0:${PORT:-5000} --workers 1 --threads 4 --timeout 120 run:app"]
