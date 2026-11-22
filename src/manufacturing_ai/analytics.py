"""Deterministic, read-only manufacturing analytics for Stage 2."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import date
from pathlib import Path
from typing import Any, Iterator, Literal

import numpy as np
import pandas as pd


Period = Literal["before_lss", "after_lss"]
DowntimeDimension = Literal["stop_group", "stop_reason", "stop_location", "stop_type"]
VALID_PERIODS = {"before_lss", "after_lss"}
VALID_DOWNTIME_DIMENSIONS = {"stop_group", "stop_reason", "stop_location", "stop_type"}

METRIC_DEFINITIONS: dict[str, dict[str, str]] = {
    "reported_oee": {
        "definition": "Arithmetic mean of source-reported line-level OEE across selected shifts.",
        "unit": "ratio",
        "denominator": "selected OEE shifts",
    },
    "availability": {
        "definition": "Arithmetic mean of source-reported line availability across selected shifts.",
        "unit": "ratio",
        "denominator": "selected OEE shifts",
    },
    "performance": {
        "definition": "Arithmetic mean of source-reported line performance; values above 1 are preserved.",
        "unit": "ratio",
        "denominator": "selected OEE shifts",
    },
    "quality": {
        "definition": "Arithmetic mean of source-reported line quality across selected shifts.",
        "unit": "ratio",
        "denominator": "selected OEE shifts",
    },
    "planned_time_weighted_kpi": {
        "definition": "Weighted arithmetic mean of a reported shift KPI using planned-time seconds as weights; it is not a recalculated OEE formula.",
        "unit": "ratio",
        "denominator": "sum of planned-time seconds for shifts with non-null KPI and positive weight",
    },
    "total_downtime": {
        "definition": "Sum of source-reported downtime-event durations.",
        "unit": "minutes",
        "denominator": "not applicable",
    },
    "downtime_frequency": {
        "definition": "Count of downtime events in the selected scope.",
        "unit": "events",
        "denominator": "not applicable",
    },
    "average_downtime_duration": {
        "definition": "Arithmetic mean of source-reported downtime-event durations.",
        "unit": "minutes per event",
        "denominator": "selected downtime events",
    },
    "downtime_per_shift": {
        "definition": "Total downtime-event minutes divided by selected OEE shift count for the same LSS period/date scope.",
        "unit": "minutes per shift",
        "denominator": "selected OEE shifts",
    },
    "quantity_weighted_quality": {
        "definition": "Sum of good quantity divided by sum of total quantity; distinct from average source-reported shift quality.",
        "unit": "ratio",
        "denominator": "sum of total quantity",
    },
}


def _python(value: Any) -> Any:
    if value is None or pd.isna(value):
        return None
    if isinstance(value, pd.Timestamp):
        return value.strftime("%Y-%m-%d")
    if isinstance(value, (np.integer, np.floating)):
        return value.item()
    return value


def _safe_divide(numerator: float | int, denominator: float | int) -> float | None:
    if denominator == 0:
        return None
    return float(numerator) / float(denominator)


def _validate_date(value: str | None, label: str) -> str | None:
    if value is None:
        return None
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError as exc:
        raise ValueError(f"{label} must use YYYY-MM-DD: {value!r}") from exc


def _validate_scope(period: str | None, start_date: str | None, end_date: str | None) -> None:
    if period is not None and period not in VALID_PERIODS:
        raise ValueError(f"period must be one of {sorted(VALID_PERIODS)}")
    start = _validate_date(start_date, "start_date")
    end = _validate_date(end_date, "end_date")
    if start and end and start > end:
        raise ValueError("start_date must not be later than end_date")


@contextmanager
def read_only_connection(database_path: Path) -> Iterator[sqlite3.Connection]:
    resolved = database_path.resolve()
    if not resolved.is_file():
        raise FileNotFoundError(f"Analytics database not found: {resolved}")
    connection = sqlite3.connect(f"file:{resolved}?mode=ro", uri=True)
    connection.execute("PRAGMA query_only = ON")
    try:
        yield connection
    finally:
        connection.close()


def _where_clause(
    date_column: str,
    *,
    period: str | None,
    start_date: str | None,
    end_date: str | None,
    dimensions: dict[str, str | None] | None = None,
) -> tuple[str, list[str]]:
    _validate_scope(period, start_date, end_date)
    clauses: list[str] = []
    parameters: list[str] = []
    if period:
        clauses.append("period = ?")
        parameters.append(period)
    if start_date:
        clauses.append(f"{date_column} >= ?")
        parameters.append(_validate_date(start_date, "start_date") or "")
    if end_date:
        clauses.append(f"{date_column} <= ?")
        parameters.append(_validate_date(end_date, "end_date") or "")
    for column, value in (dimensions or {}).items():
        if column not in {"stop_group", "stop_reason", "stop_location", "stop_type", "product_code"}:
            raise ValueError(f"Unsupported downtime filter: {column}")
        if value is not None:
            clauses.append(f"{column} = ?")
            parameters.append(value)
    return (" WHERE " + " AND ".join(clauses) if clauses else "", parameters)


def load_oee_records(
    database_path: Path,
    *,
    period: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
) -> pd.DataFrame:
    where, parameters = _where_clause(
        "shift_date", period=period, start_date=start_date, end_date=end_date
    )
    with read_only_connection(database_path) as connection:
        return pd.read_sql_query(
            "SELECT * FROM oee_shift_records" + where + " ORDER BY shift_date, oee_shift_id",
            connection,
            params=parameters,
        )


def load_downtime_events(
    database_path: Path,
    *,
    period: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    stop_group: str | None = None,
    stop_reason: str | None = None,
    stop_location: str | None = None,
    stop_type: str | None = None,
    product_code: str | None = None,
) -> pd.DataFrame:
    where, parameters = _where_clause(
        "event_date",
        period=period,
        start_date=start_date,
        end_date=end_date,
        dimensions={
            "stop_group": stop_group,
            "stop_reason": stop_reason,
            "stop_location": stop_location,
            "stop_type": stop_type,
            "product_code": product_code,
        },
    )
    with read_only_connection(database_path) as connection:
        return pd.read_sql_query(
            "SELECT * FROM downtime_events" + where + " ORDER BY event_date, downtime_event_id",
            connection,
            params=parameters,
        )


def _series_statistics(series: pd.Series) -> dict[str, float | int | None]:
    clean = pd.to_numeric(series, errors="coerce").dropna()
    if clean.empty:
        return {key: None if key != "count" else 0 for key in ("count", "mean", "median", "std", "min", "max")}
    return {
        "count": int(clean.count()),
        "mean": float(clean.mean()),
        "median": float(clean.median()),
        "std": float(clean.std(ddof=1)) if len(clean) > 1 else None,
        "min": float(clean.min()),
        "max": float(clean.max()),
    }


def _weighted_mean(values: pd.Series, weights: pd.Series) -> float | None:
    valid = values.notna() & weights.notna() & (weights > 0)
    if not valid.any():
        return None
    return float(np.average(values.loc[valid], weights=weights.loc[valid]))


def get_kpi_summary(
    database_path: Path,
    *,
    period: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    stop_group: str | None = None,
    stop_reason: str | None = None,
    stop_location: str | None = None,
    stop_type: str | None = None,
    product_code: str | None = None,
) -> dict[str, Any]:
    """Return shift KPIs, production totals, and event downtime for a scope."""
    oee = load_oee_records(
        database_path, period=period, start_date=start_date, end_date=end_date
    )
    downtime = load_downtime_events(
        database_path,
        period=period,
        start_date=start_date,
        end_date=end_date,
        stop_group=stop_group,
        stop_reason=stop_reason,
        stop_location=stop_location,
        stop_type=stop_type,
        product_code=product_code,
    )
    shift_count = int(len(oee))
    event_count = int(len(downtime))
    total_downtime = float(downtime["stop_duration_minutes"].sum()) if event_count else 0.0
    planned_weights = oee["planned_time_seconds"] if shift_count else pd.Series(dtype=float)
    shift_metrics: dict[str, Any] = {}
    for column in ("oee", "availability", "performance", "quality"):
        stats = _series_statistics(oee[column] if shift_count else pd.Series(dtype=float))
        stats["planned_time_weighted_mean"] = (
            _weighted_mean(oee[column], planned_weights) if shift_count else None
        )
        shift_metrics[column] = stats

    good_quantity = float(oee["good_quantity"].sum()) if shift_count else 0.0
    total_quantity = float(oee["total_quantity"].sum()) if shift_count else 0.0
    ideal_quantity = float(oee["ideal_production_quantity"].sum()) if shift_count else 0.0
    stop_type_rows: list[dict[str, Any]] = []
    if event_count:
        grouped = downtime.groupby("stop_type", dropna=False)["stop_duration_minutes"].agg(
            event_count="size", total_duration_minutes="sum", average_duration_minutes="mean"
        )
        for source_type, row in grouped.sort_values("total_duration_minutes", ascending=False).iterrows():
            stop_type_rows.append(
                {
                    "stop_type": _python(source_type),
                    "event_count": int(row["event_count"]),
                    "total_duration_minutes": float(row["total_duration_minutes"]),
                    "average_duration_minutes": float(row["average_duration_minutes"]),
                }
            )

    return {
        "scope": {
            "period": period,
            "start_date": start_date,
            "end_date": end_date,
            "downtime_dimensions": {
                key: value
                for key, value in {
                    "stop_group": stop_group,
                    "stop_reason": stop_reason,
                    "stop_location": stop_location,
                    "stop_type": stop_type,
                    "product_code": product_code,
                }.items()
                if value is not None
            },
        },
        "metric_definitions": METRIC_DEFINITIONS,
        "oee_shift_count": shift_count,
        "oee_date_range": {
            "min": None if oee.empty else str(oee["shift_date"].min()),
            "max": None if oee.empty else str(oee["shift_date"].max()),
        },
        "shift_level_kpis": shift_metrics,
        "performance_above_one_shift_count": int((oee["performance"] > 1).sum()) if shift_count else 0,
        "production_quantities": {
            "good_quantity_total": good_quantity,
            "total_quantity_total": total_quantity,
            "ideal_quantity_total": ideal_quantity,
            "good_quantity_per_shift": _safe_divide(good_quantity, shift_count),
            "total_quantity_per_shift": _safe_divide(total_quantity, shift_count),
            "quantity_weighted_quality": _safe_divide(good_quantity, total_quantity),
            "good_quantity_shift_statistics": _series_statistics(
                oee["good_quantity"] if shift_count else pd.Series(dtype=float)
            ),
            "total_quantity_shift_statistics": _series_statistics(
                oee["total_quantity"] if shift_count else pd.Series(dtype=float)
            ),
            "ideal_quantity_shift_statistics": _series_statistics(
                oee["ideal_production_quantity"] if shift_count else pd.Series(dtype=float)
            ),
        },
        "oee_shift_stop_totals": {
            "planned_stop_minutes": float(oee["planned_stop_seconds"].sum() / 60) if shift_count else 0.0,
            "unplanned_stop_minutes": float(oee["unplanned_stop_seconds"].sum() / 60) if shift_count else 0.0,
        },
        "downtime": {
            "event_count": event_count,
            "total_duration_minutes": total_downtime,
            "average_duration_minutes": _safe_divide(total_downtime, event_count),
            "median_duration_minutes": None if downtime.empty else float(downtime["stop_duration_minutes"].median()),
            "duration_minutes_per_shift": _safe_divide(total_downtime, shift_count),
            "events_per_shift": _safe_divide(event_count, shift_count),
            "by_source_stop_type": stop_type_rows,
        },
    }


def analyze_downtime(
    database_path: Path,
    *,
    group_by: DowntimeDimension = "stop_reason",
    period: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    stop_group: str | None = None,
    stop_reason: str | None = None,
    stop_location: str | None = None,
    stop_type: str | None = None,
    product_code: str | None = None,
    top_n: int | None = None,
) -> dict[str, Any]:
    if group_by not in VALID_DOWNTIME_DIMENSIONS:
        raise ValueError(f"group_by must be one of {sorted(VALID_DOWNTIME_DIMENSIONS)}")
    if top_n is not None and top_n < 1:
        raise ValueError("top_n must be at least 1")
    frame = load_downtime_events(
        database_path,
        period=period,
        start_date=start_date,
        end_date=end_date,
        stop_group=stop_group,
        stop_reason=stop_reason,
        stop_location=stop_location,
        stop_type=stop_type,
        product_code=product_code,
    )
    total_duration = float(frame["stop_duration_minutes"].sum()) if not frame.empty else 0.0
    records: list[dict[str, Any]] = []
    if not frame.empty:
        grouped = frame.groupby(group_by, dropna=False)["stop_duration_minutes"].agg(
            event_count="size",
            total_duration_minutes="sum",
            average_duration_minutes="mean",
            median_duration_minutes="median",
            maximum_duration_minutes="max",
        )
        grouped = grouped.sort_values(["total_duration_minutes", "event_count"], ascending=False)
        grouped["duration_percentage"] = (
            grouped["total_duration_minutes"] / total_duration * 100 if total_duration else 0.0
        )
        grouped["cumulative_duration_percentage"] = grouped["duration_percentage"].cumsum()
        if top_n is not None:
            grouped = grouped.head(top_n)
        for rank, (category, row) in enumerate(grouped.iterrows(), start=1):
            records.append(
                {
                    "rank": rank,
                    group_by: _python(category),
                    "event_count": int(row["event_count"]),
                    "total_duration_minutes": float(row["total_duration_minutes"]),
                    "average_duration_minutes": float(row["average_duration_minutes"]),
                    "median_duration_minutes": float(row["median_duration_minutes"]),
                    "maximum_duration_minutes": float(row["maximum_duration_minutes"]),
                    "duration_percentage": float(row["duration_percentage"]),
                    "cumulative_duration_percentage": float(row["cumulative_duration_percentage"]),
                }
            )
    return {
        "group_by": group_by,
        "scope": {"period": period, "start_date": start_date, "end_date": end_date},
        "total_event_count": int(len(frame)),
        "total_duration_minutes": total_duration,
        "records": records,
    }


def analyze_stop_locations(database_path: Path, **filters: Any) -> dict[str, Any]:
    return analyze_downtime(database_path, group_by="stop_location", **filters)


def get_oee_component_discrepancies(
    database_path: Path,
    *,
    tolerance: float = 0.001,
    period: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
) -> dict[str, Any]:
    if tolerance < 0:
        raise ValueError("tolerance must be nonnegative")
    frame = load_oee_records(
        database_path, period=period, start_date=start_date, end_date=end_date
    )
    records: list[dict[str, Any]] = []
    if not frame.empty:
        component_product = frame["availability"] * frame["performance"] * frame["quality"]
        absolute_difference = (frame["oee"] - component_product).abs()
        for index, row in frame.iterrows():
            records.append(
                {
                    "period": row["period"],
                    "shift_date": row["shift_date"],
                    "reported_oee": float(row["oee"]),
                    "component_product": float(component_product.loc[index]),
                    "absolute_difference": float(absolute_difference.loc[index]),
                    "exceeds_tolerance": bool(absolute_difference.loc[index] > tolerance),
                    "performance": float(row["performance"]),
                    "performance_above_one": bool(row["performance"] > 1),
                }
            )
    return {
        "tolerance": tolerance,
        "record_count": len(records),
        "exceeds_tolerance_count": sum(item["exceeds_tolerance"] for item in records),
        "performance_above_one_count": sum(item["performance_above_one"] for item in records),
        "maximum_absolute_difference": max(
            (item["absolute_difference"] for item in records), default=None
        ),
        "records": records,
    }


def compare_lss_periods(
    database_path: Path,
    *,
    start_date: str | None = None,
    end_date: str | None = None,
) -> dict[str, Any]:
    summaries = {
        period: get_kpi_summary(
            database_path, period=period, start_date=start_date, end_date=end_date
        )
        for period in ("before_lss", "after_lss")
    }

    def value(summary: dict[str, Any], path: tuple[str, ...]) -> float | int | None:
        current: Any = summary
        for key in path:
            current = current[key]
        return current

    metric_paths: dict[str, tuple[str, ...]] = {
        "average_reported_oee": ("shift_level_kpis", "oee", "mean"),
        "average_availability": ("shift_level_kpis", "availability", "mean"),
        "average_performance": ("shift_level_kpis", "performance", "mean"),
        "average_quality": ("shift_level_kpis", "quality", "mean"),
        "oee_shift_count": ("oee_shift_count",),
        "downtime_event_count": ("downtime", "event_count"),
        "total_downtime_minutes": ("downtime", "total_duration_minutes"),
        "average_downtime_duration_minutes": ("downtime", "average_duration_minutes"),
        "downtime_minutes_per_shift": ("downtime", "duration_minutes_per_shift"),
        "downtime_events_per_shift": ("downtime", "events_per_shift"),
        "good_quantity_total": ("production_quantities", "good_quantity_total"),
        "total_quantity_total": ("production_quantities", "total_quantity_total"),
        "good_quantity_per_shift": ("production_quantities", "good_quantity_per_shift"),
        "total_quantity_per_shift": ("production_quantities", "total_quantity_per_shift"),
        "quantity_weighted_quality": ("production_quantities", "quantity_weighted_quality"),
    }
    comparisons: list[dict[str, Any]] = []
    for metric, path in metric_paths.items():
        before = value(summaries["before_lss"], path)
        after = value(summaries["after_lss"], path)
        absolute = None if before is None or after is None else float(after) - float(before)
        relative = None if absolute is None or before == 0 else absolute / abs(float(before)) * 100
        comparisons.append(
            {
                "metric": metric,
                "before_lss": before,
                "after_lss": after,
                "absolute_difference": absolute,
                "relative_change_percent": relative,
            }
        )
    return {
        "methodology": "Observed after-LSS minus before-LSS differences; no causal effect is inferred.",
        "period_summaries": summaries,
        "comparisons": comparisons,
    }


def get_production_trends(
    database_path: Path,
    *,
    period: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
) -> list[dict[str, Any]]:
    frame = load_oee_records(
        database_path, period=period, start_date=start_date, end_date=end_date
    )
    columns = [
        "period", "shift_date", "oee", "availability", "performance", "quality",
        "good_quantity", "total_quantity", "ideal_production_quantity",
        "planned_stop_seconds", "unplanned_stop_seconds",
    ]
    return [
        {column: _python(row[column]) for column in columns}
        for _, row in frame.loc[:, columns].iterrows()
    ]
