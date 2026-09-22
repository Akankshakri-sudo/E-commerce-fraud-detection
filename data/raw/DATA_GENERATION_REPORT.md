# Data Generation Report

Generated: 2026-09-21 19:32 | RNG seed: 42

| Dataset | Rows |
|---|---|
| customers | 50,080 |
| products | 10,500 |
| orders | 150,946 |
| order_items | 260,722 |
| returns | 25,129 |
| payments | 150,826 |
| inventory | 52,500 |

- Delivered orders: 132,920
- Item-level return rate: 18.9% of delivered orders
- Product-mismatch returns: 2,210 (8.8% of returns)
- Seeded fraudulent returns (ground truth): 2,124 (8.5% of returns)
- Fraud-actor customers: 420 (60 super-frauds)
- Serial returners (abusive, honest): 1,800

## Deliberate data-quality defects (for ETL validation testing)

| Defect | Rows |
|---|---|
| Duplicate order rows | 120 |
| Duplicate customer rows | 80 |
| Missing emails | 300 |
| Negative quantities | 40 |
| Delivery date before order date | 60 |
| Returns with invalid product/order FK | 50 |
| Refund exceeding paid price | 25 |
| Invalid product prices | 15 |

> Note: return rate is intentionally on the higher side of real-world
> e-commerce (which ranges 8-30% by category) so the fraud analytics has
> enough positive cases to work with.