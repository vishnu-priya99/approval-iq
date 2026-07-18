FROM python:3.11-slim

WORKDIR /app/backend

# Prevent Python from writing pyc files and buffering stdout/stderr
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# Copy requirements from root and install
COPY requirements.txt /app/
RUN pip install --no-cache-dir -r /app/requirements.txt

# Copy backend files (which contains static assets, static/uploads, and mock data)
COPY backend/ /app/backend/

# Expose default Cloud Run port
EXPOSE 8080

# Command to run FastAPI server
CMD ["python", "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8080"]
