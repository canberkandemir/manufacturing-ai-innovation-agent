# Stage 4 Anomaly Detection Report

This report contains unsupervised signals for investigation. Flags are not confirmed failures, labels, or proven root causes.

## Configuration

- Shifts: 105
- Features: oee, availability, performance, quality, good_production_time_seconds, slow_production_time_seconds, planned_time_seconds, ideal_production_quantity, planned_stop_seconds, unplanned_stop_seconds, good_quantity, total_quantity
- Isolation Forest: 300 trees, contamination 0.080, seed 42
- Robust baseline threshold: 3.50 robust scale units
- Missing values: median imputation fitted only on the model training scope
- Scaling: RobustScaler fitted only on the model training scope

## Results

- Robust statistical flags: 28
- Isolation Forest flags: 9
- Consensus flags: 9
- Flagged by either method: 28
- Flag Jaccard agreement: 0.3214
- Score rank correlation: 0.8842

### By period

| Period | Shifts | Robust flags | Isolation Forest flags | Consensus | Either |
|---|---:|---:|---:|---:|---:|
| after_lss | 43 | 10 | 3 | 3 | 10 |
| before_lss | 62 | 18 | 6 | 6 | 18 |

## Most anomalous shifts

The table export contains scores, flags, feature values, and a structured deviation explanation for every shift; the ten highest-priority records are summarized here.

### 2026-03-11 (after_lss, shift ID 90)

- Reported OEE: 0.390794
- Robust score: 7.4209; flagged: True
- Isolation Forest score: 0.0852; flagged: True
- Consensus: True
- Observed deviations: performance=0.771449, 4.68 robust scale units below median; quality=0.894452, 7.42 robust scale units below median; slow_production_time_seconds=3580, 5.08 robust scale units above median

### 2025-10-15 (before_lss, shift ID 17)

- Reported OEE: 0.140800
- Robust score: 10.4546; flagged: True
- Isolation Forest score: 0.0798; flagged: True
- Consensus: True
- Observed deviations: oee=0.1408, 4.91 robust scale units below median; availability=0.1605, 4.35 robust scale units below median; planned_time_seconds=55800, 10.45 robust scale units above median

### 2026-04-03 (after_lss, shift ID 105)

- Reported OEE: 0.666695
- Robust score: 7.0286; flagged: True
- Isolation Forest score: 0.0767; flagged: True
- Consensus: True
- Observed deviations: performance=1.07959, 4.00 robust scale units above median; good_production_time_seconds=5510, 3.80 robust scale units below median; planned_time_seconds=9143, 7.03 robust scale units below median

### 2025-12-18 (before_lss, shift ID 62)

- Reported OEE: 0.461700
- Robust score: 7.6637; flagged: True
- Isolation Forest score: 0.0752; flagged: True
- Consensus: True
- Observed deviations: performance=0.7788, 4.47 robust scale units below median; good_production_time_seconds=3513, 4.42 robust scale units below median; planned_time_seconds=7448, 7.66 robust scale units below median

### 2025-10-22 (before_lss, shift ID 22)

- Reported OEE: 0.217700
- Robust score: 9.7977; flagged: True
- Isolation Forest score: 0.0498; flagged: True
- Consensus: True
- Observed deviations: oee=0.2177, 4.16 robust scale units below median; availability=0.2318, 3.76 robust scale units below median; planned_time_seconds=54047, 9.80 robust scale units above median

### 2025-10-27 (before_lss, shift ID 25)

- Reported OEE: 0.421700
- Robust score: 11.4214; flagged: True
- Isolation Forest score: 0.0391; flagged: True
- Consensus: True
- Observed deviations: planned_time_seconds=58380, 11.42 robust scale units above median

### 2025-10-20 (before_lss, shift ID 20)

- Reported OEE: 0.421300
- Robust score: 11.1369; flagged: True
- Isolation Forest score: 0.0271; flagged: True
- Consensus: True
- Observed deviations: planned_time_seconds=57621, 11.14 robust scale units above median

### 2026-03-31 (after_lss, shift ID 103)

- Reported OEE: 0.393658
- Robust score: 7.1597; flagged: True
- Isolation Forest score: 0.0076; flagged: True
- Consensus: True
- Observed deviations: planned_stop_seconds=16990, 7.16 robust scale units above median

### 2025-10-29 (before_lss, shift ID 26)

- Reported OEE: 0.278000
- Robust score: 10.0008; flagged: True
- Isolation Forest score: 0.0002; flagged: True
- Consensus: True
- Observed deviations: oee=0.278, 3.57 robust scale units below median; planned_time_seconds=54589, 10.00 robust scale units above median

### 2026-02-02 (after_lss, shift ID 64)

- Reported OEE: 0.687063
- Robust score: 7.0284; flagged: True
- Isolation Forest score: -0.0005; flagged: False
- Consensus: False
- Observed deviations: quality=0.899207, 7.03 robust scale units below median

## Unsupervised diagnostics

- Mean seed-to-seed flag Jaccard: 0.8000
- Mean seed-to-seed score rank correlation: 0.9914
- Core-vs-date-aligned-downtime flag Jaccard: 0.6364
- Date-aligned OEE dates matched to events: 105 of 105
- Downtime-only dates excluded: 2

Contamination sensitivity:

- 0.05: 6 Isolation Forest flags
- 0.08: 9 Isolation Forest flags
- 0.10: 11 Isolation Forest flags

## Limitations

- There are only 105 OEE shifts and no verified anomaly or failure labels.
- Accuracy, precision, recall, ROC-AUC, and causal claims are therefore not reported.
- The periods are non-overlapping and may differ for reasons not captured in the data.
- Core feature correlations can give several measures of the same operating pattern substantial influence.
- Downtime sensitivity uses calendar-date alignment only: The source has one OEE record per date but no explicit shift start/end; the join cannot prove finer event-to-subshift membership.
- Time-aware fitting is supported for inference, but a defensible temporal holdout performance estimate is not possible without labels and with this small dataset.
- Joblib model files use pickle internally and must be loaded only from trusted project output.
