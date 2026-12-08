# Use an official Python runtime as a parent image
FROM python:3.12-slim

# Set the working directory in the container
WORKDIR /app

# psycopg2 is compiled from source on Linux and needs a C compiler and libpq headers
RUN apt-get update \
    && apt-get install -y --no-install-recommends gcc libc6-dev libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Copy the current directory contents into the container at /app
COPY . /app

# Install any needed packages specified in requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

# Set environment variables
#ENV DATABASE_URL="postgresql://postgres:password@localhost:5432/Saayam"
ENV FLASK_APP=src.app
ENV FLASK_DEBUG=0

# Make port 5000 available to the world outside this container
EXPOSE 5000

# Run the application
CMD ["flask", "run", "--host=0.0.0.0", "--no-debug", "--no-debugger", "--no-reload"]

