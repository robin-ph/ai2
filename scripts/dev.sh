#!/bin/bash
# AI² Development Script

set -e

echo "🔧 Starting AI² in development mode"

# Check if virtual environment exists
if [ ! -d "venv" ]; then
    echo "📦 Creating virtual environment..."
    python3 -m venv venv
fi

# Activate virtual environment
source venv/bin/activate

# Install dependencies
echo "📥 Installing dependencies..."
pip install -e ".[dev]"

# Check if .env exists
if [ ! -f .env ]; then
    echo "📝 Creating .env from template..."
    cp .env.example .env
    echo "⚠️ Please edit .env with your API keys before running"
    exit 1
fi

# Run the bot
echo "🚀 Starting AI² Bot..."
python run.py
