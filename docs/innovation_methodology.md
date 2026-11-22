# Stage 5 Innovation Engine Methodology

## Evidence contract

The engine reads the validated SQLite database through existing Stage 2 analytics and reuses Stage 4 anomaly detection. Counts, durations, shares, KPI differences, scores, shift IDs, and event IDs are deterministic observations. Every numerical evidence item records its analytical source.

Hypotheses, proposed mechanisms, and interventions are stored in separately typed fields. They are never represented as verified root causes or expected results. Every proposal requires further investigation and explicitly prohibits autonomous process changes.

`NO PRODUCTION SCHEDULE` remains `Planned - Not included in OEE`. It is evaluated as a scheduling-review opportunity and never relabeled as equipment failure.

## Opportunity discovery

The default backlog includes the eight largest unplanned stop reasons by total duration, one planned scheduling review, an adverse observed quality pattern, and an aggregate investigation of shifts flagged by both the robust baseline and Isolation Forest. Unplanned-reason evidence includes event frequency, duration, duration/event shares, duration distribution, dominant locations, and sample source event IDs.

The consensus anomaly item preserves the separate statistical and Isolation Forest counts. Consensus makes those shifts higher-priority investigation candidates but does not confirm failure.

## Hypothetical scenarios

For a selected downtime category with baseline minutes `M` and reduction percentage `r`, theoretical minutes saved are `M × r / 100`. Defaults are 5%, 10%, and 20%. Event mix and operating conditions are held constant only for arithmetic. Results are not predictions, causal estimates, OEE improvements, production forecasts, financial savings, or ROI.

## Ranking

The default score is the weighted sum of six 0–100 components:

| Component | Weight |
|---|---:|
| Observed magnitude | 0.20 |
| Frequency | 0.15 |
| Evidence strength | 0.15 |
| Potential operational impact | 0.15 |
| Data availability | 0.10 |
| Implementation certainty | 0.10 |
| Validation feasibility | 0.15 |

Weights must be nonnegative, contain every component, and are normalized to sum to one. The engine also reports implementation uncertainty separately because no implementation cost or verified effectiveness data exists. Sensitivity output compares balanced, impact-focused, and evidence-focused profiles.

Implementation certainty is calculated as 100 minus the documented uncertainty score; both are retained. The rank is a relative investigation priority within this generated backlog. It is not an expected-benefit, feasibility approval, or investment decision.

## Validation plans

Each plan contains the hypothesis, required data, source baseline, proposed intervention, evaluation metrics, comparison method, confounders, success-criteria procedure, and risks. Controlled, randomized, staggered, or matched concurrent comparisons are preferred. Uncontrolled before/after analysis remains observational and cannot establish causality.

Manufacturing, safety, quality, and operational owners must review and authorize any trial. This software performs no process or configuration modification.
