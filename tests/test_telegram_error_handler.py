from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from telegram.error import BadRequest, NetworkError, TimedOut

from eduzenbot.adapters.telegram_error_handler import telegram_error_handler


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("error", "message"),
    [
        (BadRequest("bad request"), "BadRequest error"),
        (TimedOut(), "TimedOut error"),
        (NetworkError("offline"), "NetworkError"),
    ],
)
async def test_telegram_errors_get_the_most_specific_message(error, message):
    context = MagicMock(error=error)
    context.bot.send_message = AsyncMock()

    with patch("eduzenbot.adapters.telegram_error_handler.logfire") as logfire:
        await telegram_error_handler(None, context)

    logfire.warn.assert_called_once_with(message, _exc_info=error, extra={"details": str(error)})
    context.bot.send_message.assert_not_awaited()
