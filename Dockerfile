FROM python:3.12-slim

WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY app/ ./app/
COPY scripts/ ./scripts/

# Create data directory for SQLite
RUN mkdir -p /app/data

EXPOSE 3000

CMD ["uvicorn", "app.main:api", "--host", "0.0.0.0", "--port", "3000", "--log-level", "info"]
