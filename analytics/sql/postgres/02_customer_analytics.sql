-- ============================================================================
-- 02 - Customer Return Behaviour Analytics (PostgreSQL)
-- ----------------------------------------------------------------------------
-- Customer-level features (spec section 10) computed with window functions,
-- CTEs and HAVING. Demonstrates:
--   * ratio features via aggregation
--   * ranking with window functions (dense_rank)
--   * HAVING-filtering of behavioural segments
--   * conditional aggregation with FILTER
-- ============================================================================

WITH customer_orders AS (
    SELECT
        customer_id,
        COUNT(*)                                                     AS total_orders,
        COUNT(*) FILTER (WHERE order_status = 'DELIVERED')           AS delivered_orders,
        AVG(total_amount)                                            AS avg_order_value
    FROM orders
    GROUP BY customer_id
),
customer_returns AS (
    SELECT
        customer_id,
        COUNT(*)                                                     AS total_returns,
        SUM(refund_amount)                                           AS total_refund_amount,
        AVG(refund_amount) FILTER (WHERE refund_amount > 0)          AS avg_refund_value,
        COUNT(*) FILTER (WHERE ordered_product_id <> returned_product_id)
                                                                     AS product_mismatch_count,
        AVG(return_date::date - (
                SELECT o.delivery_date::date FROM orders o
                WHERE o.order_id = returns.order_id))                AS avg_days_to_return
    FROM returns
    GROUP BY customer_id
),
customer_features AS (
    SELECT
        c.customer_id,
        c.customer_segment,
        c.location,
        c.region,
        COALESCE(o.total_orders, 0)                    AS total_orders,
        COALESCE(o.delivered_orders, 0)                AS delivered_orders,
        COALESCE(r.total_returns, 0)                   AS total_returns,
        ROUND(COALESCE(r.total_returns, 0)::numeric
              / NULLIF(o.delivered_orders, 0), 4)      AS return_rate,
        COALESCE(r.total_refund_amount, 0)             AS total_refund_amount,
        ROUND(o.avg_order_value, 2)                    AS avg_order_value,
        ROUND(r.avg_refund_value, 2)                   AS avg_refund_value,
        COALESCE(r.product_mismatch_count, 0)          AS product_mismatch_count,
        ROUND(r.avg_days_to_return, 1)                 AS avg_days_to_return,
        (CURRENT_DATE - c.registration_date::date)     AS account_age_days
    FROM customers c
    LEFT JOIN customer_orders o USING (customer_id)
    LEFT JOIN customer_returns r USING (customer_id)
)
SELECT
    *,
    ROUND(product_mismatch_count::numeric
          / NULLIF(total_returns, 0) * 100, 1)         AS mismatch_share_pct,
    DENSE_RANK() OVER (ORDER BY return_rate DESC NULLS LAST) AS return_rate_rank,
    DENSE_RANK() OVER (ORDER BY total_refund_amount DESC)    AS refund_rank,
    CASE
        WHEN return_rate >= 0.5  AND product_mismatch_count >= 2 THEN 'REVIEW'
        WHEN return_rate >= 0.5                              THEN 'WATCH'
        ELSE 'NORMAL'
    END                                              AS behaviour_flag
FROM customer_features
WHERE delivered_orders >= 3          -- HAVING-style: require minimum activity
ORDER BY return_rate DESC NULLS LAST, total_refund_amount DESC
LIMIT 200;
