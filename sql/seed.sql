INSERT INTO customers (full_name, email)
VALUES
    ('Alex Morgan', 'alex.morgan@example.test'),
    ('Jordan Lee', 'jordan.lee@example.test'),
    ('Taylor Patel', 'taylor.patel@example.test')
ON CONFLICT (email) DO NOTHING;

INSERT INTO accounts (customer_id, account_number, account_type)
VALUES
    ((SELECT customer_id FROM customers WHERE email = 'alex.morgan@example.test'), 'ACCT-1001', 'checking'),
    ((SELECT customer_id FROM customers WHERE email = 'jordan.lee@example.test'), 'ACCT-1002', 'savings'),
    ((SELECT customer_id FROM customers WHERE email = 'taylor.patel@example.test'), 'ACCT-1003', 'checking')
ON CONFLICT (account_number) DO NOTHING;

INSERT INTO transactions (
    external_reference,
    account_id,
    transaction_type,
    amount,
    occurred_at
)
VALUES
    (
        'TXN-1001',
        (SELECT account_id FROM accounts WHERE account_number = 'ACCT-1001'),
        'debit',
        125.00,
        CURRENT_TIMESTAMP - INTERVAL '7 minutes'
    ),
    (
        'TXN-1002',
        (SELECT account_id FROM accounts WHERE account_number = 'ACCT-1001'),
        'debit',
        12500.00,
        CURRENT_TIMESTAMP - INTERVAL '6 minutes'
    ),
    (
        'TXN-1003',
        (SELECT account_id FROM accounts WHERE account_number = 'ACCT-1001'),
        'credit',
        45.00,
        CURRENT_TIMESTAMP - INTERVAL '2 minutes'
    ),
    (
        'TXN-1004',
        (SELECT account_id FROM accounts WHERE account_number = 'ACCT-1002'),
        'debit',
        80.00,
        CURRENT_TIMESTAMP - INTERVAL '3 minutes'
    ),
    (
        'TXN-1005',
        (SELECT account_id FROM accounts WHERE account_number = 'ACCT-1003'),
        'credit',
        300.00,
        CURRENT_TIMESTAMP - INTERVAL '1 minute'
    )
ON CONFLICT (external_reference) DO NOTHING;
