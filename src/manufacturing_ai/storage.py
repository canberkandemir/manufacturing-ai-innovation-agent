"""SQLite schema creation and transactional persistence."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Iterable

import pandas as pd

from .preprocessing import ProcessedDataset


SCHEMA = """
PRAGMA foreign_keys = ON;

CREATE TABLE source_files (
    source_file_id INTEGER PRIMARY KEY,
    filename TEXT NOT NULL UNIQUE,
    record_type TEXT NOT NULL CHECK (record_type IN ('oee', 'downtime')),
    period TEXT NOT NULL CHECK (period IN ('before_lss', 'after_lss')),
    checksum_sha256 TEXT NOT NULL,
    source_row_count INTEGER NOT NULL CHECK (source_row_count >= 0),
    ignored_blank_row_count INTEGER NOT NULL CHECK (ignored_blank_row_count >= 0),
    accepted_row_count INTEGER NOT NULL CHECK (accepted_row_count >= 0),
    rejected_row_count INTEGER NOT NULL CHECK (rejected_row_count >= 0),
    duplicate_row_count INTEGER NOT NULL CHECK (duplicate_row_count >= 0)
);

CREATE TABLE oee_shift_records (
    oee_shift_id INTEGER PRIMARY KEY,
    source_file_id INTEGER NOT NULL REFERENCES source_files(source_file_id),
    source_row_number INTEGER NOT NULL,
    period TEXT NOT NULL CHECK (period IN ('before_lss', 'after_lss')),
    shift_date TEXT NOT NULL,
    oee REAL NOT NULL CHECK (oee BETWEEN 0 AND 1),
    availability REAL NOT NULL CHECK (availability BETWEEN 0 AND 1),
    performance REAL NOT NULL CHECK (performance >= 0),
    quality REAL NOT NULL CHECK (quality BETWEEN 0 AND 1),
    good_production_time_seconds REAL CHECK (good_production_time_seconds >= 0),
    slow_production_time_seconds REAL CHECK (slow_production_time_seconds >= 0),
    planned_time_seconds REAL CHECK (planned_time_seconds >= 0),
    ideal_production_quantity REAL CHECK (ideal_production_quantity >= 0),
    planned_stop_seconds REAL CHECK (planned_stop_seconds >= 0),
    unplanned_stop_seconds REAL CHECK (unplanned_stop_seconds >= 0),
    good_quantity REAL CHECK (good_quantity >= 0),
    total_quantity REAL CHECK (total_quantity >= 0),
    UNIQUE (source_file_id, source_row_number)
);

CREATE TABLE downtime_events (
    downtime_event_id INTEGER PRIMARY KEY,
    source_file_id INTEGER NOT NULL REFERENCES source_files(source_file_id),
    source_row_number INTEGER NOT NULL,
    period TEXT NOT NULL CHECK (period IN ('before_lss', 'after_lss')),
    event_date TEXT NOT NULL,
    product_code TEXT,
    stop_group TEXT,
    stop_reason TEXT,
    stop_type TEXT,
    stop_location TEXT,
    operator_comment TEXT,
    stop_start_at TEXT NOT NULL,
    stop_end_at TEXT NOT NULL,
    stop_duration_minutes REAL CHECK (stop_duration_minutes >= 0),
    UNIQUE (source_file_id, source_row_number)
);

CREATE TABLE rejected_records (
    rejected_record_id INTEGER PRIMARY KEY,
    source_file_id INTEGER NOT NULL REFERENCES source_files(source_file_id),
    source_row_number INTEGER NOT NULL,
    record_type TEXT NOT NULL,
    period TEXT NOT NULL,
    reasons TEXT NOT NULL,
    raw_record_json TEXT NOT NULL
);

CREATE INDEX idx_oee_period_date ON oee_shift_records(period, shift_date);
CREATE INDEX idx_downtime_period_date ON downtime_events(period, event_date);
CREATE INDEX idx_downtime_reason ON downtime_events(stop_reason);
CREATE INDEX idx_downtime_location ON downtime_events(stop_location);
"""


def _python_value(value: object) -> object:
    return None if pd.isna(value) else value.item() if hasattr(value, "item") else value


def _records(frame: pd.DataFrame, columns: list[str]) -> list[tuple[object, ...]]:
    return [tuple(_python_value(value) for value in row) for row in frame[columns].itertuples(index=False, name=None)]


def write_database(path: Path, datasets: Iterable[ProcessedDataset]) -> None:
    """Replace the generated database atomically after all validation has completed."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    if temporary.exists():
        temporary.unlink()
    connection = sqlite3.connect(temporary)
    try:
        connection.executescript(SCHEMA)
        for dataset in datasets:
            source = dataset.source
            cursor = connection.execute(
                """INSERT INTO source_files
                (filename, record_type, period, checksum_sha256, source_row_count,
                 ignored_blank_row_count, accepted_row_count, rejected_row_count,
                 duplicate_row_count)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    source.spec.filename,
                    source.spec.kind,
                    source.spec.period,
                    source.checksum_sha256,
                    len(source.frame) + source.ignored_blank_rows,
                    source.ignored_blank_rows,
                    len(dataset.valid),
                    len(dataset.rejected),
                    len(dataset.duplicate_rows),
                ),
            )
            source_id = cursor.lastrowid
            if source.spec.kind == "oee":
                columns = [
                    "source_row_number", "period", "shift_date", "oee", "availability",
                    "performance", "quality", "good_production_time_seconds", "slow_production_time_seconds",
                    "planned_time_seconds", "ideal_production_quantity", "planned_stop_seconds",
                    "unplanned_stop_seconds", "good_quantity", "total_quantity",
                ]
                rows = [(source_id, *record) for record in _records(dataset.valid, columns)]
                connection.executemany(
                    f"INSERT INTO oee_shift_records (source_file_id, {', '.join(columns)}) VALUES ({', '.join(['?'] * 16)})",
                    rows,
                )
            else:
                columns = [
                    "source_row_number", "period", "event_date", "product_code", "stop_group",
                    "stop_reason", "stop_type", "stop_location", "operator_comment",
                    "stop_start_at", "stop_end_at", "stop_duration_minutes",
                ]
                rows = [(source_id, *record) for record in _records(dataset.valid, columns)]
                connection.executemany(
                    f"INSERT INTO downtime_events (source_file_id, {', '.join(columns)}) VALUES ({', '.join(['?'] * 13)})",
                    rows,
                )
            if not dataset.rejected.empty:
                columns = ["source_row_number", "record_type", "period", "reasons", "raw_record_json"]
                rows = [(source_id, *record) for record in _records(dataset.rejected, columns)]
                connection.executemany(
                    """INSERT INTO rejected_records
                    (source_file_id, source_row_number, record_type, period, reasons, raw_record_json)
                    VALUES (?, ?, ?, ?, ?, ?)""",
                    rows,
                )
        violations = connection.execute("PRAGMA foreign_key_check").fetchall()
        if violations:
            raise sqlite3.IntegrityError(f"Foreign key violations: {violations}")
        connection.commit()
        connection.close()
        temporary.replace(path)
    except Exception:
        connection.close()
        if temporary.exists():
            temporary.unlink()
        raise

