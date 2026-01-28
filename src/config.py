"""Configuration management for AI²"""

import os
from pathlib import Path
from dotenv import load_dotenv
from pydantic_settings import BaseSettings
from pydantic import Field

# Force load .env file first, before pydantic tries to read env vars
env_path = Path(__file__).parent.parent / ".env"
if env_path.exists():
    load_dotenv(env_path, override=True)


class Settings(BaseSettings):
    """Application settings loaded from environment variables"""

    # Telegram
    telegram_bot_token: str = Field(..., description="Telegram Bot API token")

    # Anthropic
    anthropic_api_key: str = Field(default="", description="Anthropic API key")
    
    # Gemini
    gemini_api_key: str = Field(default="", description="Google Gemini API key")

    # E2B (optional - will use local sandbox if not set)
    e2b_api_key: str = Field(default="", description="E2B sandbox API key")

    # App Settings
    session_budget_limit: float = Field(default=2.00, description="Max cost per session in USD")
    standup_interval_minutes: int = Field(default=60, description="Forced standup interval")
    max_retry_attempts: int = Field(default=15, description="Max retries before circuit breaker")

    # Database
    database_path: str = Field(default="./data/ai2.db", description="SQLite database path")
    projects_dir: str = Field(default="./projects", description="Directory to store project files")

    # Model settings
    model_name: str = Field(default="claude-sonnet-4-20250514", description="Claude model to use")

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "extra": "ignore",  # Ignore extra fields like comments
    }


def get_settings() -> Settings:
    """Get application settings singleton"""
    return Settings()
