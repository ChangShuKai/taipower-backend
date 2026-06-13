FROM python:3.12-slim

WORKDIR /app

# Copy dependency list and install them
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy all backend code
COPY . .

# Run uvicorn server on port provided by Render (or 8000 fallback)
CMD uvicorn main:app --host 0.0.0.0 --port ${PORT:-8000}
