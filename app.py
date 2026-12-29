import hmac
import os
import secrets
from functools import wraps

import psycopg
from flask import Flask, abort, flash, redirect, render_template, request, session, url_for

from database import DATABASE_URL, initialize_database


app = Flask(__name__)
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "local-educational-dashboard")
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.getenv("SESSION_COOKIE_SECURE", "false").lower() == "true",
)

ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "admin")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD")


@app.context_processor
def inject_template_security():
    token = session.setdefault("_csrf_token", secrets.token_urlsafe(32))
    return {"csrf_token": token, "is_admin": session.get("is_admin", False)}


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("is_admin"):
            return redirect(url_for("login"))
        submitted_token = request.form.get("csrf_token", "")
        session_token = session.get("_csrf_token", "")
        if not submitted_token or not hmac.compare_digest(submitted_token, session_token):
            abort(400, description="Invalid or missing form token.")
        return view(*args, **kwargs)

    return wrapped


@app.before_request
def ensure_database_initialized():
    initialize_database()


def fetch_all(query, params=None):
    with psycopg.connect(DATABASE_URL) as connection:
        with connection.cursor() as cursor:
            cursor.execute(query, params)
            columns = [column.name for column in cursor.description]
            return [dict(zip(columns, row)) for row in cursor.fetchall()]


def execute(query, params=None):
    with psycopg.connect(DATABASE_URL) as connection:
        with connection.cursor() as cursor:
            cursor.execute(query, params)


@app.get("/")
def dashboard():
    summary = fetch_all(
        """
        SELECT transaction_status,
               COUNT(*) AS transaction_count,
               COALESCE(SUM(amount), 0) AS total_amount
        FROM transactions
        GROUP BY transaction_status
        ORDER BY transaction_count DESC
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
        SELECT rf.flag_id, rf.transaction_id, rf.flag_type, rf.flag_reason,
               rf.flagged_at, rf.review_status
        FROM risk_flags rf
        ORDER BY rf.flagged_at DESC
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
    customer_records = fetch_all(
        """
        SELECT customer_id, full_name, email, phone, city, date_of_birth, created_at
        FROM customers
        ORDER BY customer_id
        """
    )
    account_records = fetch_all(
        """
        SELECT account_id, customer_id, account_type, account_status, opened_at,
               opening_balance
        FROM accounts
        ORDER BY account_id
        """
    )
    transaction_records = fetch_all(
        """
        SELECT transaction_id, account_id, transaction_ts, transaction_type, amount,
               channel, counterparty, transaction_status
        FROM transactions
        ORDER BY transaction_ts DESC
        """
    )
    risk_records = fetch_all(
        """
        SELECT flag_id, transaction_id, flag_type, flag_reason, review_status
        FROM risk_flags
        ORDER BY flag_id
        """
    )

    return render_template(
        "index.html",
        summary=summary,
        customers=customers,
        transactions=transactions,
        risk_flags=risk_flags,
        totals=totals,
        customer_records=customer_records,
        account_records=account_records,
        transaction_records=transaction_records,
        risk_records=risk_records,
    )


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        submitted_token = request.form.get("csrf_token", "")
        session_token = session.get("_csrf_token", "")
        if not submitted_token or not hmac.compare_digest(submitted_token, session_token):
            abort(400, description="Invalid or missing form token.")
        username = request.form.get("username", "")
        password = request.form.get("password", "")
        if ADMIN_PASSWORD and hmac.compare_digest(
            username.encode("utf-8"), ADMIN_USERNAME.encode("utf-8")
        ) and hmac.compare_digest(
            password.encode("utf-8"), ADMIN_PASSWORD.encode("utf-8")
        ):
            session.clear()
            session["is_admin"] = True
            session["_csrf_token"] = secrets.token_urlsafe(32)
            flash("Signed in. Data editing is enabled.")
            return redirect("/")
        flash("Admin login is not configured or the credentials are incorrect.")
    return render_template("login.html")


@app.post("/logout")
@admin_required
def logout():
    session.clear()
    flash("Signed out.")
    return redirect("/")


@app.post("/customers/<int:customer_id>")
@admin_required
def update_customer(customer_id):
    execute(
        """
        UPDATE customers
        SET full_name=%s, email=%s, phone=%s, city=%s, date_of_birth=%s,
            created_at=%s
        WHERE customer_id=%s
        """,
        (
            request.form["full_name"], request.form["email"] or None,
            request.form["phone"] or None, request.form["city"] or None,
            request.form["date_of_birth"] or None,
            request.form["created_at"], customer_id,
        ),
    )
    flash("Customer updated.")
    return redirect("/")


@app.post("/accounts/<int:account_id>")
@admin_required
def update_account(account_id):
    execute(
        """
        UPDATE accounts
        SET customer_id=%s, account_type=%s, account_status=%s, opened_at=%s,
            opening_balance=%s
        WHERE account_id=%s
        """,
        (
            request.form["customer_id"], request.form["account_type"],
            request.form["account_status"], request.form["opened_at"],
            request.form["opening_balance"], account_id,
        ),
    )
    flash("Account updated.")
    return redirect("/")


@app.post("/accounts")
@admin_required
def create_account():
    execute(
        """
        INSERT INTO accounts
        (account_id, customer_id, account_type, account_status, opened_at, opening_balance)
        VALUES (%s,%s,%s,%s,%s,%s)
        """,
        (
            request.form["account_id"], request.form["customer_id"],
            request.form["account_type"], request.form["account_status"],
            request.form["opened_at"], request.form["opening_balance"],
        ),
    )
    flash("Account created.")
    return redirect("/")


@app.post("/transactions/<int:transaction_id>")
@admin_required
def update_transaction(transaction_id):
    execute(
        """
        UPDATE transactions
        SET account_id=%s, transaction_ts=%s, transaction_type=%s, amount=%s,
            channel=%s, counterparty=%s, transaction_status=%s
        WHERE transaction_id=%s
        """,
        (
            request.form["account_id"], request.form["transaction_ts"],
            request.form["transaction_type"], request.form["amount"],
            request.form["channel"] or None, request.form["counterparty"] or None,
            request.form["transaction_status"], transaction_id,
        ),
    )
    flash("Transaction updated.")
    return redirect("/")


@app.post("/transactions")
@admin_required
def create_transaction():
    execute(
        """
        INSERT INTO transactions
        (transaction_id, account_id, transaction_ts, transaction_type, amount,
         channel, counterparty, transaction_status)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
        """,
        (
            request.form["transaction_id"], request.form["account_id"],
            request.form["transaction_ts"], request.form["transaction_type"],
            request.form["amount"], request.form["channel"] or None,
            request.form["counterparty"] or None,
            request.form["transaction_status"],
        ),
    )
    flash("Transaction created.")
    return redirect("/")


@app.post("/transactions/<int:transaction_id>/delete")
@admin_required
def delete_transaction(transaction_id):
    execute("DELETE FROM risk_flags WHERE transaction_id=%s", (transaction_id,))
    execute("DELETE FROM transactions WHERE transaction_id=%s", (transaction_id,))
    flash("Transaction deleted.")
    return redirect("/")


@app.post("/risk-flags/<int:flag_id>")
@admin_required
def update_risk_flag(flag_id):
    execute(
        """
        UPDATE risk_flags
        SET transaction_id=%s, flag_type=%s, flag_reason=%s, review_status=%s
        WHERE flag_id=%s
        """,
        (
            request.form["transaction_id"], request.form["flag_type"],
            request.form["flag_reason"], request.form["review_status"], flag_id,
        ),
    )
    flash("Risk flag updated.")
    return redirect("/")


@app.get("/health")
def health():
    fetch_all("SELECT 1")
    return {"status": "ok"}


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "8000")))
