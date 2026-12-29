import hmac
import logging
import os
from datetime import datetime
from decimal import Decimal

import psycopg
import streamlit as st

st.set_page_config(page_title="Banking Transaction Monitor", page_icon="🏦", layout="wide")

try:
    _secrets = st.secrets
except FileNotFoundError:
    _secrets = {}


def setting(name, default=None):
    if name in os.environ:
        return os.environ[name]
    try:
        return _secrets[name]
    except (FileNotFoundError, KeyError):
        return default


DATABASE_URL = setting("DATABASE_URL")
ADMIN_USERNAME = setting("ADMIN_USERNAME", "admin")
ADMIN_PASSWORD = setting("ADMIN_PASSWORD", "")

if not DATABASE_URL:
    st.error("Configure DATABASE_URL in Streamlit secrets to connect PostgreSQL.")
    st.stop()

os.environ["DATABASE_URL"] = DATABASE_URL

from database import initialize_database


def fetch_all(query, params=None):
    with psycopg.connect(DATABASE_URL) as connection:
        with connection.cursor() as cursor:
            cursor.execute(query, params)
            columns = [column.name for column in cursor.description]
            return [dict(zip(columns, row)) for row in cursor.fetchall()]


def execute(query, params=None):
    try:
        with psycopg.connect(DATABASE_URL) as connection:
            with connection.cursor() as cursor:
                cursor.execute(query, params)
    except psycopg.Error as error:
        logging.exception("Database write failed")
        message = error.diag.message_primary if error.diag else None
        st.error(f"Could not save the change: {message or 'check the entered values and try again.'}")
        return False
    st.success("Saved.")
    st.cache_data.clear()
    st.rerun()


def delete_transaction(transaction_id):
    try:
        with psycopg.connect(DATABASE_URL) as connection:
            with connection.cursor() as cursor:
                cursor.execute("DELETE FROM risk_flags WHERE transaction_id=%s", (transaction_id,))
                cursor.execute("DELETE FROM transactions WHERE transaction_id=%s", (transaction_id,))
    except psycopg.Error as error:
        logging.exception("Transaction deletion failed")
        message = error.diag.message_primary if error.diag else None
        st.error(f"Could not delete the transaction: {message or 'check the database and try again.'}")
        return
    st.session_state.pop("confirm_transaction_delete", None)
    st.cache_data.clear()
    st.success("Transaction and its risk flags were deleted.")
    st.rerun()


try:
    initialize_database()
except psycopg.Error:
    logging.exception("Database initialization or connection failed")
    st.error("Could not connect to or initialize PostgreSQL. Check DATABASE_URL and database availability.")
    st.stop()


@st.cache_data(ttl=10)
def load_dashboard_data():
    summary = fetch_all(
        """
        SELECT transaction_status, COUNT(*) AS transaction_count,
               COALESCE(SUM(amount), 0) AS total_amount
        FROM transactions
        GROUP BY transaction_status
        ORDER BY transaction_status
        """
    )
    customers = fetch_all(
        """
        SELECT c.customer_id, c.full_name, COUNT(t.transaction_id) AS txn_count,
               COALESCE(SUM(t.amount) FILTER (
                   WHERE t.transaction_status = 'SUCCESS'
               ), 0) AS successful_amount
        FROM customers c
        LEFT JOIN accounts a ON a.customer_id = c.customer_id
        LEFT JOIN transactions t ON t.account_id = a.account_id
        GROUP BY c.customer_id, c.full_name
        ORDER BY successful_amount DESC
        """
    )
    transactions = fetch_all(
        """
        SELECT t.transaction_id, c.full_name, t.account_id, t.transaction_ts,
               t.transaction_type, t.amount, t.channel, t.transaction_status
        FROM transactions t
        JOIN accounts a ON a.account_id = t.account_id
        JOIN customers c ON c.customer_id = a.customer_id
        ORDER BY t.transaction_ts DESC
        LIMIT 20
        """
    )
    risk_flags = fetch_all(
        """
        SELECT flag_id, transaction_id, flag_type, flag_reason, flagged_at, review_status
        FROM risk_flags
        ORDER BY flagged_at DESC
        """
    )
    totals = fetch_all(
        """
        SELECT COUNT(*) AS total_transactions,
               COALESCE(SUM(amount) FILTER (
                   WHERE transaction_status = 'SUCCESS'
               ), 0) AS successful_amount
        FROM transactions
        """
    )[0]
    return summary, customers, transactions, risk_flags, totals


def load_records(table, order_by):
    allowed_tables = {"customers", "accounts", "transactions", "risk_flags"}
    if table not in allowed_tables:
        raise ValueError("Unsupported table.")
    return fetch_all(f"SELECT * FROM {table} ORDER BY {order_by}")


def admin_login():
    with st.sidebar:
        st.subheader("Administrator")
        if st.session_state.get("admin_authenticated", False):
            st.success("Editing enabled")
            if st.button("Sign out", use_container_width=True):
                st.session_state["admin_authenticated"] = False
                st.rerun()
            return True

        if not ADMIN_PASSWORD:
            st.info("Editing is disabled until ADMIN_PASSWORD is set in app secrets.")
            return False

        with st.form("admin_login"):
            username = st.text_input("Username", value="admin")
            password = st.text_input("Password", type="password")
            submitted = st.form_submit_button("Sign in", use_container_width=True)
        if submitted:
            username_matches = hmac.compare_digest(
                username.encode("utf-8"), ADMIN_USERNAME.encode("utf-8")
            )
            password_matches = hmac.compare_digest(
                password.encode("utf-8"), ADMIN_PASSWORD.encode("utf-8")
            )
            if username_matches and password_matches:
                st.session_state["admin_authenticated"] = True
                st.rerun()
            st.error("Incorrect administrator username or password.")
        return False


def render_customer_editor():
    customers = load_records("customers", "customer_id")
    customer_by_id = {row["customer_id"]: row for row in customers}
    customer_id = st.selectbox(
        "Customer",
        list(customer_by_id),
        format_func=lambda value: f'{value} · {customer_by_id[value]["full_name"]}',
        key="customer_to_edit",
    )
    customer = customer_by_id[customer_id]
    with st.form("edit_customer"):
        full_name = st.text_input("Full name", value=customer["full_name"])
        email = st.text_input("Email", value=customer["email"] or "")
        phone = st.text_input("Phone", value=customer["phone"] or "")
        city = st.text_input("City", value=customer["city"] or "")
        date_of_birth = st.date_input("Date of birth", value=customer["date_of_birth"])
        created_at = st.date_input("Customer since", value=customer["created_at"])
        if st.form_submit_button("Save customer"):
            execute(
                """
                UPDATE customers
                SET full_name=%s, email=%s, phone=%s, city=%s,
                    date_of_birth=%s, created_at=%s
                WHERE customer_id=%s
                """,
                (
                    full_name, email or None, phone or None, city or None,
                    date_of_birth, created_at, customer_id,
                ),
            )


def render_account_editor():
    accounts = load_records("accounts", "account_id")
    customers = load_records("customers", "customer_id")
    names = {row["customer_id"]: row["full_name"] for row in customers}
    account_by_id = {row["account_id"]: row for row in accounts}
    tab_edit, tab_create = st.tabs(["Edit account", "Add account"])

    with tab_edit:
        account_id = st.selectbox(
            "Account",
            list(account_by_id),
            format_func=lambda value: f"{value} · {names[account_by_id[value]['customer_id']]}",
        )
        account = account_by_id[account_id]
        customer_ids = list(names)
        with st.form("edit_account"):
            customer_id = st.selectbox(
                "Customer",
                customer_ids,
                index=customer_ids.index(account["customer_id"]),
                format_func=lambda value: f"{value} · {names[value]}",
            )
            account_type = st.selectbox(
                "Account type", ["SAVINGS", "CURRENT"],
                index=["SAVINGS", "CURRENT"].index(account["account_type"]),
            )
            account_status = st.selectbox(
                "Status", ["ACTIVE", "INACTIVE", "CLOSED"],
                index=["ACTIVE", "INACTIVE", "CLOSED"].index(account["account_status"]),
            )
            opened_at = st.date_input("Opened at", value=account["opened_at"])
            opening_balance = st.number_input(
                "Opening balance", min_value=0.0, step=100.0,
                value=float(account["opening_balance"]),
            )
            if st.form_submit_button("Save account"):
                execute(
                    """
                    UPDATE accounts
                    SET customer_id=%s, account_type=%s, account_status=%s,
                        opened_at=%s, opening_balance=%s
                    WHERE account_id=%s
                    """,
                    (customer_id, account_type, account_status, opened_at,
                     Decimal(str(opening_balance)), account_id),
                )

    with tab_create:
        with st.form("create_account"):
            new_account_id = st.number_input(
                "Account ID", min_value=1, step=1,
                value=max(account_by_id, default=100) + 1,
                key=f"new_account_id_{max(account_by_id, default=100)}",
            )
            customer_id = st.selectbox(
                "Customer", list(names),
                format_func=lambda value: f"{value} · {names[value]}",
                key="new_account_customer",
            )
            account_type = st.selectbox("Account type", ["SAVINGS", "CURRENT"], key="new_account_type")
            opened_at = st.date_input("Opened at", key="new_account_date")
            opening_balance = st.number_input(
                "Opening balance", min_value=0.0, step=100.0, key="new_account_balance"
            )
            if st.form_submit_button("Create account"):
                execute(
                    """
                    INSERT INTO accounts
                    (account_id, customer_id, account_type, account_status, opened_at, opening_balance)
                    VALUES (%s, %s, %s, 'ACTIVE', %s, %s)
                    """,
                    (int(new_account_id), customer_id, account_type, opened_at,
                     Decimal(str(opening_balance))),
                )


def render_transaction_editor():
    transactions = load_records("transactions", "transaction_ts DESC")
    accounts = load_records("accounts", "account_id")
    account_ids = [row["account_id"] for row in accounts]
    transaction_by_id = {row["transaction_id"]: row for row in transactions}
    tab_edit, tab_create = st.tabs(["Edit or delete", "Add transaction"])

    with tab_edit:
        transaction_id = st.selectbox(
            "Transaction",
            list(transaction_by_id),
            format_func=lambda value: (
                f"{value} · {transaction_by_id[value]['transaction_type']} · "
                f"{transaction_by_id[value]['amount']} · "
                f"{transaction_by_id[value]['transaction_status']}"
            ),
        )
        transaction = transaction_by_id[transaction_id]
        with st.form("edit_transaction"):
            account_id = st.selectbox(
                "Account", account_ids, index=account_ids.index(transaction["account_id"])
            )
            transaction_ts = st.datetime_input(
                "Timestamp", value=transaction["transaction_ts"]
            )
            transaction_type = st.selectbox(
                "Type", ["DEPOSIT", "WITHDRAWAL", "TRANSFER", "PAYMENT"],
                index=["DEPOSIT", "WITHDRAWAL", "TRANSFER", "PAYMENT"].index(
                    transaction["transaction_type"]
                ),
            )
            amount = st.number_input(
                "Amount", min_value=0.01, step=100.0, value=float(transaction["amount"])
            )
            channel = st.text_input("Channel", value=transaction["channel"] or "")
            counterparty = st.text_input("Counterparty", value=transaction["counterparty"] or "")
            status = st.selectbox(
                "Status", ["SUCCESS", "FAILED", "PENDING"],
                index=["SUCCESS", "FAILED", "PENDING"].index(transaction["transaction_status"]),
            )
            if st.form_submit_button("Save transaction"):
                execute(
                    """
                    UPDATE transactions
                    SET account_id=%s, transaction_ts=%s, transaction_type=%s,
                        amount=%s, channel=%s, counterparty=%s, transaction_status=%s
                    WHERE transaction_id=%s
                    """,
                    (account_id, transaction_ts, transaction_type, Decimal(str(amount)),
                     channel or None, counterparty or None, status, transaction_id),
                )
        if st.button("Delete selected transaction", type="secondary"):
            st.session_state["confirm_transaction_delete"] = transaction_id
        if st.session_state.get("confirm_transaction_delete") == transaction_id:
            st.warning("This also deletes risk flags attached to this transaction.")
            if st.button("Confirm delete", type="primary"):
                delete_transaction(transaction_id)

    with tab_create:
        next_id = max(transaction_by_id, default=1000) + 1
        with st.form("create_transaction"):
            new_transaction_id = st.number_input(
                "Transaction ID", min_value=1, step=1, value=next_id,
                key=f"new_transaction_id_{next_id - 1}",
            )
            account_id = st.selectbox("Account", account_ids, key="new_transaction_account")
            transaction_ts = st.datetime_input(
                "Timestamp", value=datetime.now().replace(second=0, microsecond=0)
            )
            transaction_type = st.selectbox(
                "Type", ["DEPOSIT", "WITHDRAWAL", "TRANSFER", "PAYMENT"],
                key="new_transaction_type",
            )
            amount = st.number_input("Amount", min_value=0.01, step=100.0, value=100.0)
            channel = st.text_input("Channel", key="new_transaction_channel")
            counterparty = st.text_input("Counterparty", key="new_transaction_counterparty")
            status = st.selectbox(
                "Status", ["SUCCESS", "FAILED", "PENDING"],
                key="new_transaction_status",
            )
            if st.form_submit_button("Create transaction"):
                execute(
                    """
                    INSERT INTO transactions
                    (transaction_id, account_id, transaction_ts, transaction_type,
                     amount, channel, counterparty, transaction_status)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
                    """,
                    (int(new_transaction_id), account_id, transaction_ts, transaction_type,
                     Decimal(str(amount)), channel or None, counterparty or None, status),
                )


def render_risk_editor():
    flags = load_records("risk_flags", "flag_id")
    if not flags:
        st.info("No risk flags exist.")
        return
    flag_by_id = {row["flag_id"]: row for row in flags}
    flag_id = st.selectbox(
        "Risk flag",
        list(flag_by_id),
        format_func=lambda value: (
            f"{value} · transaction {flag_by_id[value]['transaction_id']} · "
            f"{flag_by_id[value]['flag_type']}"
        ),
    )
    flag = flag_by_id[flag_id]
    transaction_ids = [row["transaction_id"] for row in load_records("transactions", "transaction_id")]
    with st.form("edit_risk_flag"):
        transaction_id = st.selectbox(
            "Transaction", transaction_ids,
            index=transaction_ids.index(flag["transaction_id"]),
        )
        flag_type = st.text_input("Flag type", value=flag["flag_type"])
        reason = st.text_area("Reason", value=flag["flag_reason"])
        review_status = st.selectbox(
            "Review status", ["PENDING", "REVIEWED", "CLOSED"],
            index=["PENDING", "REVIEWED", "CLOSED"].index(flag["review_status"]),
        )
        if st.form_submit_button("Save risk flag"):
            execute(
                """
                UPDATE risk_flags
                SET transaction_id=%s, flag_type=%s, flag_reason=%s, review_status=%s
                WHERE flag_id=%s
                """,
                (transaction_id, flag_type, reason, review_status, flag_id),
            )


st.title("Banking Transaction Monitor")
st.caption("Educational dashboard · fictional sample data · public read-only view")

summary, customers, transactions, risk_flags, totals = load_dashboard_data()
status_counts = {row["transaction_status"]: row["transaction_count"] for row in summary}
metric_columns = st.columns(5)
metric_columns[0].metric("Total transactions", totals["total_transactions"])
metric_columns[1].metric("Successful value", f'{totals["successful_amount"]:,.2f}')
for column, status in zip(metric_columns[2:], ["SUCCESS", "FAILED", "PENDING"]):
    column.metric(f"{status.title()} transactions", status_counts.get(status, 0))

st.subheader("Recent transactions")
st.dataframe(transactions, width="stretch", hide_index=True)

customer_tab, risk_tab = st.tabs(["Customer activity", "Risk review queue"])
with customer_tab:
    st.dataframe(customers, width="stretch", hide_index=True)
with risk_tab:
    st.dataframe(risk_flags, width="stretch", hide_index=True)

if admin_login():
    st.divider()
    st.header("Data management")
    customer_tab, account_tab, transaction_tab, flag_tab = st.tabs(
        ["Customers", "Accounts", "Transactions", "Risk flags"]
    )
    with customer_tab:
        render_customer_editor()
    with account_tab:
        render_account_editor()
    with transaction_tab:
        render_transaction_editor()
    with flag_tab:
        render_risk_editor()
