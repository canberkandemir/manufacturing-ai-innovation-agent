"""Feature engineering for reproducible shift-level anomaly detection."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd

from .analytics import load_downtime_events, load_oee_records


CORE_FEATURES = (
    "oee",
    "availability",
    "performance",
    "quality",
    "good_production_time_seconds",
    "slow_production_time_seconds",
    "planned_time_seconds",
    "ideal_production_quantity",
    "planned_stop_seconds",
    "unplanned_stop_seconds",
    "good_quantity",
    "total_quantity",
)

DATE_ALIGNED_DOWNTIME_FEATURES = (
    "downtime_event_count",
    "total_downtime_minutes",
    "unplanned_downtime_minutes",
    "planned_included_downtime_minutes",
    "planned_excluded_downtime_minutes",
)

IDENTIFIER_COLUMNS = (
    "oee_shift_id",
    "period",
    "shift_date",
    "source_file_id",
    "source_row_number",
)


@dataclass
class ShiftFeatureDataset:
    identifiers: pd.DataFrame
    features: pd.DataFrame
    metadata: dict[str, Any]

    def __post_init__(self) -> None:
        if len(self.identifiers) != len(self.features):
            raise ValueError("Identifier and feature row counts must match")
        if not self.identifiers.index.equals(self.features.index):
            raise ValueError("Identifier and feature indexes must match")

    @property
    def feature_names(self) -> list[str]:
        return list(self.features.columns)


def _aggregate_downtime(frame: pd.DataFrame) -> pd.DataFrame:
    if frame.empty:
        return pd.DataFrame(
            columns=["period", "event_date", *DATE_ALIGNED_DOWNTIME_FEATURES]
        )
    working = frame.copy()
    working["unplanned_downtime_minutes"] = working["stop_duration_minutes"].where(
        working["stop_type"].eq("Unplanned"), 0.0
    )
    working["planned_included_downtime_minutes"] = working[
        "stop_duration_minutes"
    ].where(working["stop_type"].eq("Planned - Included in OEE"), 0.0)
    working["planned_excluded_downtime_minutes"] = working[
        "stop_duration_minutes"
    ].where(working["stop_type"].eq("Planned - Not included in OEE"), 0.0)
    return (
        working.groupby(["period", "event_date"], as_index=False)
        .agg(
            downtime_event_count=("downtime_event_id", "size"),
            total_downtime_minutes=("stop_duration_minutes", "sum"),
            unplanned_downtime_minutes=("unplanned_downtime_minutes", "sum"),
            planned_included_downtime_minutes=(
                "planned_included_downtime_minutes",
                "sum",
            ),
            planned_excluded_downtime_minutes=(
                "planned_excluded_downtime_minutes",
                "sum",
            ),
        )
        .sort_values(["period", "event_date"])
    )


def build_shift_features(
    database_path: Path,
    *,
    include_downtime: bool = False,
    period: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
) -> ShiftFeatureDataset:
    """Build validated numeric features without changing reported source values.

    Downtime is optional. When enabled, events are aggregated by period and calendar
    date, then joined only where the OEE table has exactly one record on that date.
    This is date-level alignment, not proof that an event belongs to a finer subshift.
    """
    oee = load_oee_records(
        database_path, period=period, start_date=start_date, end_date=end_date
    )
    if oee.empty:
        empty_identifiers = pd.DataFrame(columns=IDENTIFIER_COLUMNS)
        names = [*CORE_FEATURES]
        if include_downtime:
            names.extend(DATE_ALIGNED_DOWNTIME_FEATURES)
        return ShiftFeatureDataset(
            identifiers=empty_identifiers,
            features=pd.DataFrame(columns=names, dtype=float),
            metadata={
                "row_count": 0,
                "include_downtime": include_downtime,
                "feature_names": names,
                "downtime_alignment": None,
            },
        )

    duplicate_dates = int(oee.duplicated(["period", "shift_date"], keep=False).sum())
    if duplicate_dates:
        raise ValueError(
            "Cannot date-align features because OEE contains multiple records for a period/date"
        )

    working = oee.copy()
    alignment: dict[str, Any] | None = None
    if include_downtime:
        downtime = load_downtime_events(
            database_path, period=period, start_date=start_date, end_date=end_date
        )
        aggregated = _aggregate_downtime(downtime)
        working = working.merge(
            aggregated,
            how="left",
            left_on=["period", "shift_date"],
            right_on=["period", "event_date"],
            validate="one_to_one",
            indicator=True,
        )
        matched = int(working["_merge"].eq("both").sum())
        missing = int(working["_merge"].ne("both").sum())
        for column in DATE_ALIGNED_DOWNTIME_FEATURES:
            working[column] = pd.to_numeric(working[column], errors="coerce").fillna(0.0)
        oee_keys = set(zip(oee["period"], oee["shift_date"]))
        downtime_keys = set(zip(aggregated["period"], aggregated["event_date"]))
        alignment = {
            "method": "period_and_calendar_date",
            "oee_dates": len(oee_keys),
            "matched_oee_dates": matched,
            "oee_dates_without_events": missing,
            "downtime_only_dates_excluded": len(downtime_keys - oee_keys),
            "limitation": (
                "The source has one OEE record per date but no explicit shift start/end; "
                "the join cannot prove finer event-to-subshift membership."
            ),
        }
        working.drop(columns=["event_date", "_merge"], inplace=True)

    feature_names = list(CORE_FEATURES)
    if include_downtime:
        feature_names.extend(DATE_ALIGNED_DOWNTIME_FEATURES)
    features = working.loc[:, feature_names].apply(pd.to_numeric, errors="coerce")
    identifiers = working.loc[:, list(IDENTIFIER_COLUMNS)].copy()
    identifiers["shift_date"] = identifiers["shift_date"].astype(str)
    identifiers.reset_index(drop=True, inplace=True)
    features.reset_index(drop=True, inplace=True)
    return ShiftFeatureDataset(
        identifiers=identifiers,
        features=features,
        metadata={
            "row_count": int(len(features)),
            "include_downtime": include_downtime,
            "feature_names": feature_names,
            "missing_values": {
                column: int(count) for column, count in features.isna().sum().items()
            },
            "performance_above_one_count": int((features["performance"] > 1).sum()),
            "downtime_alignment": alignment,
        },
    )
