# eduzenbot/adapters/telegram_error_handler.py
import logfire
from telegram import Update
from telegram.error import (
    BadRequest,
    ChatMigrated,
    Forbidden,
    NetworkError,
    TelegramError,
    TimedOut,
)
from telegram.ext import ContextTypes

# Match specific Telegram errors before their base classes.
_ERROR_MESSAGES = (
    (Forbidden, "Unauthorized error"),
    (BadRequest, "BadRequest error"),
    (TimedOut, "TimedOut error"),
    (NetworkError, "NetworkError"),
    (ChatMigrated, "ChatMigrated error"),
    (TelegramError, "TelegramError"),
)


async def telegram_error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Log update and job errors, notifying the chat when available."""
    telegram_update = update if isinstance(update, Update) else None
    chat = telegram_update.effective_chat if telegram_update else None
    user = telegram_update.effective_user if telegram_update else None
    error = context.error
    logfire.error(
        "Exception while handling an update. {extra}",
        _exc_info=error,
        extra={
            "update": telegram_update.to_dict() if telegram_update else None,
            "chat_id": chat.id if chat else None,
            "user_id": user.id if user else None,
        },
    )

    message = next((message for error_type, message in _ERROR_MESSAGES if isinstance(error, error_type)), None)
    if message is not None:
        logfire.warn(message, _exc_info=error, extra={"details": str(error)})
    elif error is not None:
        logfire.exception("Unhandled exception", _exc_info=error)

    if chat:
        await context.bot.send_message(
            chat_id=chat.id,
            text="An unexpected error occurred. Please try again later.",
        )
