"""Telegram Bot main class for AI²"""

import asyncio
import logging
from telegram import Update, Bot
from telegram.ext import Application, ContextTypes

from ..config import Settings

logger = logging.getLogger(__name__)


class AI2Bot:
    """Main Telegram Bot class for AI²"""

    def __init__(self, settings: Settings):
        self.settings = settings
        self.application: Application | None = None
        self._session_manager = None  # Will be injected

    def set_session_manager(self, session_manager):
        """Inject the session manager for graph execution"""
        self._session_manager = session_manager

    async def initialize(self) -> None:
        """Initialize the bot application"""
        from .handlers import setup_handlers

        self.application = (
            Application.builder()
            .token(self.settings.telegram_bot_token)
            .build()
        )

        # Setup command and message handlers
        setup_handlers(self.application, self._session_manager, self.settings)

        logger.info("AI² Bot initialized successfully")

    async def start(self) -> None:
        """Start the bot (polling mode for development)"""
        if not self.application:
            await self.initialize()

        logger.info("Starting AI² Bot in polling mode...")
        await self.application.initialize()
        await self.application.start()
        await self.application.updater.start_polling(allowed_updates=Update.ALL_TYPES)

    async def stop(self) -> None:
        """Stop the bot gracefully"""
        if self.application:
            logger.info("Stopping AI² Bot...")
            await self.application.updater.stop()
            await self.application.stop()
            await self.application.shutdown()

    async def send_message(
        self,
        chat_id: int,
        text: str,
        parse_mode: str | None = None,  # Changed default to None to avoid parsing errors
        reply_markup=None,
    ) -> None:
        """Send a message to a chat"""
        if self.application:
            await self.application.bot.send_message(
                chat_id=chat_id,
                text=text,
                parse_mode=parse_mode,
                reply_markup=reply_markup,
            )

    async def send_document(
        self,
        chat_id: int,
        document: bytes,
        filename: str,
        caption: str | None = None,
    ) -> None:
        """Send a document/file to a chat"""
        if self.application:
            from io import BytesIO
            file = BytesIO(document)
            file.name = filename
            await self.application.bot.send_document(
                chat_id=chat_id,
                document=file,
                caption=caption,
            )
