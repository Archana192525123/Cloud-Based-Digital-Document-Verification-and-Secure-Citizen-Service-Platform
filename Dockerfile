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

# Copy backend code
COPY backend/ /app/backend/
COPY database/ /app/database/

ENV PYTHONPATH=/app/backend
WORKDIR /app/backend

EXPOSE 5000

CMD ["python", "run.py"]
