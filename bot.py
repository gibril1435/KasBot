"""Telegram bot entry-point for the petty cash manager."""

from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from typing import Final
from uuid import uuid4

from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    ConversationHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

import database
from config import config
from scheduler import start_scheduler


logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

WAITING_FOR_RECEIPT: Final[int] = 1


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /start command."""
    message = (
        "Welcome to the Petty Cash Bot!\n\n"
        "Use /check to see your outstanding balance and /pay to submit your receipt."
    )
    if update.effective_message:
        await update.effective_message.reply_text(message)


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await start(update, context)


async def check_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_id = update.effective_user.id
    total = await asyncio.to_thread(database.get_unpaid_debt, user_id)
    message = (
        f"Your total outstanding balance is Rp {total:,}."
        if total
        else "You are all paid up! Thank you."
    )
    if update.effective_message:
        await update.effective_message.reply_text(message)


async def pay_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    user_id = update.effective_user.id
    invoice = await asyncio.to_thread(database.get_oldest_unpaid_invoice, user_id)
    if not invoice:
        if update.effective_message:
            await update.effective_message.reply_text("You do not have any outstanding invoices right now.")
        return ConversationHandler.END

    context.user_data["invoice_id"] = invoice["invoice_id"]
    if update.effective_message:
        await update.effective_message.reply_text(
            "You have an outstanding balance. Please upload your receipt image to confirm payment."
        )
    return WAITING_FOR_RECEIPT


async def _download_receipt(update: Update, file_name: str) -> Path:
    telegram_file = await update.message.photo[-1].get_file()
    uploads_dir = config.ensure_uploads_dir()
    file_path = uploads_dir / file_name
    await telegram_file.download_to_drive(str(file_path))
    return file_path


async def pay_receive_photo(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    invoice_id = context.user_data.get("invoice_id")
    if not invoice_id:
        if update.effective_message:
            await update.effective_message.reply_text("Please start again with /pay.")
        return ConversationHandler.END

    user_id = update.effective_user.id
    file_name = f"receipt_{user_id}_{uuid4().hex}.jpg"
    file_path = await _download_receipt(update, file_name)
    relative_path = file_path.name

    await asyncio.to_thread(database.set_invoice_pending, invoice_id, str(relative_path))
    if update.effective_message:
        await update.effective_message.reply_text(
            "Thank you! Your receipt has been submitted and is now awaiting approval from an operator."
        )
    return ConversationHandler.END


async def pay_receive_non_photo(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if update.effective_message:
        await update.effective_message.reply_text("Please upload an image of your receipt.")
    return WAITING_FOR_RECEIPT


async def pay_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if update.effective_message:
        await update.effective_message.reply_text("Payment submission cancelled.")
    return ConversationHandler.END


def build_application() -> Application:
    application = Application.builder().token(config.telegram_bot_token).build()

    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("check", check_command))

    pay_handler = ConversationHandler(
        entry_points=[CommandHandler("pay", pay_start)],
        states={
            WAITING_FOR_RECEIPT: [
                MessageHandler(filters.PHOTO & ~filters.COMMAND, pay_receive_photo),
                MessageHandler(~filters.PHOTO & ~filters.COMMAND, pay_receive_non_photo),
            ]
        },
        fallbacks=[CommandHandler("cancel", pay_cancel)],
    )
    application.add_handler(pay_handler)

    return application


def main() -> None:
    application = build_application()
    scheduler = start_scheduler(application)
    try:
        application.run_polling()
    finally:
        scheduler.shutdown(wait=False)


if __name__ == "__main__":
    main()


