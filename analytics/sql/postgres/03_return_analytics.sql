-- ============================================================================
-- 03 - Return Timing & Trend Analytics (PostgreSQL)
-- ----------------------------------------------------------------------------
-- Time-behaviour analysis (spec section 8): monthly trends, day-of-week,
-- time-to-return distributions. Uses DATE functions, window functions for
-- period-over-period deltas, and CASE WHEN bucketing.
-- ============================================================================

WITH returns_enriched AS (
    SELECT
        r.return_id,
        r.return_date::date                              AS return_date,
        o.delivery_date::date                            AS delivery_date,
        (r.return_date::date - o.delivery_date::date)    AS days_to_return,
        (r.ordered_product_id <> r.returned_product_id)  AS is_mismatch,
        p.category
    FROM returns r
    JOIN orders o  ON o.order_id = r.order_id
    JOIN products p ON p.product_id = r.ordered_product_id
    WHERE o.order_status = 'DELIVERED'
),
monthly AS (
    SELECT
        DATE_TRUNC('month', return_date)::date           AS month,
        COUNT(*)                                         AS returns_count,
        COUNT(*) FILTER (WHERE is_mismatch)              AS mismatch_returns,
        ROUND(AVG(days_to_return), 1)                    AS avg_days_to_return
    FROM returns_enriched
    GROUP BY 1
)
SELECT
    month,
    returns_count,
    mismatch_returns,
    ROUND(mismatch_returns::numeric / NULLIF(returns_count, 0) * 100, 1)
                                                     AS mismatch_pct,
    avg_days_to_return,
    returns_count - LAG(returns_count) OVER (ORDER BY month)          AS mom_change,
    ROUND((returns_count::numeric
           / NULLIF(LAG(returns_count) OVER (ORDER BY month), 0) - 1) * 100, 1)
                                                                     AS mom_change_pct
FROM monthly
ORDER BY month;

-- ---------------------------------------------------------------------------
-- Day-of-week and timing buckets:
-- ---------------------------------------------------------------------------
WITH returns_enriched AS (
    SELECT
        EXTRACT(DOW FROM r.return_date)                  AS day_of_week,
        (r.return_date::date - o.delivery_date::date)    AS days_to_return
    FROM returns r
    JOIN orders o ON o.order_id = r.order_id
)
SELECT
    CASE WHEN day_of_week = 0 THEN 'Sun' WHEN day_of_week = 1 THEN 'Mon'
         WHEN day_of_week = 2 THEN 'Tue' WHEN day_of_week = 3 THEN 'Wed'
         WHEN day_of_week = 4 THEN 'Thu' WHEN day_of_week = 5 THEN 'Fri'
         ELSE 'Sat' END                                        AS weekday,
    COUNT(*)                                                   AS returns_count,
    SUM(CASE WHEN days_to_return <= 2  THEN 1 ELSE 0 END)      AS within_2_days,
    SUM(CASE WHEN days_to_return BETWEEN 3 AND 7  THEN 1 ELSE 0 END) AS days_3_to_7,
    SUM(CASE WHEN days_to_return BETWEEN 8 AND 14 THEN 1 ELSE 0 END) AS days_8_to_14,
    SUM(CASE WHEN days_to_return > 14 THEN 1 ELSE 0 END)       AS over_14_days
FROM returns_enriched
GROUP BY day_of_week
ORDER BY day_of_week;
