from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from pathlib import Path

import pandas as pd

from manufacturing_ai.analytics import (
    analyze_downtime,
    analyze_stop_locations,
    compare_lss_periods,
    get_kpi_summary,
    get_oee_component_discrepancies,
    get_production_trends,
)
from manufacturing_ai.analytics_report import run_stage2_analytics


def test_kpi_calculations_and_weighted_metrics(analytics_database: Path) -> None:
    summary = get_kpi_summary(analytics_database, period="before_lss")
    assert summary["oee_shift_count"] == 2
    assert summary["shift_level_kpis"]["oee"]["mean"] == 0.6
    assert summary["shift_level_kpis"]["oee"]["planned_time_weighted_mean"] == 0.65
    assert summary["production_quantities"]["quantity_weighted_quality"] == 0.85
    assert summary["production_quantities"]["good_quantity_shift_statistics"]["median"] == 85
    assert summary["downtime"]["event_count"] == 3
    assert summary["downtime"]["total_duration_minutes"] == 60
    assert summary["downtime"]["duration_minutes_per_shift"] == 30
    assert summary["downtime"]["events_per_shift"] == 1.5


def test_downtime_aggregation_pareto_and_source_stop_types(
    analytics_database: Path,
) -> None:
    locations = analyze_stop_locations(analytics_database)
    assert locations["records"][0]["stop_location"] == "A"
    assert locations["records"][0]["total_duration_minutes"] == 53
    assert locations["records"][-1]["cumulative_duration_percentage"] == 100

    stop_types = analyze_downtime(analytics_database, group_by="stop_type")
    categories = {row["stop_type"]: row for row in stop_types["records"]}
    assert categories["Unplanned"]["event_count"] == 2
    assert categories["Planned - Included in OEE"]["total_duration_minutes"] == 28
    assert categories["Planned - Not included in OEE"]["total_duration_minutes"] == 30


def test_filters_empty_data_and_zero_denominators(analytics_database: Path) -> None:
    empty = get_kpi_summary(
        analytics_database, start_date="2030-01-01", end_date="2030-12-31"
    )
    assert empty["oee_shift_count"] == 0
    assert empty["shift_level_kpis"]["oee"]["mean"] is None
    assert empty["downtime"]["duration_minutes_per_shift"] is None
    assert empty["production_quantities"]["quantity_weighted_quality"] is None

    with closing(sqlite3.connect(analytics_database)) as connection:
        connection.execute("UPDATE oee_shift_records SET good_quantity = 0, total_quantity = 0")
        connection.commit()
    zero_quantity = get_kpi_summary(analytics_database)
    assert zero_quantity["production_quantities"]["quantity_weighted_quality"] is None

    filtered = get_kpi_summary(analytics_database, stop_location="A")
    assert filtered["downtime"]["event_count"] == 3
    assert filtered["downtime"]["total_duration_minutes"] == 53


def test_lss_comparison_uses_normalized_metrics(analytics_database: Path) -> None:
    comparison = compare_lss_periods(analytics_database)
    rows = {row["metric"]: row for row in comparison["comparisons"]}
    assert rows["average_reported_oee"]["before_lss"] == 0.6
    assert rows["average_reported_oee"]["after_lss"] == 0.792
    assert rows["downtime_minutes_per_shift"]["before_lss"] == 30
    assert rows["total_downtime_minutes"]["before_lss"] == 60
    assert rows["total_downtime_minutes"]["after_lss"] == 43
    assert rows["downtime_minutes_per_shift"]["after_lss"] == 43
    assert rows["downtime_events_per_shift"]["before_lss"] == 1.5
    assert rows["downtime_events_per_shift"]["after_lss"] == 2


def test_performance_above_one_and_oee_discrepancies_remain_visible(
    analytics_database: Path,
) -> None:
    result = get_oee_component_discrepancies(analytics_database, tolerance=0.001)
    assert result["performance_above_one_count"] == 1
    assert result["exceeds_tolerance_count"] == 1
    after = next(row for row in result["records"] if row["period"] == "after_lss")
    assert after["reported_oee"] == 0.792
    assert after["performance"] == 1.1
    assert after["performance_above_one"] is True


def test_trends_and_json_outputs_match_independent_sql(
    analytics_database: Path, tmp_path: Path
) -> None:
    trends = get_production_trends(analytics_database)
    assert len(trends) == 3
    output = tmp_path / "reports"
    generated = run_stage2_analytics(analytics_database, output)
    summary = json.loads(Path(generated["summary"]).read_text(encoding="utf-8"))

    with closing(sqlite3.connect(analytics_database)) as connection:
        expected = pd.read_sql_query(
            "SELECT period, COUNT(*) shifts, AVG(oee) average_oee "
            "FROM oee_shift_records GROUP BY period ORDER BY period",
            connection,
        )
    actual = {
        period: (
            item["oee_shift_count"], item["shift_level_kpis"]["oee"]["mean"]
        )
        for period, item in summary["kpi_by_period"].items()
    }
    assert actual == {
        row.period: (int(row.shifts), float(row.average_oee))
        for row in expected.itertuples()
    }
    assert len(summary["plots"]) == 6
    assert all(Path(path).is_file() for path in summary["plots"].values())
    assert (output / "tables" / "kpi_by_period.csv").is_file()
    assert (output / "tables" / "planned_vs_unplanned_by_period.csv").is_file()
    assert (output / "analytics_report.md").is_file()
