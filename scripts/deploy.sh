#!/bin/bash
# AI² Deployment Script

set -e

echo "🚀 Deploying AI² - The Silent Manager"

# Check if .env exists
if [ ! -f .env ]; then
    echo "❌ Error: .env file not found!"
    echo "Please copy .env.example to .env and fill in your API keys"
    exit 1
fi

# Load environment variables
source .env

# Validate required variables
if [ -z "$TELEGRAM_BOT_TOKEN" ]; then
    echo "❌ Error: TELEGRAM_BOT_TOKEN not set"
    exit 1
fi

if [ -z "$ANTHROPIC_API_KEY" ]; then
    echo "❌ Error: ANTHROPIC_API_KEY not set"
    exit 1
fi

if [ -z "$E2B_API_KEY" ]; then
    echo "⚠️ Warning: E2B_API_KEY not set. Using local sandbox (not recommended for production)"
fi

echo "✅ Environment validated"

# Build and start containers
echo "🔨 Building Docker image..."
docker-compose build

echo "🚀 Starting services..."
docker-compose up -d

echo "✅ Deployment complete!"
echo ""
echo "📊 Check status with: docker-compose logs -f"
echo "🛑 Stop with: docker-compose down"
