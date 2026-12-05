# Use an official Python runtime as a parent image
FROM python:3.12-slim

# Set the working directory in the container
WORKDIR /app

# Install any needed packages specified in requirements.txt
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY src ./src

# Set environment variables
#ENV DATABASE_URL="postgresql://postgres:password@localhost:5432/Saayam"
ENV FLASK_DEBUG=0

# Make port 5000 available to the world outside this container
EXPOSE 5000

# Run the application
CMD ["flask", "--app", "src.app:app", "run", "--host=0.0.0.0", "--no-debug", "--no-debugger", "--no-reload"]

