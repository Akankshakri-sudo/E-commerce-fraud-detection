# Data Quality Report

Generated: 2026-09-21T19:35:04

| Table | Total | Duplicates | Invalid | Valid |
|---|---:|---:|---:|---:|
| customers | 50,080 | 80 | 0 | 50,000 |
| products | 10,500 | 0 | 0 | 10,500 |
| orders | 150,946 | 120 | 0 | 150,826 |
| order_items | 260,722 | 0 | 434 | 260,288 |
| returns | 25,129 | 0 | 100 | 25,029 |
| payments | 150,826 | 0 | 0 | 150,826 |
| inventory | 52,500 | 0 | 75 | 52,425 |

## Cleaning actions by table

### customers
Missing values: email (300)
- 80 duplicate rows on key ['customer_id'] dropped (kept first occurrence)

### products
Missing values: product_name (40)
- 15 products had non-positive price (invalid)

### orders
Missing values: delivery_date (18,026)
- 120 duplicate rows on key ['order_id'] dropped (kept first occurrence)

### order_items
- 40 rows had non-positive quantity (invalid)
- 394 rows quarantined: product_id not found in products (foreign-key violation)

### returns
- 20 rows quarantined: order_id not found in orders (foreign-key violation)
- 78 rows quarantined: ordered_product_id not found in products (foreign-key violation)
- 2 rows quarantined: returned_product_id not found in products (foreign-key violation)
- 5816 returns have refund exceeding the price paid (kept for investigation - soft anomaly, not removed)

### payments
- No actions required

### inventory
- 75 rows quarantined: product_id not found in products (foreign-key violation)
