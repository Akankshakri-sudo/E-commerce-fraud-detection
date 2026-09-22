# Model Evaluation Report

Trained: 2026-09-21 21:44

## Label provenance
Labels come from the synthetic data generator's seeded fraud-actor
behaviour (product-swap returns). They stand in for *confirmed
investigation outcomes* in production. They are never stored in the
platform database; the platform only shows engine-derived risk.

Dataset: 25,029 returns, fraud rate 8.45%
Split: stratified 70/15/15; robustness check uses a customer-group split.
Selection metric: PR-AUC on validation (imbalanced problem).

## Validation results
| Model | PR-AUC | ROC-AUC | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|
| logistic_regression | 0.994 | 0.999 | 0.997 | 0.968 | 0.982 |
| decision_tree | 0.994 | 0.997 | 0.994 | 0.987 | 0.991 |
| random_forest | 0.998 | 1.000 | 0.994 | 0.991 | 0.992 |

## Best model: `random_forest` (test set, threshold 0.60)

- PR-AUC **0.999**, ROC-AUC **1.000**
- Precision **1.000**, Recall **0.987**, F1 **0.994**
- Confusion matrix (rows = truth 0/1, cols = predicted 0/1):
  - TN=3437  FP=0
  - FN=4  TP=314

### Precision / Recall trade-off
Recall matters when a missed fraud is expensive (refunded money lost);
precision matters when investigation capacity is limited. The tuned
threshold maximises F1 on validation; operational teams can move the
threshold along the PR curve depending on investigator bandwidth.

### Customer-group split check (`random_forest`)
- PR-AUC 0.998, F1 0.988
- No customer appears in both train and test halves.

### Rule engine baseline (same test rows)
- Precision 0.787, Recall 0.997, F1 0.879
- The rule engine remains the transparent, auditable primary
  system; ML complements it where labelled outcomes exist.

### Feature importance (top 10)

| Feature | Importance |
|---|---:|
| `price_difference_pct` | 0.340 |
| `product_mismatch` | 0.339 |
| `prev_mismatch_count` | 0.123 |
| `prev_suspicious_count` | 0.094 |
| `customer_prev_return_count` | 0.029 |
| `customer_average_return_value` | 0.025 |
| `refund_amount` | 0.016 |
| `days_to_return` | 0.013 |
| `order_value` | 0.007 |
| `customer_return_rate` | 0.005 |