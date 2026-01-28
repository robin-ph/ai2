"""Main entry point for AI² - The Silent Manager"""

import asyncio
import logging
import signal
import sys
from pathlib import Path

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.config import get_settings, Settings
from src.telegram.bot import AI2Bot
from src.core.graph import SessionManager

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("ai2.log"),
    ],
)
logger = logging.getLogger(__name__)


class AI2Application:
    """Main application class for AI²"""

    def __init__(self, settings: Settings):
        self.settings = settings
        self.bot: AI2Bot | None = None
        self.session_manager: SessionManager | None = None
        self._shutdown_event = asyncio.Event()

    async def initialize(self) -> None:
        """Initialize all components"""
        logger.info("Initializing AI² - The Silent Manager")

        # Create session manager
        self.session_manager = SessionManager(self.settings)
        await self.session_manager.initialize()

        # Create and initialize bot
        self.bot = AI2Bot(self.settings)
        self.bot.set_session_manager(self.session_manager)
        self.session_manager.bot = self.bot

        await self.bot.initialize()

        logger.info("AI² initialized successfully")

    async def start(self) -> None:
        """Start the application"""
        import socket
        import telegram.error
        
        hostname = socket.gethostname()
        logger.info(f"Starting AI² Bot on host: {hostname}")
        
        if not self.bot:
            await self.initialize()

        logger.info("Starting AI² Bot in polling mode...")
        
        try:
            await self.bot.start()

            # Wait for shutdown signal
            await self._shutdown_event.wait()
            
        except telegram.error.Conflict:
            logger.warning("Conflict detected: Another bot instance is running. Shutting down gracefully.")
            # Do not raise, just exit cleanly
            return
        except Exception as e:
            logger.error(f"Bot runtime error: {e}")
            raise

    async def stop(self) -> None:
        """Stop the application gracefully"""
        logger.info("Shutting down AI²...")

        if self.bot:
            await self.bot.stop()

        logger.info("AI² shutdown complete")

    def request_shutdown(self) -> None:
        """Request application shutdown"""
        self._shutdown_event.set()


async def main():
    """Main entry point"""
    # Load settings
    try:
        settings = get_settings()
    except Exception as e:
        logger.error(f"Failed to load settings: {e}")
        logger.error("Please ensure you have a .env file with required configuration")
        logger.error("See .env.example for required variables")
        sys.exit(1)

    # Create application
    app = AI2Application(settings)

    # Setup signal handlers
    def signal_handler(sig, frame):
        logger.info(f"Received signal {sig}")
        app.request_shutdown()

    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    try:
        await app.start()
    except Exception as e:
        logger.error(f"Application error: {e}")
        raise
    finally:
        await app.stop()


if __name__ == "__main__":
    asyncio.run(main())
