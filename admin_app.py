"""Flask admin dashboard for manual invoice approvals."""

from __future__ import annotations

import asyncio
import calendar
import os
from functools import wraps
from typing import Callable

from flask import (
    Flask,
    flash,
    redirect,
    render_template,
    request,
    send_from_directory,
    session,
    url_for,
)
from telegram import Bot

import database
from config import config


app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "change-me")


def login_required(view: Callable) -> Callable:
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("logged_in"):
            return redirect(url_for("login"))
        return view(*args, **kwargs)

    return wrapped


async def _send_message(chat_id: int, text: str) -> None:
    bot = Bot(token=config.telegram_bot_token)
    await bot.send_message(chat_id=chat_id, text=text)


def notify_member(chat_id: int, text: str) -> None:
    asyncio.run(_send_message(chat_id, text))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        password = request.form.get("password", "")
        if password == config.admin_password:
            session["logged_in"] = True
            return redirect(url_for("dashboard"))
        flash("Invalid password", "error")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/")
@login_required
def dashboard():
    invoices = database.get_pending_invoices()
    return render_template("admin.html", invoices=invoices, month_lookup=calendar.month_name)


@app.route("/uploads/<path:filename>")
@login_required
def download_receipt(filename: str):
    return send_from_directory(config.ensure_uploads_dir(), filename)


@app.route("/approve/<int:invoice_id>", methods=["POST"])
@login_required
def approve(invoice_id: int):
    invoice = database.get_invoice(invoice_id)
    if not invoice:
        flash("Invoice not found", "error")
        return redirect(url_for("dashboard"))

    database.update_invoice_status(invoice_id, "PAID")
    month_name = calendar.month_name[invoice["due_month"]]
    notify_member(
        invoice["member_id"],
        f"Your payment for {month_name}/{invoice['due_year']} has been approved! Thank you.",
    )
    flash("Invoice approved", "success")
    return redirect(url_for("dashboard"))


@app.route("/reject/<int:invoice_id>", methods=["POST"])
@login_required
def reject(invoice_id: int):
    invoice = database.get_invoice(invoice_id)
    if not invoice:
        flash("Invoice not found", "error")
        return redirect(url_for("dashboard"))

    database.reset_invoice(invoice_id)
    month_name = calendar.month_name[invoice["due_month"]]
    notify_member(
        invoice["member_id"],
        "Your payment for {}/{} was rejected. Please check your receipt and resubmit using /pay.".format(
            month_name,
            invoice["due_year"],
        ),
    )
    flash("Invoice rejected", "info")
    return redirect(url_for("dashboard"))


def run():
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5000")), debug=False)


if __name__ == "__main__":
    run()

