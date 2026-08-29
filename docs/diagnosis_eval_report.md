# Diagnosis Engine Evaluation Report

**Overall Accuracy:** 89.66%

## Per-Class Metrics

| Class | Precision | Recall | F1-Score | Support |
|---|---|---|---|---|
| bank_technical_decline | 1.00 | 0.90 | 0.95 | 10 |
| card_blocked | 0.00 | 0.00 | 0.00 | 1 |
| card_expired | 0.67 | 1.00 | 0.80 | 2 |
| insufficient_balance | 0.86 | 1.00 | 0.92 | 12 |
| network_timeout | 1.00 | 0.75 | 0.86 | 4 |

## Confusion Matrix

| True \ Pred | bank_technical_decline | card_blocked | card_expired | insufficient_balance | network_timeout |
|---|---|---|---|---|---|
| **bank_technical_decline** | 9 | 0 | 0 | 1 | 0 |
| **card_blocked** | 0 | 0 | 1 | 0 | 0 |
| **card_expired** | 0 | 0 | 2 | 0 | 0 |
| **insufficient_balance** | 0 | 0 | 0 | 12 | 0 |
| **network_timeout** | 0 | 0 | 0 | 1 | 3 |
