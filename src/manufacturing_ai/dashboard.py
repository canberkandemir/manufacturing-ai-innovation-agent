"""Read-only integration facade for the Stage 6 Streamlit application."""

from __future__ import annotations

import asyncio
import os
import sqlite3
from pathlib import Path
from typing import Any

import pandas as pd

from .agent_core import ManufacturingAgentService
from .analytics import (
    analyze_downtime,
    compare_lss_periods,
    get_kpi_summary,
    load_downtime_events,
    load_oee_records,
)
from .innovation import (
    calculate_downtime_scenarios,
    generate_improvement_ideas,
    rank_improvement_ideas,
    validation_plan_for_idea,
)
from .ml_analysis import run_anomaly_detection


REQUIRED_TABLES = {
    "source_files",
    "oee_shift_records",
    "downtime_events",
    "rejected_records",
}


class DashboardDataError(RuntimeError):
    """Actionable application data/configuration failure."""


def validate_dashboard_database(database_path: Path) -> dict[str, Any]:
    resolved = database_path.resolve()
    if not resolved.is_file():
        raise DashboardDataError(
            f"SQLite database not found at {resolved}. Run manufacturing-download-data and manufacturing-stage1."
        )
    connection = sqlite3.connect(f"file:{resolved}?mode=ro", uri=True)
    connection.execute("PRAGMA query_only = ON")
    try:
        integrity = connection.execute("PRAGMA integrity_check").fetchone()[0]
        tables = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            ).fetchall()
        }
        missing = REQUIRED_TABLES - tables
        if integrity != "ok":
            raise DashboardDataError(f"SQLite integrity check failed: {integrity}")
        if missing:
            raise DashboardDataError(
                f"SQLite database is missing required tables: {sorted(missing)}. Rerun manufacturing-stage1."
            )
        counts = {
            "oee_shift_records": int(
                connection.execute("SELECT COUNT(*) FROM oee_shift_records").fetchone()[0]
            ),
            "downtime_events": int(
                connection.execute("SELECT COUNT(*) FROM downtime_events").fetchone()[0]
            ),
        }
    finally:
        connection.close()
    if not counts["oee_shift_records"]:
        raise DashboardDataError("The database contains no OEE shift records. Rerun Stage 1 with valid source files.")
    return {"database_path": str(resolved), "integrity": integrity, **counts}


def date_bounds(database_path: Path) -> tuple[str, str]:
    frame = load_oee_records(database_path)
    if frame.empty:
        raise DashboardDataError("No OEE shifts are available for dashboard date filters.")
    return str(frame["shift_date"].min()), str(frame["shift_date"].max())


def dashboard_overview(
    database_path: Path,
    *,
    period: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
) -> dict[str, Any]:
    kpi = get_kpi_summary(
        database_path, period=period, start_date=start_date, end_date=end_date
    )
    trends = load_oee_records(
        database_path, period=period, start_date=start_date, end_date=end_date
    )
    return {
        "kpi": kpi,
        "comparison": compare_lss_periods(
            database_path, start_date=start_date, end_date=end_date
        ),
        "trends": trends,
        "downtime_reasons": analyze_downtime(
            database_path,
            group_by="stop_reason",
            period=period,
            start_date=start_date,
            end_date=end_date,
            top_n=10,
        ),
        "stop_locations": analyze_downtime(
            database_path,
            group_by="stop_location",
            period=period,
            start_date=start_date,
            end_date=end_date,
            top_n=10,
        ),
        "source_attribution": "Validated source-reported line-level OEE shifts and downtime events in SQLite.",
    }


def dashboard_production(
    database_path: Path,
    *,
    period: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    stop_type: str | None = None,
    stop_reason: str | None = None,
    stop_location: str | None = None,
) -> dict[str, Any]:
    kpi = get_kpi_summary(
        database_path,
        period=period,
        start_date=start_date,
        end_date=end_date,
        stop_type=stop_type,
        stop_reason=stop_reason,
        stop_location=stop_location,
    )
    downtime = load_downtime_events(
        database_path,
        period=period,
        start_date=start_date,
        end_date=end_date,
        stop_type=stop_type,
        stop_reason=stop_reason,
        stop_location=stop_location,
    )
    return {
        "kpi": kpi,
        "downtime_events": downtime,
        "by_reason": analyze_downtime(
            database_path,
            group_by="stop_reason",
            period=period,
            start_date=start_date,
            end_date=end_date,
            stop_type=stop_type,
            stop_reason=stop_reason,
            stop_location=stop_location,
        ),
        "by_location": analyze_downtime(
            database_path,
            group_by="stop_location",
            period=period,
            start_date=start_date,
            end_date=end_date,
            stop_type=stop_type,
            stop_reason=stop_reason,
            stop_location=stop_location,
        ),
    }


def dashboard_anomalies(database_path: Path) -> dict[str, Any]:
    dataset, baseline, bundle, results = run_anomaly_detection(database_path)
    return {
        "results": results,
        "feature_names": dataset.feature_names,
        "baseline": baseline,
        "model": {
            "contamination": bundle.contamination,
            "random_seed": bundle.random_seed,
            "training_row_count": bundle.training_row_count,
        },
        "counts": {
            "statistical": int(results["statistical_anomaly"].sum()),
            "isolation_forest": int(results["isolation_forest_anomaly"].sum()),
            "consensus": int(results["consensus_anomaly"].sum()),
            "either": int(results["any_method_anomaly"].sum()),
        },
    }


def dashboard_innovation(database_path: Path) -> dict[str, Any]:
    ranked = rank_improvement_ideas(generate_improvement_ideas(database_path))
    return {
        "ideas": ranked,
        "validation_plans": {
            item["idea_id"]: validation_plan_for_idea(item) for item in ranked
        },
    }


def custom_idea_scenario(
    database_path: Path, idea: dict[str, Any], reduction_percent: float
) -> dict[str, Any] | None:
    scenario = idea.get("scenario_analysis")
    if not scenario:
        return None
    return calculate_downtime_scenarios(
        database_path,
        stop_reason=scenario["stop_reason"],
        stop_type=scenario["stop_type"],
        reduction_percents=(float(reduction_percent),),
    )


def artifact_status(
    database_path: Path,
    *,
    reports_dir: Path = Path("reports"),
    model_path: Path = Path("data/models/isolation_forest.joblib"),
) -> dict[str, Any]:
    database_mtime = database_path.stat().st_mtime if database_path.is_file() else None
    report_names = (
        "analytics_summary.json",
        "anomaly_results.csv",
        "improvement_ideas.json",
    )
    reports = {}
    for name in report_names:
        path = reports_dir / name
        reports[name] = {
            "exists": path.is_file(),
            "stale": bool(
                path.is_file()
                and database_mtime is not None
                and path.stat().st_mtime < database_mtime
            ),
        }
    return {
        "reports": reports,
        "model_artifact_exists": model_path.is_file(),
        "api_key_available": bool(os.environ.get("OPENAI_API_KEY", "").strip()),
    }


def run_agent_question(
    service: ManufacturingAgentService, question: str
) -> dict[str, Any]:
    """Synchronous boundary for Streamlit and easy mocked testing."""
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        result = asyncio.run(service.ask(question))
    else:
        raise RuntimeError("Agent execution cannot start inside an existing async event loop")
    return result.model_dump(mode="json")


def category_options(database_path: Path) -> dict[str, list[str]]:
    frame = load_downtime_events(database_path)
    return {
        column: sorted(frame[column].dropna().astype(str).unique().tolist())
        for column in ("stop_type", "stop_reason", "stop_location")
    }
