FROM python:3.10-slim

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

# Install pipenv
RUN pip install pipenv

# Copy Pipfile and Pipfile.lock first to cache the layer
COPY Pipfile Pipfile.lock ./
RUN pipenv install --system --deploy

# Copy the rest of the application code
COPY . .

# Expose the required port
EXPOSE 8002

# Run the Django development server on port 8002
CMD ["python", "manage.py", "runserver", "0.0.0.0:8002"]
