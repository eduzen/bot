"""
alarms - show_daily_report
users - list_users
scheduled_reports - list_reports_configured
show_config_report - show_daily_report
"""

from collections.abc import Iterator

import logfire
from peewee import DatabaseError
from tabulate import tabulate
from telegram import Update
from telegram.error import TelegramError
from telegram.ext import ContextTypes

from eduzenbot.auth.restricted import restricted
from eduzenbot.decorators import create_user
from eduzenbot.models import Report, User

MAX_TELEGRAM_MESSAGE_LENGTH = 4096  # or ~4000 to leave some margin for markup


def chunk_text(text: str, chunk_size: int = 4000) -> Iterator[str]:
    """Yield successive chunks of up to chunk_size characters."""
    for i in range(0, len(text), chunk_size):
        yield text[i : i + chunk_size]


async def _send_table(context: ContextTypes.DEFAULT_TYPE, chat_id: int, rows: list[list[str | int]]) -> None:
    table = tabulate(rows, headers="firstrow", tablefmt="fancy_grid")
    for chunk in chunk_text(table, chunk_size=4000):
        await context.bot.send_message(chat_id=chat_id, text=f"```\n{chunk}\n```", parse_mode="Markdown")


@restricted
@create_user
async def list_users(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    Shows a list of users in a formatted table.
    Usage: /list_users
    """
    chat_id = update.effective_chat.id if update.effective_chat else None
    if not chat_id:
        return  # or handle the error

    # Fetch users from the DB
    users = User.select()

    table_data: list[list[str | int]] = [["ID", "First Name", "Last Name", "Username"]]

    for user in users:
        table_data.append(
            [
                user.id,
                user.first_name or "",
                user.last_name or "",
                user.username or "",
            ]
        )

    await _send_table(context, chat_id, table_data)


@restricted
@create_user
async def list_reports_configured(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    Lists all configured reports in a formatted table.
    Usage: /list_reports
    """
    chat_id = update.effective_chat.id if update.effective_chat else None
    if not chat_id:
        return  # or handle the error

    try:
        reports = Report.select()
        if not reports.exists():
            await context.bot.send_message(chat_id=chat_id, text="No reports are currently configured.")
            return
    except (DatabaseError, TelegramError) as e:
        logfire.error(f"Error fetching reports: {e}")
        await context.bot.send_message(chat_id=chat_id, text="Error retrieving reports from the database.")
        return

    table_data: list[list[str | int]] = [["Chat ID", "Hour", "Minute", "Weather?", "Dollar?", "Crypto?", "News?"]]

    for rep in reports:
        table_data.append(
            [
                rep.chat_id,
                rep.hour,
                rep.min,
                "Yes" if rep.show_weather else "No",
                "Yes" if rep.show_dollar else "No",
                "Yes" if rep.show_crypto else "No",
                "Yes" if rep.show_news else "No",
            ]
        )

    await _send_table(context, chat_id, table_data)


@create_user
async def show_daily_report(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    Show the scheduled daily report configuration for this chat.
    Usage: /alarms
    """
    chat_id = update.effective_chat.id if update.effective_chat else None

    if not chat_id:
        logfire.error("Failed to get chat_id. Update does not have effective_chat.")
        return

    # Convert to string if you store the chat_id as str in your DB
    str_chat_id = str(chat_id)

    try:
        report = Report.get(Report.chat_id == str_chat_id)
    except Report.DoesNotExist:
        # No report is configured in the database
        await context.bot.send_message(chat_id=chat_id, text="No daily alarm is currently set.")
        return

    hour = report.hour
    minute = report.min

    # Optionally, you can check if there is an actual job in the job queue:
    jobs = context.job_queue.get_jobs_by_name(str_chat_id)

    if not jobs:
        text = (
            f"You have a daily alarm saved in the database for {hour:02d}:{minute:02d}, "
            "but it doesn't seem to be scheduled in the job queue."
        )
    else:
        text = (
            f"✅ Your daily report is set for {hour:02d}:{minute:02d}.\n\n"
            f"Weather: {'Yes' if report.show_weather else 'No'}\n"
            f"Dollar: {'Yes' if report.show_dollar else 'No'}\n"
            f"Crypto: {'Yes' if report.show_crypto else 'No'}\n"
            f"News: {'Yes' if report.show_news else 'No'}"
        )

    await context.bot.send_message(chat_id=chat_id, text=text)
