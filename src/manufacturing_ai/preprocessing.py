"""Validate and normalize OEE and downtime records."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime
from typing import Iterable

import numpy as np
import pandas as pd

from .config import DOWNTIME_RENAME, OEE_RENAME
from .ingestion import IngestedDataset


DATE_FORMATS = (
    "%Y-%m-%d",
    "%m-%d-%Y",
    "%m/%d/%y",
    "%d/%m/%Y",
    "%d-%m-%Y",
    "%m/%d/%Y",
)
TIME_FORMATS = ("%H:%M:%S", "%H:%M")
TIMESTAMP_FORMATS = ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M")
OEE_METRICS = ("oee", "availability", "performance", "quality")
OEE_NUMERIC = (
    *OEE_METRICS,
    "good_production_time_seconds",
    "slow_production_time_seconds",
    "planned_time_seconds",
    "ideal_production_quantity",
    "planned_stop_seconds",
    "unplanned_stop_seconds",
    "good_quantity",
    "total_quantity",
)


@dataclass
class ProcessedDataset:
    source: IngestedDataset
    valid: pd.DataFrame
    rejected: pd.DataFrame
    duplicate_rows: pd.DataFrame
    warnings: list[str] = field(default_factory=list)


def _blank_to_na(series: pd.Series) -> pd.Series:
    stripped = series.astype("string").str.strip()
    return stripped.mask(stripped.eq(""), pd.NA)


def _parse_dates(series: pd.Series) -> pd.Series:
    source = _blank_to_na(series)
    parsed = pd.Series(pd.NaT, index=source.index, dtype="datetime64[ns]")
    for date_format in DATE_FORMATS:
        pending = parsed.isna() & source.notna()
        parsed.loc[pending] = pd.to_datetime(
            source.loc[pending], format=date_format, errors="coerce"
        )
    return parsed


def _parse_times(series: pd.Series) -> pd.Series:
    source = _blank_to_na(series)
    result = pd.Series(pd.NA, index=source.index, dtype="string")
    for time_format in TIME_FORMATS:
        pending = result.isna() & source.notna()
        parsed = pd.to_datetime(
            source.loc[pending], format=time_format, errors="coerce"
        )
        result.loc[pending & parsed.notna()] = parsed.loc[parsed.notna()].dt.strftime(
            "%H:%M:%S"
        )
    return result


def _numeric(series: pd.Series) -> pd.Series:
    cleaned = _blank_to_na(series).str.replace("%", "", regex=False)
    # Accept decimal commas only when no decimal point is present.
    decimal_comma = cleaned.str.contains(",", na=False) & ~cleaned.str.contains(
        ".", regex=False, na=False
    )
    cleaned.loc[decimal_comma] = cleaned.loc[decimal_comma].str.replace(",", ".")
    cleaned.loc[~decimal_comma] = cleaned.loc[~decimal_comma].str.replace(",", "")
    return pd.to_numeric(cleaned, errors="coerce")


def _reject_rows(
    frame: pd.DataFrame, reasons: dict[int, list[str]], source: IngestedDataset
) -> pd.DataFrame:
    records: list[dict[str, object]] = []
    for index, row_reasons in sorted(reasons.items()):
        records.append(
            {
                "source_file": source.spec.filename,
                "source_row_number": int(index) + 2,
                "record_type": source.spec.kind,
                "period": source.spec.period,
                "reasons": "; ".join(sorted(set(row_reasons))),
                "raw_record_json": json.dumps(
                    frame.loc[index].where(frame.loc[index].notna(), None).to_dict(),
                    ensure_ascii=False,
                    default=str,
                ),
            }
        )
    return pd.DataFrame.from_records(records)


def _add_reason(reasons: dict[int, list[str]], mask: pd.Series, reason: str) -> None:
    for index in mask[mask].index:
        reasons.setdefault(int(index), []).append(reason)


def _base_frame(source: IngestedDataset, rename: dict[str, str]) -> pd.DataFrame:
    frame = source.frame.rename(columns=rename).copy()
    frame.insert(0, "source_row_number", frame.index.to_numpy() + 2)
    frame.insert(0, "source_file", source.spec.filename)
    frame.insert(0, "period", source.spec.period)
    return frame


def preprocess_oee(source: IngestedDataset) -> ProcessedDataset:
    original = source.frame.copy()
    frame = _base_frame(source, OEE_RENAME)
    reasons: dict[int, list[str]] = {}
    frame["shift_date"] = _parse_dates(frame["shift_date"])
    _add_reason(reasons, frame["shift_date"].isna(), "missing_or_invalid_shift_date")

    for column in OEE_NUMERIC:
        source_values = _blank_to_na(frame[column])
        frame[column] = _numeric(frame[column])
        _add_reason(
            reasons,
            source_values.notna() & frame[column].isna(),
            f"invalid_numeric_{column}",
        )
        _add_reason(reasons, frame[column] < 0, f"negative_{column}")

    for metric in OEE_METRICS:
        _add_reason(reasons, frame[metric].isna(), f"missing_{metric}")
        if metric != "performance":
            _add_reason(reasons, frame[metric] > 1, f"{metric}_outside_0_1_scale")

    _add_reason(
        reasons,
        frame["good_quantity"].notna()
        & frame["total_quantity"].notna()
        & (frame["good_quantity"] > frame["total_quantity"]),
        "good_quantity_exceeds_total_quantity",
    )

    business_columns = list(OEE_RENAME.values())
    duplicate_mask = frame.duplicated(subset=business_columns, keep="first")
    duplicate_rows = frame.loc[duplicate_mask].copy()
    _add_reason(reasons, duplicate_mask, "duplicate_record")

    rejected = _reject_rows(original, reasons, source)
    valid = frame.loc[~frame.index.isin(reasons)].copy()
    valid["shift_date"] = valid["shift_date"].dt.strftime("%Y-%m-%d")
    return ProcessedDataset(source, valid, rejected, duplicate_rows)


def _combine_timestamp(date_value: object, time_value: object) -> pd.Timestamp:
    if pd.isna(date_value) or pd.isna(time_value):
        return pd.NaT
    return pd.Timestamp(f"{pd.Timestamp(date_value).date()} {time_value}")


def _parse_event_timestamps(series: pd.Series, event_dates: pd.Series) -> pd.Series:
    source = _blank_to_na(series)
    parsed = pd.Series(pd.NaT, index=source.index, dtype="datetime64[ns]")
    for timestamp_format in TIMESTAMP_FORMATS:
        pending = parsed.isna() & source.notna()
        parsed.loc[pending] = pd.to_datetime(
            source.loc[pending], format=timestamp_format, errors="coerce"
        )
    time_only = _parse_times(source)
    pending = parsed.isna() & time_only.notna()
    parsed.loc[pending] = [
        _combine_timestamp(date, time)
        for date, time in zip(event_dates.loc[pending], time_only.loc[pending])
    ]
    return parsed


def preprocess_downtime(source: IngestedDataset) -> ProcessedDataset:
    original = source.frame.copy()
    frame = _base_frame(source, DOWNTIME_RENAME)
    reasons: dict[int, list[str]] = {}
    event_dates = _parse_dates(frame["event_date"])
    start_timestamps = _parse_event_timestamps(frame["stop_start_time"], event_dates)
    end_timestamps = _parse_event_timestamps(frame["stop_end_time"], event_dates)
    durations_source = _blank_to_na(frame["stop_duration_minutes"])
    frame["stop_duration_minutes"] = _numeric(frame["stop_duration_minutes"])

    _add_reason(reasons, event_dates.isna(), "missing_or_invalid_event_date")
    _add_reason(reasons, start_timestamps.isna(), "missing_or_invalid_stop_start_time")
    _add_reason(reasons, end_timestamps.isna(), "missing_or_invalid_stop_end_time")
    _add_reason(
        reasons,
        durations_source.notna() & frame["stop_duration_minutes"].isna(),
        "invalid_stop_duration_minutes",
    )
    _add_reason(
        reasons, frame["stop_duration_minutes"] < 0, "negative_stop_duration_minutes"
    )

    frame["event_date"] = event_dates
    frame["stop_start_at"] = start_timestamps
    frame["stop_end_at"] = end_timestamps
    overnight = frame["stop_end_at"] < frame["stop_start_at"]
    frame.loc[overnight, "stop_end_at"] = (
        frame.loc[overnight, "stop_end_at"] + np.timedelta64(1, "D")
    )
    frame.drop(columns=["stop_start_time", "stop_end_time"], inplace=True)

    for column in ("product_code", "stop_group", "stop_reason", "stop_type", "stop_location", "operator_comment"):
        frame[column] = _blank_to_na(frame[column])

    business_columns = [
        "event_date",
        "product_code",
        "stop_group",
        "stop_reason",
        "stop_type",
        "stop_location",
        "operator_comment",
        "stop_start_at",
        "stop_end_at",
        "stop_duration_minutes",
    ]
    duplicate_mask = frame.duplicated(subset=business_columns, keep="first")
    duplicate_rows = frame.loc[duplicate_mask].copy()
    _add_reason(reasons, duplicate_mask, "duplicate_record")

    rejected = _reject_rows(original, reasons, source)
    valid = frame.loc[~frame.index.isin(reasons)].copy()
    valid["event_date"] = valid["event_date"].dt.strftime("%Y-%m-%d")
    for column in ("stop_start_at", "stop_end_at"):
        valid[column] = valid[column].dt.strftime("%Y-%m-%d %H:%M:%S")
    return ProcessedDataset(source, valid, rejected, duplicate_rows)


def preprocess_all(sources: Iterable[IngestedDataset]) -> list[ProcessedDataset]:
    return [
        preprocess_oee(source) if source.spec.kind == "oee" else preprocess_downtime(source)
        for source in sources
    ]
