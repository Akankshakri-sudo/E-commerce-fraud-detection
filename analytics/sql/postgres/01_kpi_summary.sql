-- ============================================================================
-- 01 - Executive KPI Summary (PostgreSQL)
-- ----------------------------------------------------------------------------
-- Core business KPIs from project spec section 9. Uses CTEs, CASE WHEN,
-- aggregations. Every number on the Executive Dashboard comes from this
-- logic (the FastAPI service layer runs the equivalent parameterised query).
--
-- NOTE ON WORDING: "suspicious" always means *potentially* suspicious.
-- No KPI here claims confirmed fraud - that requires human investigation.
-- ============================================================================

WITH delivered_orders AS (
    SELECT order_id, customer_id, total_amount, order_date
    FROM orders
    WHERE order_status = 'DELIVERED'
),
return_stats AS (
    SELECT
        COUNT(*)                                            AS total_returns,
        COUNT(*) FILTER (WHERE ordered_product_id <> returned_product_id) AS mismatch_returns,
        SUM(refund_amount) FILTER (WHERE return_status = 'APPROVED')      AS approved_refunds,
        AVG(refund_amount) FILTER (WHERE refund_amount > 0)               AS avg_refund_value
    FROM returns
),
flagged AS (
    SELECT
        COUNT(*) FILTER (WHERE risk_level IN ('MEDIUM', 'HIGH')) AS suspicious_returns,
        SUM(f.return_id IS NOT NULL AND fc.risk_level = 'HIGH')  AS high_risk_returns,
        COALESCE(SUM(r.refund_amount) FILTER (WHERE fc.risk_level IN ('MEDIUM','HIGH')
                                                 AND r.return_status = 'APPROVED'), 0)
            AS suspicious_refund_exposure
    FROM fraud_cases fc
    JOIN returns r ON r.return_id = fc.return_id
)
SELECT
    (SELECT COUNT(*) FROM delivered_orders)                              AS total_orders,
    (SELECT COUNT(*) FROM returns)                                       AS total_returns,
    ROUND((SELECT COUNT(*) FROM returns)::numeric
          / NULLIF((SELECT COUNT(*) FROM delivered_orders), 0) * 100, 2) AS return_rate_pct,
    (SELECT total_returns FROM return_stats)                             AS total_returns_dup_guard,
    (SELECT mismatch_returns FROM return_stats)                          AS product_mismatch_returns,
    ROUND((SELECT mismatch_returns FROM return_stats)::numeric
          / NULLIF((SELECT total_returns FROM return_stats), 0) * 100, 2)
                                                                         AS product_mismatch_rate_pct,
    (SELECT suspicious_returns FROM flagged)                             AS potentially_suspicious_returns,
    ROUND((SELECT suspicious_returns FROM flagged)::numeric
          / NULLIF((SELECT total_returns FROM return_stats), 0) * 100, 2)
                                                                         AS suspicious_return_rate_pct,
    ROUND((SELECT suspicious_refund_exposure FROM flagged)::numeric, 2)
                                                                         AS potentially_suspicious_refund_exposure,
    (SELECT ROUND(avg_refund_value, 2) FROM return_stats)                AS average_return_value,
    (SELECT ROUND(AVG(oi.unit_price * oi.quantity - ret.refund_amount), 2)
     FROM returns ret
     JOIN order_items oi ON oi.order_id = ret.order_id
     WHERE ret.ordered_product_id = oi.product_id)                       AS avg_price_gap_context,
    (SELECT COUNT(*) FROM customers)                                     AS total_customers,
    (SELECT ROUND(AVG(total_amount), 2) FROM delivered_orders)           AS average_order_value;
