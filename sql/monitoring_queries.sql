WITH high_value_alerts AS (
    SELECT
        'high_value_transaction'::text AS alert_type,
        t.account_id,
        1::bigint AS transaction_count,
        t.amount AS total_amount,
        'Transaction ' || t.external_reference || ' is at least $10,000' AS evidence,
        CURRENT_TIMESTAMP AS detected_at
    FROM transactions AS t
    WHERE t.status = 'posted'
      AND t.amount >= 10000
),
rapid_activity_alerts AS (
    SELECT
        'rapid_activity'::text AS alert_type,
        t.account_id,
        COUNT(*) AS transaction_count,
        SUM(t.amount) AS total_amount,
        COUNT(*)::text || ' posted transactions in the last 10 minutes' AS evidence,
        CURRENT_TIMESTAMP AS detected_at
    FROM transactions AS t
    WHERE t.status = 'posted'
      AND t.occurred_at >= CURRENT_TIMESTAMP - INTERVAL '10 minutes'
    GROUP BY t.account_id
    HAVING COUNT(*) >= 3
)
SELECT alert_type, account_id, transaction_count, total_amount, evidence, detected_at
FROM high_value_alerts
UNION ALL
SELECT alert_type, account_id, transaction_count, total_amount, evidence, detected_at
FROM rapid_activity_alerts
ORDER BY alert_type, account_id;
