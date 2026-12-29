from pathlib import Path

import psycopg

from app import DATABASE_URL


def main():
    sql_path = Path(__file__).with_name("banking_transaction_monitoring.sql")
    with psycopg.connect(DATABASE_URL) as connection:
        with connection.cursor() as cursor:
            cursor.execute("SELECT to_regclass('public.customers')")
            if cursor.fetchone()[0] is not None:
                print("Database already initialized; leaving existing data unchanged.")
                return

            cursor.execute(sql_path.read_text(encoding="utf-8"))
    print("Initialized database with fictional sample data.")


if __name__ == "__main__":
    main()
