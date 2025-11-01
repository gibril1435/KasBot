"""APScheduler setup for recurring bot tasks."""

from __future__ import annotations

import asyncio
import calendar
import datetime as dt
import logging
from zoneinfo import ZoneInfo

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from telegram.ext import Application

import database
from config import config

logger = logging.getLogger(__name__)


def start_scheduler(application: Application) -> AsyncIOScheduler:
    """Configure and start the AsyncIOScheduler."""

    tz = ZoneInfo(config.timezone)
    scheduler = AsyncIOScheduler(timezone=tz)

    async def monthly_invoices_job() -> None:
        local_now = dt.datetime.now(tz=tz)
        members = await asyncio.to_thread(database.get_active_members)
        if not members:
            logger.info("Monthly invoice job: no active members found.")
            return

        await asyncio.gather(
            *[
                asyncio.to_thread(
                    database.create_invoice,
                    member["telegram_id"],
                    local_now.month,
                    local_now.year,
                    config.monthly_fee,
                )
                for member in members
            ]
        )
        logger.info("Created invoices for %d members", len(members))

    async def reminder_job() -> None:
        now = dt.datetime.now(tz=tz)
        month_name = calendar.month_name[now.month]
        members = await asyncio.to_thread(database.get_unpaid_members_for_month, now.year, now.month)
        if not members:
            logger.info("Reminder job: no unpaid members for %s", month_name)
            return

        caption = (
            f"Reminder: Your petty cash for {month_name} is due. "
            "Please pay and use /pay to submit your receipt."
        )

        for member in members:
            chat_id = member["telegram_id"]
            try:
                await application.bot.send_photo(
                    chat_id=chat_id,
                    photo=config.qris_image_url,
                    caption=caption,
                )
            except Exception as exc:  # pragma: no cover - logging path only
                logger.warning("Failed to send reminder to %s: %s", chat_id, exc)

    scheduler.add_job(
        monthly_invoices_job,
        CronTrigger(day=1, hour=8, minute=0, timezone=tz),
        id="monthly-invoices",
        replace_existing=True,
    )

    scheduler.add_job(
        reminder_job,
        CronTrigger(day="5,10,28", hour=9, minute=0, timezone=tz),
        id="payment-reminders",
        replace_existing=True,
    )

    scheduler.start()
    logger.info("APScheduler started with jobs: %s", scheduler.get_jobs())
    return scheduler


