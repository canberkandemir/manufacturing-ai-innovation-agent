"""Read-only end-to-end consistency verification across all six stages."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

from .agent_tools import ANALYTICS_TOOLS
from .dashboard import (
    artifact_status,
    dashboard_anomalies,
    dashboard_innovation,
    dashboard_overview,
    validate_dashboard_database,
)


def verify_end_to_end(
    database_path: Path,
    *,
    reports_dir: Path = Path("reports"),
    model_path: Path = Path("data/models/isolation_forest.joblib"),
) -> dict[str, Any]:
    database = validate_dashboard_database(database_path)
    overview = dashboard_overview(database_path)
    anomalies = dashboard_anomalies(database_path)
    innovation = dashboard_innovation(database_path)
    artifacts = artifact_status(
        database_path, reports_dir=reports_dir, model_path=model_path
    )
    consistency: dict[str, Any] = {
        "dashboard_shift_count_matches_database": (
            overview["kpi"]["oee_shift_count"] == database["oee_shift_records"]
        ),
        "anomaly_shift_count_matches_database": (
            len(anomalies["results"]) == database["oee_shift_records"]
        ),
        "agent_tool_count": len(ANALYTICS_TOOLS),
    }
    anomaly_path = reports_dir / "anomaly_results.csv"
    if anomaly_path.is_file():
        exported = pd.read_csv(anomaly_path)
        consistency["anomaly_report_matches_live"] = {
            "row_count": len(exported) == len(anomalies["results"]),
            "consensus_count": int(exported["consensus_anomaly"].sum())
            == anomalies["counts"]["consensus"],
        }
    ideas_path = reports_dir / "improvement_ideas.json"
    if ideas_path.is_file():
        exported_ideas = json.loads(ideas_path.read_text(encoding="utf-8"))
        consistency["innovation_report_matches_live"] = (
            exported_ideas["idea_count"] == len(innovation["ideas"])
        )
    checks = []
    for value in consistency.values():
        if isinstance(value, bool):
            checks.append(value)
        elif isinstance(value, dict):
            checks.extend(item for item in value.values() if isinstance(item, bool))
    return {
        "workflow": [
            "dataset acquisition",
            "SQLite",
            "analytics",
            "anomaly detection",
            "innovation engine",
            "Agent tools",
            "Streamlit application",
        ],
        "database": database,
        "analytics": {
            "reported_oee_mean": overview["kpi"]["shift_level_kpis"]["oee"]["mean"],
            "selected_shift_count": overview["kpi"]["oee_shift_count"],
        },
        "anomalies": anomalies["counts"],
        "innovation": {"idea_count": len(innovation["ideas"])},
        "artifacts": artifacts,
        "consistency": consistency,
        "all_available_consistency_checks_passed": all(checks),
    }
