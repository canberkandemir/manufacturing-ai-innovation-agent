# Manufacturing Analytics Report

Generated from the validated Stage 1 SQLite database. Results describe observed line-level data and do not establish that Lean Six Sigma caused any change.

## Scope

- Before LSS: 62 OEE shifts and 635 downtime events.
- After LSS: 43 OEE shifts and 540 downtime events.
- Reported OEE is preserved. It is not overwritten with the availability × performance × quality product.
- All 11 shifts with performance above 1 are retained.

## Before/after KPI comparison

| Metric | Before LSS | After LSS | After − before | Relative change |
|---|---:|---:|---:|---:|
| Average reported OEE | 59.07% | 64.30% | 5.23% | 8.86% |
| Average availability | 64.37% | 69.73% | 5.36% | 8.33% |
| Average performance | 92.93% | 95.01% | 2.07% | 2.23% |
| Average quality | 98.35% | 97.05% | -1.30% | -1.32% |
| Total downtime | 10,387.800 | 8,710.000 | -1,677.800 | -16.15% |
| Downtime per shift | 167.545 | 202.558 | 35.013 | 20.90% |
| Downtime events per shift | 10.242 | 12.558 | 2.316 | 22.61% |
| Good quantity per shift | 31,070.694 | 30,224.698 | -845.996 | -2.72% |

Total downtime is not directly comparable without exposure normalization because the periods contain different shift counts. Downtime per shift and events per shift provide normalized descriptive comparisons.

## Downtime contributors

- The largest stop reason by duration is **NO PRODUCTION SCHEDULE**: 4,180.7 minutes across 57 events (21.89% of downtime duration).
- The largest stop location by duration is **EXTRUDER PRESS**: 5,482.6 minutes across 366 events (28.71% of downtime duration).
- Pareto percentages use total source-reported downtime minutes as the denominator.
- Planned downtime remains separated into source categories included in OEE and not included in OEE; neither is merged with unplanned downtime.

## OEE component validation

- 10 shifts differ from availability × performance × quality by more than the configured tolerance of 0.001.
- Maximum absolute component-product difference: 0.011815.
- These discrepancies remain visible in `oee_component_discrepancies.csv`; source-reported OEE is the KPI used in trend and comparison outputs.

## Potential operational focus areas

- Average reported OEE is higher after LSS, while downtime minutes per shift are 20.90% higher and events per shift are 22.61% higher. This combination warrants review of event mix and exposure; it is not evidence of a contradiction or a causal effect.
- Average quality is 1.32% lower and good quantity per shift is 2.72% lower after LSS. Product mix and operating conditions are not available to explain these observations.
- `NO PRODUCTION SCHEDULE` is the largest reason by duration, but it is classified as planned and not included in OEE. It may reflect the operating calendar rather than an equipment inefficiency.
- `EXTRUDER PRESS` contributes 28.71% of downtime duration and is a reasonable location for deeper root-cause review.

The ranked tables identify concentration, but this descriptive dataset alone does not establish root cause, controllability, statistical significance, or causal impact. Product mix, operating calendar, shift exposure, and other confounders are not controlled.

## Outputs

- `analytics_summary.json`: structured deterministic results for future tools.
- `tables/*.csv`: KPI, comparison, downtime, trend, and discrepancy tables.
- `plots/*.html`: reusable interactive Plotly visualizations.

## Limitations

1. OEE is line-level per shift; no machine-level OEE is inferred.
2. Periods have different shift counts and non-overlapping dates.
3. Comparisons are observational and are not causal estimates.
4. The source does not provide a complete common time-at-risk denominator for event frequency; frequency per OEE shift is used where normalized.
5. Source-reported downtime duration is retained rather than recalculated from timestamps.
6. Production quantity comparisons are descriptive and are not adjusted for product mix.
