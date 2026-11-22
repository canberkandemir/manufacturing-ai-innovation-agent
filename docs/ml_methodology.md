# Stage 4 ML Methodology

## Scope and unit of analysis

The unit is one source-reported production-line OEE record per period and calendar date. It is not a machine-level record and the project does not infer machine health or failure labels.

The default feature set is reported OEE, availability, performance, quality, good and slow production time, planned time, ideal production quantity, planned and unplanned stop time, good quantity, and total quantity. Valid performance values above 1 are preserved. Features are intentionally traceable to normalized source columns; no target-derived supervised features are created.

Downtime events are excluded from the default model. The real database has one OEE record for each of 105 period/date keys and downtime on all those dates, plus two downtime-only dates. It has no explicit OEE shift start and end intervals. An optional sensitivity matrix aggregates event count and durations by period/date, but this does not prove finer event-to-shift association.

## Robust baseline

Each feature is centered on its median. The anomaly score is the maximum absolute robust deviation across features. Scale is MAD divided by 0.67448975; zero MAD falls back to IQR/1.349, then population standard deviation, then zero for a constant feature. Missing observations are scored at the reference median. A shift is flagged when its score is at least 3.5 by default.

This approach produces feature-level deviations and readable evidence. Correlated features mean it should not be interpreted as a formal multiple-testing procedure.

## Isolation Forest

The model pipeline uses median imputation, `RobustScaler`, and 300-tree scikit-learn `IsolationForest`. Default contamination is 0.08 and the random seed is 42. Model scores are exported as the negative decision function so larger values mean more anomalous. Predictions are also preserved as `1` or `-1`.

Preprocessing is fitted only on the selected training rows. An optional `train_end_date` fits the imputer, scaler, and model on dates at or before that cutoff while reusable inference scores the supplied feature matrix. Tests verify that altering future observations cannot change historical preprocessing statistics.

Artifacts are written atomically with joblib under `data/models/`, which is Git-ignored. Joblib uses pickle internally; only trusted locally generated artifacts should be loaded.

## Validation without labels

There are no verified anomaly/failure labels, so accuracy, precision, recall, F1, and ROC-AUC are inappropriate and are not reported. Diagnostics instead include method counts, Jaccard flag agreement, score-rank correlation, seed stability, contamination sensitivity, feature-selection sensitivity, and period-specific counts.

With 105 shifts, all results are exploratory. Before/after periods occur in different calendar windows, and neither anomaly flags nor feature deviations establish equipment failure, causal effects, or root cause.
