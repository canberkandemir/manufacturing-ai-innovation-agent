"""Small, serializable exploratory summaries for Stage 1."""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Any

import pandas as pd


def _json_safe(value: Any) -> Any:
    if pd.isna(value):
        return None
    if hasattr(value, "item"):
        return value.item()
    return value


def _describe(frame: pd.DataFrame, columns: list[str]) -> dict[str, Any]:
    if frame.empty:
        return {}
    output: dict[str, Any] = {}
    for column in columns:
        stats = frame[column].describe(percentiles=[0.25, 0.5, 0.75]).to_dict()
        output[column] = {key: _json_safe(value) for key, value in stats.items()}
    return output


def create_eda_report(database_path: Path) -> dict[str, Any]:
    with closing(sqlite3.connect(database_path)) as connection:
        sources = pd.read_sql_query("SELECT * FROM source_files ORDER BY filename", connection)
        oee = pd.read_sql_query("SELECT * FROM oee_shift_records", connection)
        downtime = pd.read_sql_query("SELECT * FROM downtime_events", connection)
        rejected = pd.read_sql_query("SELECT * FROM rejected_records", connection)

    missing = {
        "oee_shift_records": {key: int(value) for key, value in oee.isna().sum().items()},
        "downtime_events": {key: int(value) for key, value in downtime.isna().sum().items()},
    }
    report = {
        "dataset_dimensions": {
            row["filename"]: {
                "source_rows": int(row["source_row_count"]),
                "ignored_blank_rows": int(row["ignored_blank_row_count"]),
                "accepted_rows": int(row["accepted_row_count"]),
                "rejected_rows": int(row["rejected_row_count"]),
                "duplicate_rows": int(row["duplicate_row_count"]),
            }
            for _, row in sources.iterrows()
        },
        "normalized_table_dimensions": {
            "oee_shift_records": [int(oee.shape[0]), int(oee.shape[1])],
            "downtime_events": [int(downtime.shape[0]), int(downtime.shape[1])],
            "rejected_records": [int(rejected.shape[0]), int(rejected.shape[1])],
        },
        "missing_values": missing,
        "date_ranges": {
            "oee_by_period": oee.groupby("period")["shift_date"].agg(["min", "max"]).to_dict("index") if not oee.empty else {},
            "downtime_by_period": downtime.groupby("period")["event_date"].agg(["min", "max"]).to_dict("index") if not downtime.empty else {},
        },
        "oee_distributions": _describe(oee, ["oee", "availability", "performance", "quality"]),
        "downtime_categories": downtime["stop_reason"].fillna("<missing>").value_counts().to_dict(),
        "downtime_groups": downtime["stop_group"].fillna("<missing>").value_counts().to_dict(),
        "stop_types": downtime["stop_type"].fillna("<missing>").value_counts().to_dict(),
        "stop_locations": downtime["stop_location"].fillna("<missing>").value_counts().to_dict(),
        "downtime_duration_statistics": _describe(downtime, ["stop_duration_minutes"]),
    }
    return report


def write_eda_report(database_path: Path, report_path: Path) -> dict[str, Any]:
    report = create_eda_report(database_path)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return report

