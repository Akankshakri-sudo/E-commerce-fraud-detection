-- ============================================================================
-- 04 - Fraud Signal Analytics (PostgreSQL)
-- ----------------------------------------------------------------------------
-- Product-mismatch and price-difference analysis (spec sections 8, 12) plus
-- category/brand behaviour (section 8). Demonstrates correlated subqueries,
-- CTE chains, window functions and careful, non-accusatory metric naming.
-- ============================================================================

-- --- A. Mismatch cases with price-gap evidence ------------------------------
WITH mismatch_returns AS (
    SELECT
        r.return_id,
        r.order_id,
        r.customer_id,
        r.return_date::date,
        r.refund_amount,
        po.product_name  AS ordered_product,
        po.price         AS ordered_price,
        pr.product_name  AS returned_product,
        pr.price         AS returned_price,
        (po.price - pr.price)                          AS price_difference,
        ROUND((po.price - pr.price)::numeric
              / NULLIF(po.price, 0) * 100, 1)          AS price_difference_pct,
        po.category
    FROM returns r
    JOIN orders   o  ON o.order_id = r.order_id
    JOIN products po ON po.product_id = r.ordered_product_id
    JOIN products pr ON pr.product_id = r.returned_product_id
    WHERE r.ordered_product_id <> r.returned_product_id
)
SELECT
    return_id,
    order_id,
    customer_id,
    return_date,
    ordered_product,
    ROUND(ordered_price::numeric, 2)  AS ordered_price,
    returned_product,
    ROUND(returned_price::numeric, 2) AS returned_price,
    ROUND(price_difference::numeric, 2),
    price_difference_pct,
    category
FROM mismatch_returns
WHERE price_difference_pct >= 40     -- large negative value gap only
ORDER BY price_difference DESC
LIMIT 100;

-- --- B. Category-wise return behaviour (orders vs returns per category) -----
WITH category_orders AS (
    SELECT
        p.category,
        COUNT(DISTINCT o.order_id)      AS delivered_orders,
        COUNT(*)                        AS delivered_items
    FROM order_items oi
    JOIN orders o   ON o.order_id = oi.order_id
    JOIN products p ON p.product_id = oi.product_id
    WHERE o.order_status = 'DELIVERED'
    GROUP BY p.category
),
category_returns AS (
    SELECT
        po.category,
        COUNT(*)                                        AS returned_items,
        COUNT(*) FILTER (WHERE r.ordered_product_id <> r.returned_product_id)
                                                        AS mismatched_items,
        SUM(r.refund_amount)                            AS refund_amount,
        AVG(r.refund_amount)                            AS avg_refund
    FROM returns r
    JOIN products po ON po.product_id = r.ordered_product_id
    GROUP BY po.category
)
SELECT
    co.category,
    co.delivered_orders,
    COALESCE(cr.returned_items, 0)                      AS returned_items,
    ROUND(COALESCE(cr.returned_items, 0)::numeric
          / NULLIF(co.delivered_items, 0) * 100, 2)     AS item_return_rate_pct,
    COALESCE(cr.mismatched_items, 0)                    AS mismatched_items,
    ROUND(COALESCE(cr.mismatched_items, 0)::numeric
          / NULLIF(cr.returned_items, 0) * 100, 2)      AS mismatch_rate_pct,
    ROUND(COALESCE(cr.refund_amount, 0)::numeric, 2)    AS refund_amount,
    ROUND(COALESCE(cr.avg_refund, 0)::numeric, 2)       AS avg_refund_value
FROM category_orders co
LEFT JOIN category_returns cr USING (category)
ORDER BY item_return_rate_pct DESC;

-- --- C. Brand-level return patterns within each category (top 5 per category)
WITH brand_stats AS (
    SELECT
        p.category,
        p.brand,
        COUNT(*)                     AS returns_count,
        SUM(r.refund_amount)         AS refund_amount,
        COUNT(*) FILTER (WHERE r.ordered_product_id <> r.returned_product_id) AS mismatches
    FROM returns r
    JOIN products p ON p.product_id = r.ordered_product_id
    GROUP BY p.category, p.brand
),
ranked AS (
    SELECT
        *,
        ROW_NUMBER() OVER (PARTITION BY category ORDER BY returns_count DESC) AS rn
    FROM brand_stats
)
SELECT category, brand, returns_count, ROUND(refund_amount::numeric, 2) AS refund_amount, mismatches
FROM ranked
WHERE rn <= 5
ORDER BY category, returns_count DESC;

-- --- D. Geographic behaviour: return rate by region --------------------------
-- Interpretation guidance: a high return rate by region is a *pattern*, not
-- proof of fraud - it may reflect logistics quality, category mix or climate.
WITH region_orders AS (
    SELECT c.region,
           COUNT(*) FILTER (WHERE o.order_status = 'DELIVERED') AS delivered_orders
    FROM orders o JOIN customers c USING (customer_id)
    GROUP BY c.region
),
region_returns AS (
    SELECT c.region, COUNT(*) AS returns_count
    FROM returns r JOIN customers c USING (customer_id)
    GROUP BY c.region
)
SELECT
    ro.region,
    ro.delivered_orders,
    COALESCE(rr.returns_count, 0)                    AS returns_count,
    ROUND(COALESCE(rr.returns_count, 0)::numeric
          / NULLIF(ro.delivered_orders, 0) * 100, 2) AS return_rate_pct
FROM region_orders ro
LEFT JOIN region_returns rr USING (region)
ORDER BY return_rate_pct DESC;
