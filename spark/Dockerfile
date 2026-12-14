FROM python:3.11-slim

ENV TZ=UTC \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Install Java (required by Apache Spark) and clean up apt cache
RUN apt-get update && apt-get install -y --no-install-recommends \
    default-jre-headless \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies including psycopg2-binary for PostgreSQL
RUN pip install --no-cache-dir \
    pyspark==3.5.3 \
    psycopg2-binary==2.9.9 \
    python-dotenv==1.0.1

COPY . /app

CMD ["python", "stream_processor.py"]