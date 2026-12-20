"""
stock - stock
"""

import datetime as dt
from json import JSONDecodeError

import yfinance as yf
from curl_cffi.requests.exceptions import RequestException as CurlRequestException
from requests.exceptions import RequestException
from telegram import Update
from telegram.constants import ChatAction
from telegram.error import TelegramError
from telegram.ext import ContextTypes
from yfinance.exceptions import YFException

from eduzenbot.decorators import create_user


@create_user
async def stock(update: Update, context: ContextTypes.DEFAULT_TYPE, *args: int, **kwargs: str) -> None:
    """Handle /stock command to fetch stock information."""
    await context.bot.send_chat_action(chat_id=update.effective_chat.id, action=ChatAction.TYPING)

    if not context.args:
        await update.message.reply_text("Se usa: /stock meli")
        return

    name = context.args[0]
    try:
        data = yf.Ticker(name).info
        info = (
            f"{data.get('shortName')} 📈\n"
            f"{dt.datetime.now(dt.UTC).astimezone().date()} \n"
            f"U$D {data.get('regularMarketPrice')} 💵 for {data.get('market')}\n"
            f"55 days average price {data.get('fiftyDayAverage')}\n"
        )

        await context.bot.send_photo(
            chat_id=update.effective_chat.id,
            photo=data.get("logo_url"),
            caption=info,
        )
    except KeyError:
        await update.message.reply_text(f"No encontramos nada con '{name}'")
    except (YFException, CurlRequestException, RequestException, JSONDecodeError, UnicodeDecodeError, TelegramError):
        await update.message.reply_text("Ocurrió un error al obtener la información.")
        raise
