"""Generate deterministic Stage 2 JSON, CSV, Markdown, and Plotly outputs."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

from .analytics import (
    analyze_downtime,
    compare_lss_periods,
    get_kpi_summary,
    get_oee_component_discrepancies,
    get_production_trends,
)
from .visualization import generate_all_plots


def _comparison_lookup(comparison: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {item["metric"]: item for item in comparison["comparisons"]}


def _format_number(value: float | int | None, digits: int = 3) -> str:
    if value is None:
        return "n/a"
    if isinstance(value, int):
        return f"{value:,}"
    return f"{value:,.{digits}f}"


def _format_percent(value: float | None, digits: int = 2) -> str:
    return "n/a" if value is None else f"{value * 100:.{digits}f}%"


def _write_csv(path: Path, records: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(records).to_csv(path, index=False)


def _markdown_report(summary: dict[str, Any]) -> str:
    comparison = _comparison_lookup(summary["lss_comparison"])
    before = summary["kpi_by_period"]["before_lss"]
    after = summary["kpi_by_period"]["after_lss"]
    top_reason = summary["downtime_by_reason"]["records"][0]
    top_location = summary["downtime_by_location"]["records"][0]
    discrepancy = summary["oee_component_validation"]

    metric_rows = []
    for key, label, kind in (
        ("average_reported_oee", "Average reported OEE", "ratio"),
        ("average_availability", "Average availability", "ratio"),
        ("average_performance", "Average performance", "ratio"),
        ("average_quality", "Average quality", "ratio"),
        ("total_downtime_minutes", "Total downtime", "minutes"),
        ("downtime_minutes_per_shift", "Downtime per shift", "minutes"),
        ("downtime_events_per_shift", "Downtime events per shift", "number"),
        ("good_quantity_per_shift", "Good quantity per shift", "number"),
    ):
        row = comparison[key]
        formatter = _format_percent if kind == "ratio" else _format_number
        metric_rows.append(
            f"| {label} | {formatter(row['before_lss'])} | {formatter(row['after_lss'])} | "
            f"{formatter(row['absolute_difference'])} | {_format_number(row['relative_change_percent'], 2)}% |"
        )

    return f"""# Manufacturing Analytics Report

Generated from the validated Stage 1 SQLite database. Results describe observed line-level data and do not establish that Lean Six Sigma caused any change.

## Scope

- Before LSS: {before['oee_shift_count']} OEE shifts and {before['downtime']['event_count']} downtime events.
- After LSS: {after['oee_shift_count']} OEE shifts and {after['downtime']['event_count']} downtime events.
- Reported OEE is preserved. It is not overwritten with the availability × performance × quality product.
- All {discrepancy['performance_above_one_count']} shifts with performance above 1 are retained.

## Before/after KPI comparison

| Metric | Before LSS | After LSS | After − before | Relative change |
|---|---:|---:|---:|---:|
{chr(10).join(metric_rows)}

Total downtime is not directly comparable without exposure normalization because the periods contain different shift counts. Downtime per shift and events per shift provide normalized descriptive comparisons.

## Downtime contributors

- The largest stop reason by duration is **{top_reason['stop_reason']}**: {_format_number(top_reason['total_duration_minutes'], 1)} minutes across {top_reason['event_count']} events ({_format_number(top_reason['duration_percentage'], 2)}% of downtime duration).
- The largest stop location by duration is **{top_location['stop_location']}**: {_format_number(top_location['total_duration_minutes'], 1)} minutes across {top_location['event_count']} events ({_format_number(top_location['duration_percentage'], 2)}% of downtime duration).
- Pareto percentages use total source-reported downtime minutes as the denominator.
- Planned downtime remains separated into source categories included in OEE and not included in OEE; neither is merged with unplanned downtime.

## OEE component validation

- {discrepancy['exceeds_tolerance_count']} shifts differ from availability × performance × quality by more than the configured tolerance of {discrepancy['tolerance']}.
- Maximum absolute component-product difference: {_format_number(discrepancy['maximum_absolute_difference'], 6)}.
- These discrepancies remain visible in `oee_component_discrepancies.csv`; source-reported OEE is the KPI used in trend and comparison outputs.

## Potential operational focus areas

- Average reported OEE is higher after LSS, while downtime minutes per shift are {_format_number(comparison['downtime_minutes_per_shift']['relative_change_percent'], 2)}% higher and events per shift are {_format_number(comparison['downtime_events_per_shift']['relative_change_percent'], 2)}% higher. This combination warrants review of event mix and exposure; it is not evidence of a contradiction or a causal effect.
- Average quality is {_format_number(abs(comparison['average_quality']['relative_change_percent']), 2)}% lower and good quantity per shift is {_format_number(abs(comparison['good_quantity_per_shift']['relative_change_percent']), 2)}% lower after LSS. Product mix and operating conditions are not available to explain these observations.
- `NO PRODUCTION SCHEDULE` is the largest reason by duration, but it is classified as planned and not included in OEE. It may reflect the operating calendar rather than an equipment inefficiency.
- `EXTRUDER PRESS` contributes {_format_number(top_location['duration_percentage'], 2)}% of downtime duration and is a reasonable location for deeper root-cause review.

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
"""


def run_stage2_analytics(database_path: Path, output_dir: Path) -> dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    kpi_by_period = {
        period: get_kpi_summary(database_path, period=period)
        for period in ("before_lss", "after_lss")
    }
    downtime = {
        dimension: analyze_downtime(database_path, group_by=dimension)
        for dimension in ("stop_group", "stop_reason", "stop_location", "stop_type")
    }
    comparison = compare_lss_periods(database_path)
    planned_by_period = {
        period: analyze_downtime(database_path, group_by="stop_type", period=period)
        for period in ("before_lss", "after_lss")
    }
    discrepancies = get_oee_component_discrepancies(database_path)
    trends = get_production_trends(database_path)
    plots = generate_all_plots(database_path, output_dir / "plots")
    summary: dict[str, Any] = {
        "methodology": {
            "scope": "Validated line-level OEE shifts and downtime events from SQLite.",
            "causal_interpretation": "None; before/after differences are observational.",
            "oee_policy": "Use source-reported OEE; retain component-product discrepancies.",
        },
        "kpi_by_period": kpi_by_period,
        "lss_comparison": comparison,
        "downtime_by_group": downtime["stop_group"],
        "downtime_by_reason": downtime["stop_reason"],
        "downtime_by_location": downtime["stop_location"],
        "planned_vs_unplanned": downtime["stop_type"],
        "planned_vs_unplanned_by_period": planned_by_period,
        "oee_component_validation": discrepancies,
        "production_trends": trends,
        "plots": plots,
    }
    (output_dir / "analytics_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    tables = output_dir / "tables"
    _write_csv(tables / "lss_comparison.csv", comparison["comparisons"])
    _write_csv(tables / "downtime_by_stop_group.csv", downtime["stop_group"]["records"])
    _write_csv(tables / "downtime_by_stop_reason.csv", downtime["stop_reason"]["records"])
    _write_csv(tables / "downtime_by_stop_location.csv", downtime["stop_location"]["records"])
    _write_csv(tables / "planned_vs_unplanned.csv", downtime["stop_type"]["records"])
    planned_period_rows = []
    for period, analysis in planned_by_period.items():
        for row in analysis["records"]:
            planned_period_rows.append({"period": period, **row})
    _write_csv(tables / "planned_vs_unplanned_by_period.csv", planned_period_rows)
    _write_csv(tables / "oee_component_discrepancies.csv", discrepancies["records"])
    _write_csv(tables / "production_trends.csv", trends)
    kpi_rows = []
    for period, item in kpi_by_period.items():
        kpi_rows.append(
            {
                "period": period,
                "shift_count": item["oee_shift_count"],
                "average_reported_oee": item["shift_level_kpis"]["oee"]["mean"],
                "average_availability": item["shift_level_kpis"]["availability"]["mean"],
                "average_performance": item["shift_level_kpis"]["performance"]["mean"],
                "average_quality": item["shift_level_kpis"]["quality"]["mean"],
                "downtime_event_count": item["downtime"]["event_count"],
                "total_downtime_minutes": item["downtime"]["total_duration_minutes"],
                "downtime_minutes_per_shift": item["downtime"]["duration_minutes_per_shift"],
                "events_per_shift": item["downtime"]["events_per_shift"],
                "good_quantity_per_shift": item["production_quantities"]["good_quantity_per_shift"],
                "total_quantity_per_shift": item["production_quantities"]["total_quantity_per_shift"],
            }
        )
    _write_csv(tables / "kpi_by_period.csv", kpi_rows)
    (output_dir / "analytics_report.md").write_text(
        _markdown_report(summary), encoding="utf-8"
    )
    return {
        "summary": str(output_dir / "analytics_summary.json"),
        "report": str(output_dir / "analytics_report.md"),
        "table_count": 9,
        "plots": plots,
    }
