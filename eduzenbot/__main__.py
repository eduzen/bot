import os
from pathlib import Path

import logfire
import peewee
import sentry_sdk
from dotenv import load_dotenv
from telegram import BotCommand, BotCommandScopeDefault
from telegram.error import InvalidToken
from telegram.ext import Application, CommandHandler, ExtBot, MessageHandler, filters

from eduzenbot.adapters.plugin_loader import load_and_register_plugins
from eduzenbot.adapters.telegram_error_handler import telegram_error_handler
from eduzenbot.domain.report_scheduler import schedule_reports
from eduzenbot.models import db
from eduzenbot.plugins.job_queue.alarms.command import (
    cancel_daily_report,
    schedule_daily_report,
)
from eduzenbot.plugins.messages.unknown import unknown
from eduzenbot.scripts.initialize_db import create_db_tables, migrate_tables

# Load environment variables from .env file
env_path = Path("../.env")
load_dotenv(env_path)

TOKEN = os.environ["TOKEN"]
SENTRY_DSN = os.getenv("SENTRY_DSN", "")
EDUZEN_ID = os.environ["EDUZEN_ID"]
PORT = int(os.getenv("PORT", "5000"))
LOG_LEVEL = os.getenv("LOG_LEVEL", "ERROR")

logfire.configure()

sentry_sdk.init(
    dsn=SENTRY_DSN,
    traces_sample_rate=0.8,
)


async def send_startup_message(bot: ExtBot) -> None:
    """Sends a message to a specific chat when the bot starts."""
    await bot.send_message(chat_id=EDUZEN_ID, text="🤖 Bot has started and is running!")


async def on_startup(app: Application) -> None:
    await send_startup_message(app.bot)

    handlers = load_and_register_plugins()
    handlers.append(CommandHandler("set", schedule_daily_report))
    handlers.append(CommandHandler("configure_report", schedule_daily_report))
    handlers.append(CommandHandler("cancel_report", cancel_daily_report))
    app.add_handlers(handlers)
    logfire.info("Plugins loaded!")
    app.add_handler(MessageHandler(filters.COMMAND, unknown))

    unique_commands = {cmd for handler in handlers if isinstance(handler, CommandHandler) for cmd in handler.commands}
    commands_for_telegram = [BotCommand(cmd, f"Description for /{cmd}...") for cmd in sorted(unique_commands)]
    await app.bot.set_my_commands(commands_for_telegram, scope=BotCommandScopeDefault())
    logfire.info("Bot commands set in Telegram.")

    try:
        await schedule_reports(
            job_queue=app.job_queue,
            bot=app.bot,
            eduzen_id=EDUZEN_ID,
        )
    except (peewee.DatabaseError, ValueError) as e:
        logfire.error(f"Failed to schedule reports on startup: {e}")


def main() -> None:
    create_db_tables()
    try:
        migrate_tables()
    except peewee.OperationalError:
        logfire.warn("Tables already updated")

    db.connect(reuse_if_open=True)
    try:
        bot = ExtBot(token=TOKEN)
        app = Application.builder().bot(bot).build()
        logfire.info("Application created")
    except InvalidToken:
        logfire.exception("Invalid token")
        return

    app.post_init = on_startup
    app.add_error_handler(telegram_error_handler)
    app.run_polling()


if __name__ == "__main__":
    main()
