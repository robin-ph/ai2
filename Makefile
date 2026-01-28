# AI² Makefile

.PHONY: help install dev test lint format clean docker-build docker-run docker-stop

help:
	@echo "AI² - The Silent Manager"
	@echo ""
	@echo "Commands:"
	@echo "  make install      Install dependencies"
	@echo "  make dev          Run in development mode"
	@echo "  make test         Run tests"
	@echo "  make lint         Run linter"
	@echo "  make format       Format code"
	@echo "  make clean        Clean up"
	@echo "  make docker-build Build Docker image"
	@echo "  make docker-run   Run with Docker"
	@echo "  make docker-stop  Stop Docker containers"

install:
	pip install -e ".[dev]"

dev:
	python run.py

test:
	pytest tests/ -v --tb=short

test-cov:
	pytest tests/ -v --cov=src --cov-report=html

lint:
	ruff check src/ tests/

format:
	ruff format src/ tests/

clean:
	rm -rf __pycache__ .pytest_cache .ruff_cache htmlcov .coverage
	find . -type d -name "__pycache__" -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete

docker-build:
	docker-compose build

docker-run:
	docker-compose up -d

docker-stop:
	docker-compose down

docker-logs:
	docker-compose logs -f
