-- Banking Transaction Monitoring & Risk Analysis System
-- PostgreSQL | Educational project using fictional data only
-- Run this script in pgAdmin or psql.

DROP TABLE IF EXISTS risk_flags CASCADE;
DROP TABLE IF EXISTS transactions CASCADE;
DROP TABLE IF EXISTS accounts CASCADE;
DROP TABLE IF EXISTS customers CASCADE;

CREATE TABLE customers (
    customer_id      INT PRIMARY KEY,
    full_name        VARCHAR(100) NOT NULL,
    email            VARCHAR(150),
    phone            VARCHAR(20),
    city             VARCHAR(60),
    date_of_birth    DATE,
    created_at       DATE NOT NULL
);

CREATE TABLE accounts (
    account_id       INT PRIMARY KEY,
    customer_id      INT NOT NULL REFERENCES customers(customer_id),
    account_type     VARCHAR(20) NOT NULL
                     CHECK (account_type IN ('SAVINGS', 'CURRENT')),
    account_status   VARCHAR(20) NOT NULL
                     CHECK (account_status IN ('ACTIVE', 'INACTIVE', 'CLOSED')),
    opened_at        DATE NOT NULL,
    opening_balance  NUMERIC(14,2) NOT NULL CHECK (opening_balance >= 0)
);

CREATE TABLE transactions (
    transaction_id   INT PRIMARY KEY,
    account_id       INT NOT NULL REFERENCES accounts(account_id),
    transaction_ts   TIMESTAMP NOT NULL,
    transaction_type VARCHAR(20) NOT NULL
                     CHECK (transaction_type IN ('DEPOSIT', 'WITHDRAWAL', 'TRANSFER', 'PAYMENT')),
    amount           NUMERIC(14,2) NOT NULL,
    channel          VARCHAR(20),
    counterparty     VARCHAR(100),
    transaction_status VARCHAR(20) NOT NULL
                     CHECK (transaction_status IN ('SUCCESS', 'FAILED', 'PENDING'))
);

CREATE TABLE risk_flags (
    flag_id          BIGSERIAL PRIMARY KEY,
    transaction_id   INT NOT NULL REFERENCES transactions(transaction_id),
    flag_type        VARCHAR(60) NOT NULL,
    flag_reason      TEXT NOT NULL,
    flagged_at       TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    review_status    VARCHAR(20) NOT NULL DEFAULT 'PENDING'
                     CHECK (review_status IN ('PENDING', 'REVIEWED', 'CLOSED'))
);

-- Fictional sample customers
INSERT INTO customers VALUES
(1, 'Aarav Mehta', 'aarav@example.test', '9000000001', 'Mumbai', '1994-04-12', '2020-02-10'),
(2, 'Diya Sharma', 'diya@example.test', '9000000002', 'Pune', '1997-08-21', '2021-06-15'),
(3, 'Kabir Roy', 'kabir@example.test', '9000000003', 'Kolkata', '1991-11-03', '2019-09-01'),
(4, 'Mira Nair', NULL, '9000000004', 'Bengaluru', '1995-01-19', '2022-03-22'),
(5, 'Ishaan Das', 'ishaan@example.test', NULL, 'Hyderabad', '1989-06-30', '2018-12-05'),
(6, 'Anaya Singh', 'anaya@example.test', '9000000006', 'Delhi', '1998-02-14', '2023-01-17');

INSERT INTO accounts VALUES
(101, 1, 'SAVINGS', 'ACTIVE', '2020-02-10', 25000),
(102, 1, 'CURRENT', 'ACTIVE', '2022-01-12', 80000),
(103, 2, 'SAVINGS', 'ACTIVE', '2021-06-15', 15000),
(104, 3, 'SAVINGS', 'ACTIVE', '2019-09-01', 42000),
(105, 4, 'CURRENT', 'ACTIVE', '2022-03-22', 60000),
(106, 5, 'SAVINGS', 'INACTIVE', '2018-12-05', 10000),
(107, 6, 'SAVINGS', 'ACTIVE', '2023-01-17', 18000);

-- Fictional transactions; amounts and patterns are deliberately varied for SQL practice.
INSERT INTO transactions VALUES
(1001,101,'2026-11-01 09:10:00','DEPOSIT',15000,'BRANCH','Cash deposit','SUCCESS'),
(1002,101,'2026-11-01 10:05:00','PAYMENT',1200,'ONLINE','Utility bill','SUCCESS'),
(1003,101,'2026-11-01 10:22:00','PAYMENT',950,'ONLINE','Retail merchant','SUCCESS'),
(1004,101,'2026-11-01 10:38:00','TRANSFER',1800,'MOBILE','External account','SUCCESS'),
(1005,102,'2026-11-02 12:15:00','TRANSFER',125000,'ONLINE','External account','SUCCESS'),
(1006,102,'2026-11-03 14:30:00','PAYMENT',2500,'CARD','Electronics store','SUCCESS'),
(1007,103,'2026-11-03 08:45:00','DEPOSIT',5000,'BRANCH','Cash deposit','SUCCESS'),
(1008,103,'2026-11-03 09:05:00','WITHDRAWAL',4800,'ATM','ATM withdrawal','SUCCESS'),
(1009,103,'2026-11-03 09:18:00','WITHDRAWAL',4700,'ATM','ATM withdrawal','SUCCESS'),
(1010,104,'2026-11-04 16:20:00','TRANSFER',35000,'ONLINE','External account','SUCCESS'),
(1011,104,'2026-11-04 16:25:00','TRANSFER',34000,'ONLINE','External account','SUCCESS'),
(1012,105,'2026-11-05 11:00:00','PAYMENT',3200,'CARD','Grocery store','SUCCESS'),
(1013,105,'2026-11-06 13:40:00','DEPOSIT',22000,'BRANCH','Cash deposit','PENDING'),
(1014,106,'2026-11-07 10:10:00','WITHDRAWAL',1500,'ATM','ATM withdrawal','SUCCESS'),
(1015,107,'2026-11-08 18:30:00','PAYMENT',900,'MOBILE','Online subscription','FAILED'),
(1016,107,'2026-11-08 18:42:00','PAYMENT',900,'MOBILE','Online subscription','FAILED'),
(1017,107,'2026-11-08 18:55:00','PAYMENT',900,'MOBILE','Online subscription','SUCCESS'),
(1018,101,'2026-11-09 09:00:00','DEPOSIT',200000,'BRANCH','Cash deposit','SUCCESS'),
(1019,102,'2026-11-09 15:10:00','TRANSFER',78000,'ONLINE','External account','SUCCESS'),
(1020,104,'2026-11-10 12:00:00','PAYMENT',1250,'CARD','Restaurant','SUCCESS');

-- 1. Transaction volume and value by status
SELECT transaction_status, COUNT(*) AS transaction_count,
       SUM(amount) AS total_amount
FROM transactions
GROUP BY transaction_status
ORDER BY transaction_count DESC;

-- 2. Customer-wise transaction summary
SELECT c.customer_id, c.full_name, COUNT(t.transaction_id) AS txn_count,
       COALESCE(SUM(t.amount) FILTER (WHERE t.transaction_status = 'SUCCESS'), 0) AS successful_amount
FROM customers c
LEFT JOIN accounts a ON a.customer_id = c.customer_id
LEFT JOIN transactions t ON t.account_id = a.account_id
GROUP BY c.customer_id, c.full_name
ORDER BY successful_amount DESC;

-- 3. Transactions above a configurable review threshold (example: 100,000)
SELECT transaction_id, account_id, transaction_ts, amount, transaction_type
FROM transactions
WHERE amount >= 100000 AND transaction_status = 'SUCCESS'
ORDER BY amount DESC;

-- 4. Accounts with unusually high transaction frequency on a single day
SELECT account_id, transaction_ts::date AS txn_date, COUNT(*) AS txn_count
FROM transactions
WHERE transaction_status = 'SUCCESS'
GROUP BY account_id, transaction_ts::date
HAVING COUNT(*) >= 3
ORDER BY txn_count DESC;

-- 5. Multiple successful transactions within a 30-minute window
WITH ordered_txns AS (
    SELECT transaction_id, account_id, transaction_ts, amount,
           LAG(transaction_ts) OVER (
               PARTITION BY account_id ORDER BY transaction_ts
           ) AS previous_ts
    FROM transactions
    WHERE transaction_status = 'SUCCESS'
)
SELECT transaction_id, account_id, transaction_ts, amount,
       previous_ts, transaction_ts - previous_ts AS time_since_previous
FROM ordered_txns
WHERE previous_ts IS NOT NULL
  AND transaction_ts - previous_ts <= INTERVAL '30 minutes';

-- 6. Repeated same-amount transactions on the same account and date
SELECT account_id, transaction_ts::date AS txn_date, amount,
       COUNT(*) AS repeated_count
FROM transactions
WHERE transaction_status = 'SUCCESS'
GROUP BY account_id, transaction_ts::date, amount
HAVING COUNT(*) > 1;

-- 7. Failed and pending transactions requiring operational follow-up
SELECT transaction_id, account_id, transaction_ts, amount,
       transaction_status, channel
FROM transactions
WHERE transaction_status IN ('FAILED', 'PENDING')
ORDER BY transaction_ts;

-- 8. Transactions on inactive or closed accounts
SELECT t.transaction_id, t.account_id, a.account_status,
       t.transaction_ts, t.amount, t.transaction_status
FROM transactions t
JOIN accounts a ON a.account_id = t.account_id
WHERE a.account_status <> 'ACTIVE';

-- 9. Daily transaction totals
SELECT transaction_ts::date AS txn_date,
       COUNT(*) AS txn_count,
       SUM(amount) AS total_amount
FROM transactions
WHERE transaction_status = 'SUCCESS'
GROUP BY transaction_ts::date
ORDER BY txn_date;

-- 10. Monthly transaction totals
SELECT DATE_TRUNC('month', transaction_ts)::date AS txn_month,
       COUNT(*) AS txn_count,
       SUM(amount) AS total_amount
FROM transactions
WHERE transaction_status = 'SUCCESS'
GROUP BY DATE_TRUNC('month', transaction_ts)
ORDER BY txn_month;

-- 11. Accounts whose total successful transaction value exceeds 100,000
SELECT account_id, SUM(amount) AS successful_txn_value
FROM transactions
WHERE transaction_status = 'SUCCESS'
GROUP BY account_id
HAVING SUM(amount) > 100000
ORDER BY successful_txn_value DESC;

-- 12. Customer records with missing contact information
SELECT customer_id, full_name, email, phone
FROM customers
WHERE email IS NULL OR BTRIM(email) = ''
   OR phone IS NULL OR BTRIM(phone) = '';

-- 13. Basic invalid amount check (should return no rows due to intended data rules)
SELECT transaction_id, amount
FROM transactions
WHERE amount <= 0;

-- 14. Rank transactions by amount within each account
SELECT transaction_id, account_id, amount,
       DENSE_RANK() OVER (PARTITION BY account_id ORDER BY amount DESC) AS amount_rank
FROM transactions
WHERE transaction_status = 'SUCCESS';

-- 15. Compare each successful transaction with the previous successful transaction amount
WITH txn_comparison AS (
    SELECT transaction_id, account_id, transaction_ts, amount,
           LAG(amount) OVER (
               PARTITION BY account_id ORDER BY transaction_ts
           ) AS previous_amount
    FROM transactions
    WHERE transaction_status = 'SUCCESS'
)
SELECT transaction_id, account_id, transaction_ts, amount,
       previous_amount, amount - previous_amount AS amount_change
FROM txn_comparison
WHERE previous_amount IS NOT NULL;

-- 16. Create a reusable view for successful transaction reporting
CREATE OR REPLACE VIEW successful_transaction_report AS
SELECT t.transaction_id, c.customer_id, c.full_name, a.account_id,
       t.transaction_ts, t.transaction_type, t.amount, t.channel
FROM transactions t
JOIN accounts a ON a.account_id = t.account_id
JOIN customers c ON c.customer_id = a.customer_id
WHERE t.transaction_status = 'SUCCESS';

-- 17. Review the view
SELECT * FROM successful_transaction_report
ORDER BY transaction_ts;

-- 18. Populate risk_flags with illustrative rule-based flags.
-- These are review indicators only, not proof of wrongdoing or regulatory decisions.
INSERT INTO risk_flags (transaction_id, flag_type, flag_reason)
SELECT transaction_id, 'HIGH_VALUE',
       'Successful transaction meets the illustrative high-value threshold of 100,000.'
FROM transactions
WHERE transaction_status = 'SUCCESS' AND amount >= 100000;

INSERT INTO risk_flags (transaction_id, flag_type, flag_reason)
SELECT t.transaction_id, 'RAPID_ACTIVITY',
       'At least two earlier successful transactions occurred on this account within the preceding 30 minutes.'
FROM transactions t
WHERE t.transaction_status = 'SUCCESS'
  AND (
      SELECT COUNT(*)
      FROM transactions prior
      WHERE prior.account_id = t.account_id
        AND prior.transaction_status = 'SUCCESS'
        AND prior.transaction_ts < t.transaction_ts
        AND prior.transaction_ts >= t.transaction_ts - INTERVAL '30 minutes'
  ) >= 2;

-- 19. Review queue: flags awaiting human review
SELECT rf.flag_id, rf.transaction_id, rf.flag_type, rf.flag_reason,
       rf.flagged_at, rf.review_status
FROM risk_flags rf
WHERE rf.review_status = 'PENDING'
ORDER BY rf.flagged_at DESC;

-- 20. Risk flag counts by type
SELECT flag_type, COUNT(*) AS flagged_transactions
FROM risk_flags
GROUP BY flag_type
ORDER BY flagged_transactions DESC;
