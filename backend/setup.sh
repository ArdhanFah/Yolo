#!/bin/bash

# AI CCTV Monitoring System - Backend Setup Script

set -e

echo "=== AI CCTV Monitoring System - Backend Setup ==="

# Check if Python is installed
if ! command -v python3 &> /dev/null; then
    echo "Error: Python 3 is not installed"
    exit 1
fi

# Create virtual environment if it doesn't exist
if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
fi

# Activate virtual environment
echo "Activating virtual environment..."
source venv/bin/activate

# Upgrade pip
echo "Upgrading pip..."
pip install --upgrade pip

# Install dependencies
echo "Installing dependencies..."
pip install -r requirements.txt

# Create logs directory if it doesn't exist
mkdir -p logs

echo "=== Setup Complete ==="
echo "To start the server, run: source venv/bin/activate && uvicorn app.main:app --reload"
