FROM python:3.13-slim

WORKDIR /app

COPY src/ ./src/
COPY tests/ ./tests/

CMD ["python", "-B", "-m", "unittest", "discover", "-s", "tests", "-v"]
