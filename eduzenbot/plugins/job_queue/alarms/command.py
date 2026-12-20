"""
set - set_timer
"""

import datetime

import logfire
import pytz
from peewee import DoesNotExist
from telegram import Update
from telegram.ext import ContextTypes

from eduzenbot.auth.restricted import restricted
from eduzenbot.decorators import create_user
from eduzenbot.models import Report
from eduzenbot.plugins.commands.btc.command import get_crypto_report

REPORT_FEATURE_FIELDS = {
    "weather": "show_weather",
    "dollar": "show_dollar",
    "crypto": "show_crypto",
    "news": "show_news",
}


async def alarm(context: ContextTypes.DEFAULT_TYPE) -> None:
    """Send the alarm message."""
    job = context.job
    chat_id = job.data if hasattr(job, "data") else None

    if not chat_id:
        logfire.error("Alarm job missing chat_id.")
        return

    report, _ = Report.get_or_create(chat_id=chat_id)
    text = await get_crypto_report(report)
    await context.bot.send_message(chat_id=chat_id, text=text, parse_mode="Markdown")


async def remove_job_if_exists(name: str, context: ContextTypes.DEFAULT_TYPE) -> bool:
    """Remove job with given name. Returns whether job was removed."""
    current_jobs = context.job_queue.get_jobs_by_name(name)

    if not current_jobs:
        logfire.info(f"No jobs found for chat_id={name}.")
        return False

    for job in current_jobs:
        logfire.info(f"Removing job {job.name}")
        job.schedule_removal()

    return True


@create_user
@restricted
async def schedule_daily_report(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    /configurereport <time> [flags...]

    Example:
      /set 07.30 weather crypto -dollar
    Means:
      - Alarm at 07:30
      - show_weather = True
      - show_crypto = True
      - show_dollar = False

    Time format: HH.MM in 24-hour format (0-23.59)
    Prefix a feature with '-' to disable, otherwise it's enabled.
    Available features: weather, dollar, crypto, news, etc.
    """
    chat_id = str(update.effective_chat.id) if update.effective_chat else None

    if not chat_id:
        logfire.error("Failed to get chat_id. Update does not have effective_chat.")
        return

    if not context.args:
        usage_msg = (
            "Usage: /configurereport <time> [flags...]\n"
            "Example: /set 07.30 weather -crypto\n"
            "(Enables weather, disables crypto, alarm at 07:30)"
        )
        await context.bot.send_message(chat_id=chat_id, text=usage_msg)
        return

    time_arg, *feature_args = context.args
    try:
        hour_minute = float(time_arg)
        hour = int(hour_minute)
        minute = round((hour_minute - hour) * 100)

        if not (0 <= hour <= 23) or not (0 <= minute <= 59):
            raise ValueError("Invalid time range")
    except ValueError:
        await context.bot.send_message(
            chat_id=chat_id, text="Please provide a valid time in the format HH.MM (0-23.59)."
        )
        return

    try:
        report, _ = Report.get_or_create(chat_id=chat_id)
    except DoesNotExist:
        report = Report.create(chat_id=chat_id)

    for arg in feature_args:
        flag = arg.lower().removeprefix("-")
        if field := REPORT_FEATURE_FIELDS.get(flag):
            setattr(report, field, not arg.startswith("-"))

    report.hour = hour
    report.min = minute
    report.save()

    if await remove_job_if_exists(chat_id, context):
        await context.bot.send_message(chat_id=chat_id, text="Previous daily timer canceled.")

    when = datetime.time(hour=hour, minute=minute, tzinfo=pytz.timezone("Europe/Amsterdam"))
    context.job_queue.run_daily(alarm, when, name=chat_id, data=chat_id)

    prefs_msg = (
        f"✅ Your daily report is set for {hour:02d}:{minute:02d}.\n\n"
        f"Weather: {'Yes' if report.show_weather else 'No'}\n"
        f"Dollar: {'Yes' if report.show_dollar else 'No'}\n"
        f"Crypto: {'Yes' if report.show_crypto else 'No'}\n"
        f"News: {'Yes' if report.show_news else 'No'}"
    )
    await context.bot.send_message(chat_id=chat_id, text=prefs_msg)
    logfire.info(f"Daily report set for chat_id={chat_id} at {when.isoformat()}.")


@create_user
async def cancel_daily_report(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Remove the job if the user changed their mind."""
    chat_id = update.effective_chat.id if update.effective_chat else None
    if not chat_id:
        logfire.error("Failed to get chat_id. Update does not have effective_chat.")
        return

    job_removed = await remove_job_if_exists(str(chat_id), context)

    # Now, remove the record from the DB if it exists
    try:
        # Convert chat_id to string if your DB stores it that way
        report = Report.get(Report.chat_id == str(chat_id))
        report.delete_instance()
        logfire.info(f"Deleted report record for chat_id={chat_id}")
    except Report.DoesNotExist:
        logfire.info(f"No Report record to delete for chat_id={chat_id}")

    # Notify user
    if job_removed:
        await context.bot.send_message(chat_id=chat_id, text="Timer successfully cancelled, and preferences removed!")
    else:
        await context.bot.send_message(chat_id=chat_id, text="You have no active timer. Preferences removed if any.")
