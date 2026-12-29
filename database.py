import os
from pathlib import Path

import psycopg


DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://postgres:postgres@localhost:54329/transaction_monitoring",
)

_initialized_url = None


def initialize_database():
    global _initialized_url

    if _initialized_url == DATABASE_URL:
        return False

    sql_path = Path(__file__).with_name("banking_transaction_monitoring.sql")
    with psycopg.connect(DATABASE_URL) as connection:
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_xact_lock(73920123)")
            cursor.execute("SELECT to_regclass('public.customers')")
            if cursor.fetchone()[0] is not None:
                _initialized_url = DATABASE_URL
                return False

            cursor.execute(sql_path.read_text(encoding="utf-8"))

    _initialized_url = DATABASE_URL
    return True
