"""Database helper functions for the petty cash Telegram bot."""

from __future__ import annotations

import os
from contextlib import contextmanager
from typing import Any, Dict, List, Optional, Sequence

from mysql.connector import pooling

from config import config


config.ensure_uploads_dir()


POOL: pooling.MySQLConnectionPool = pooling.MySQLConnectionPool(
    pool_name="petty_cash_pool",
    pool_size=int(os.getenv("DB_POOL_SIZE", "5")),
    host=config.db_host,
    user=config.db_user,
    password=config.db_password,
    database=config.db_name,
    charset="utf8mb4",
    collation="utf8mb4_unicode_ci",
)


@contextmanager
def get_connection():
    conn = POOL.get_connection()
    try:
        yield conn
    finally:
        conn.close()


def _execute(query: str, params: Sequence[Any] | None = None) -> int:
    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(query, params or [])
            conn.commit()
            return cursor.rowcount


def _fetchone(query: str, params: Sequence[Any] | None = None) -> Optional[Dict[str, Any]]:
    with get_connection() as conn:
        with conn.cursor(dictionary=True) as cursor:
            cursor.execute(query, params or [])
            return cursor.fetchone()


def _fetchall(query: str, params: Sequence[Any] | None = None) -> List[Dict[str, Any]]:
    with get_connection() as conn:
        with conn.cursor(dictionary=True) as cursor:
            cursor.execute(query, params or [])
            return cursor.fetchall()


def get_member(telegram_id: int) -> Optional[Dict[str, Any]]:
    return _fetchone(
        "SELECT telegram_id, username, full_name, is_active, join_date FROM Member WHERE telegram_id = %s",
        (telegram_id,),
    )


def get_active_members() -> List[Dict[str, Any]]:
    return _fetchall(
        "SELECT telegram_id, username, full_name FROM Member WHERE is_active = TRUE",
    )


def create_invoice(member_id: int, month: int, year: int, amount: int) -> int:
    existing = _fetchone(
        """
        SELECT invoice_id FROM Invoice
        WHERE member_id = %s AND due_month = %s AND due_year = %s
        """,
        (member_id, month, year),
    )
    if existing:
        return existing["invoice_id"]

    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO Invoice (member_id, due_month, due_year, amount_due, status)
                VALUES (%s, %s, %s, %s, 'UNPAID')
                """,
                (member_id, month, year, amount),
            )
            conn.commit()
            return cursor.lastrowid


def get_unpaid_debt(member_id: int) -> int:
    row = _fetchone(
        """
        SELECT COALESCE(SUM(amount_due), 0) AS total
        FROM Invoice
        WHERE member_id = %s AND status IN ('UNPAID', 'PENDING')
        """,
        (member_id,),
    )
    return int(row["total"]) if row else 0


def get_oldest_unpaid_invoice(member_id: int) -> Optional[Dict[str, Any]]:
    return _fetchone(
        """
        SELECT * FROM Invoice
        WHERE member_id = %s AND status = 'UNPAID'
        ORDER BY due_year ASC, due_month ASC, invoice_id ASC
        LIMIT 1
        """,
        (member_id,),
    )


def set_invoice_pending(invoice_id: int, receipt_path: str) -> None:
    _execute(
        """
        UPDATE Invoice
        SET status = 'PENDING', receipt_url = %s, submitted_at = NOW()
        WHERE invoice_id = %s
        """,
        (receipt_path, invoice_id),
    )


def update_invoice_status(invoice_id: int, status: str) -> None:
    _execute(
        "UPDATE Invoice SET status = %s WHERE invoice_id = %s",
        (status, invoice_id),
    )


def reset_invoice(invoice_id: int) -> None:
    _execute(
        """
        UPDATE Invoice
        SET status = 'UNPAID', receipt_url = NULL, submitted_at = NULL
        WHERE invoice_id = %s
        """,
        (invoice_id,),
    )


def get_pending_invoices() -> List[Dict[str, Any]]:
    return _fetchall(
        """
        SELECT i.invoice_id, i.member_id, i.due_month, i.due_year,
               i.amount_due, i.submitted_at, i.receipt_url,
               m.full_name
        FROM Invoice i
        JOIN Member m ON i.member_id = m.telegram_id
        WHERE i.status = 'PENDING'
        ORDER BY i.submitted_at ASC
        """,
    )


def get_invoice(invoice_id: int) -> Optional[Dict[str, Any]]:
    return _fetchone(
        """
        SELECT i.*, m.full_name
        FROM Invoice i
        JOIN Member m ON i.member_id = m.telegram_id
        WHERE i.invoice_id = %s
        """,
        (invoice_id,),
    )


def get_unpaid_members_for_month(year: int, month: int) -> List[Dict[str, Any]]:
    return _fetchall(
        """
        SELECT DISTINCT m.telegram_id, m.full_name
        FROM Invoice i
        JOIN Member m ON i.member_id = m.telegram_id
        WHERE i.due_year = %s AND i.due_month = %s AND i.status = 'UNPAID'
        """,
        (year, month),
    )


