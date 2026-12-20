from datetime import UTC, datetime, time
from unittest.mock import AsyncMock, MagicMock, call

import pytest
import pytz
from telegram import Chat, Message, Update, User

from eduzenbot.models import Report
from eduzenbot.plugins.job_queue.alarms.command import alarm, schedule_daily_report


@pytest.fixture
def report_command(monkeypatch):
    monkeypatch.setenv("EDUZEN_ID", "123")
    chat = Chat(id=123, type="private")
    user = User(id=123, first_name="Admin", is_bot=False)
    message = Message(message_id=1, date=datetime.now(UTC), chat=chat, from_user=user)
    update = Update(update_id=1, message=message)
    context = MagicMock()
    context.bot.send_message = AsyncMock()
    context.job_queue.get_jobs_by_name.return_value = ()
    return update, context


@pytest.mark.asyncio
async def test_set_updates_flags_and_replaces_job(report_command):
    update, context = report_command
    context.args = ["7.3", "-WEATHER", "weather", "-crypto", "--news", "ignored"]
    existing_job = MagicMock()
    context.job_queue.get_jobs_by_name.return_value = (existing_job,)

    await schedule_daily_report(update, context)

    report = Report.get(Report.chat_id == "123")
    assert (report.hour, report.min) == (7, 30)
    assert (report.show_weather, report.show_dollar, report.show_crypto, report.show_news) == (True, True, False, True)
    existing_job.schedule_removal.assert_called_once_with()
    context.job_queue.run_daily.assert_called_once_with(
        alarm, time(7, 30, tzinfo=pytz.timezone("Europe/Amsterdam")), name="123", data="123"
    )
    assert context.bot.send_message.await_args_list == [
        call(chat_id="123", text="Previous daily timer canceled."),
        call(
            chat_id="123",
            text="✅ Your daily report is set for 07:30.\n\nWeather: Yes\nDollar: Yes\nCrypto: No\nNews: Yes",
        ),
    ]


@pytest.mark.asyncio
async def test_set_rejects_invalid_time_before_changing_report(report_command):
    update, context = report_command
    context.args = ["7.60", "-crypto"]

    await schedule_daily_report(update, context)

    assert not Report.select().exists()
    context.job_queue.get_jobs_by_name.assert_not_called()
    context.job_queue.run_daily.assert_not_called()
    context.bot.send_message.assert_awaited_once_with(
        chat_id="123", text="Please provide a valid time in the format HH.MM (0-23.59)."
    )
