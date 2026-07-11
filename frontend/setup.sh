#!/bin/bash

# AI CCTV Monitoring System - Frontend Setup Script

set -e

echo "=== AI CCTV Monitoring System - Frontend Setup ==="

# Check if Node.js is installed
if ! command -v node &> /dev/null; then
    echo "Error: Node.js is not installed"
    exit 1
fi

# Install dependencies
echo "Installing dependencies..."
npm install

echo "=== Setup Complete ==="
echo "To start the development server, run: npm run dev"
