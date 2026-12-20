"""
news - get_news
"""

import os
from json import JSONDecodeError

import httpx
import logfire
from telegram import Update
from telegram.constants import ChatAction
from telegram.error import TelegramError
from telegram.ext import ContextTypes

from eduzenbot.decorators import create_user

MAX_MESSAGE_LENGTH = 4096

client = httpx.AsyncClient()


class _InvalidNewsResponse(ValueError):
    pass


async def _get_news(country="ar"):
    api_key = os.getenv("NEWS_API_KEY")
    base_url = "https://newsapi.org/v2/top-headlines"

    params = {
        "apiKey": api_key,
    }

    if country == "ar":
        params["sources"] = "infobae,la-nacion"
    elif country == "nl":
        params["sources"] = "rtl-nieuws"
    else:
        params["sources"] = "bbc-news,techcrunch,techradar"

    response = await client.get(base_url, params=params)
    news_data = response.json()
    if not isinstance(news_data, dict):
        raise _InvalidNewsResponse("Expected an object from NewsAPI")
    articles = news_data.get("articles", [])
    if not isinstance(articles, list):
        raise _InvalidNewsResponse("Expected a list of NewsAPI articles")

    news_list = []
    for article in articles[:5]:
        if not isinstance(article, dict):
            raise _InvalidNewsResponse("Expected a NewsAPI article object")
        title = article.get("title", "No title available")
        description = article.get("description", "")
        article_url = article.get("url", "")
        news_list.append(rf"- [{title}]({article_url}): {description}")

    return "\n".join(news_list)


@create_user
async def get_news(update: Update, context: ContextTypes.DEFAULT_TYPE, *args: int, **kwargs: str) -> None:
    """
    /news country
    Retrieves the latest bot events from the EventLog.
    """
    chat_id = update.effective_chat.id if update.effective_chat else None
    if chat_id is None:
        logfire.error("No valid chat_id. Could not send events.")
        return

    await context.bot.send_chat_action(chat_id=chat_id, action=ChatAction.TYPING)

    country = context.args[0] if context.args else "us"

    try:
        news = await _get_news(country)
        if not news:
            await context.bot.send_message(
                chat_id=chat_id, text=f"No news for {country}", disable_web_page_preview=True
            )
            return

        for start in range(0, len(news), MAX_MESSAGE_LENGTH):
            chunk = news[start : start + MAX_MESSAGE_LENGTH]
            await context.bot.send_message(
                chat_id=chat_id, text=chunk, parse_mode="Markdown", disable_web_page_preview=True
            )

    except (httpx.HTTPError, JSONDecodeError, UnicodeDecodeError, _InvalidNewsResponse, TelegramError):
        logfire.exception("Error retrieving news")
        await context.bot.send_message(chat_id=chat_id, text="No hay noticias.", disable_web_page_preview=True)
