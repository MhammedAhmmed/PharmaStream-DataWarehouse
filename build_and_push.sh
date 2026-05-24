#!/bin/bash

# Ensure the script stops on errors
set -e

# Prompt for Docker Hub username
read -p "Enter your Docker Hub username: " DOCKER_USER

# Build the images
echo "Building tracker backend image..."
docker build -t ${DOCKER_USER}/tracker_backend:latest ./backend/tracker

echo "Building tracker frontend image..."
docker build -t ${DOCKER_USER}/tracker_frontend:latest ./frontend

# Push the images
echo "Pushing images to Docker Hub..."
docker push ${DOCKER_USER}/tracker_backend:latest
docker push ${DOCKER_USER}/tracker_frontend:latest

echo "All images built and pushed successfully!"
