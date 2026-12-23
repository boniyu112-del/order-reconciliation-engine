FROM python:3.13-slim

WORKDIR /app

RUN pip install --no-cache-dir fastapi==0.168.4 httpx==0.29.0 psycopg[binary]==3.3.10

COPY src/ ./src/
COPY api/ ./api/
COPY tests/ ./tests/

CMD ["python", "-B", "-m", "unittest", "discover", "-s", "tests", "-v"]
