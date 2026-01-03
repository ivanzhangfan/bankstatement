FROM python:3.11-slim

# Set working directory
WORKDIR /app

# Disable Python output buffering
ENV PYTHONUNBUFFERED=1

# Copy requirements first for better caching
COPY requirements.txt .

# Install dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY app.py .

# Expose port
EXPOSE 8001

# Run the application
CMD ["python", "app.py"]
