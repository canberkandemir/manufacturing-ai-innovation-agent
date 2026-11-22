"""Synthetic fixtures only; these are not manufacturing observations."""

from __future__ import annotations

from pathlib import Path
import sqlite3

import pytest

from manufacturing_ai.config import (
    DOWNTIME_AFTER_COLUMNS,
    DOWNTIME_COLUMNS,
    OEE_AFTER_COLUMNS,
    OEE_COLUMNS,
)
from manufacturing_ai.storage import SCHEMA


OEE_VALID = [
    "01-15-2025", "0.85", "0.90", "0.95", "0.99", "420", "20", "480",
    "1000", "600", "300", "990", "1000",
]
DOWNTIME_VALID = [
    "01-15-2025", "P-001", "Failure", "Jam", "Unplanned", "Extruder", "synthetic fixture",
    "2025-01-15 23:55", "2025-01-16 00:05", "10",
]


def _write_csv(path: Path, headers: tuple[str, ...], rows: list[list[str]]) -> None:
    import csv

    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(headers)
        writer.writerows(rows)


@pytest.fixture
def synthetic_raw_dir(tmp_path: Path) -> Path:
    raw = tmp_path / "raw"
    raw.mkdir()
    _write_csv(raw / "OEEdataset.csv", OEE_COLUMNS, [OEE_VALID, OEE_VALID])
    _write_csv(
        raw / "OEEdataset_afterLSS.csv",
        OEE_AFTER_COLUMNS,
        [["2025-02-01", "150", *OEE_VALID[2:]]],
    )
    _write_csv(raw / "DowntimeDataset.csv", DOWNTIME_COLUMNS, [DOWNTIME_VALID])
    _write_csv(
        raw / "DowntimeDataset_afterLSS.csv",
        DOWNTIME_AFTER_COLUMNS,
        [[*DOWNTIME_VALID[:-1], "not-a-number"]],
    )
    return raw


@pytest.fixture
def analytics_database(tmp_path: Path) -> Path:
    """Small controlled Stage 2 database; all records are synthetic."""
    path = tmp_path / "analytics.sqlite"
    connection = sqlite3.connect(path)
    try:
        connection.executescript(SCHEMA)
        sources = [
            (1, "oee_before.csv", "oee", "before_lss"),
            (2, "oee_after.csv", "oee", "after_lss"),
            (3, "down_before.csv", "downtime", "before_lss"),
            (4, "down_after.csv", "downtime", "after_lss"),
        ]
        connection.executemany(
            """INSERT INTO source_files
            (source_file_id, filename, record_type, period, checksum_sha256,
             source_row_count, ignored_blank_row_count, accepted_row_count,
             rejected_row_count, duplicate_row_count)
            VALUES (?, ?, ?, ?, 'synthetic', 0, 0, 0, 0, 0)""",
            sources,
        )
        oee_rows = [
            (1, 2, "before_lss", "2025-01-01", 0.5, 0.5, 1.0, 1.0, 80, 0, 100, 100, 60, 120, 80, 100),
            (1, 3, "before_lss", "2025-01-02", 0.7, 0.8, 0.9, 1.0, 240, 0, 300, 300, 120, 180, 90, 100),
            (2, 2, "after_lss", "2025-02-01", 0.792, 0.8, 1.1, 0.9, 180, 0, 200, 200, 60, 120, 95, 100),
        ]
        connection.executemany(
            """INSERT INTO oee_shift_records
            (source_file_id, source_row_number, period, shift_date, oee,
             availability, performance, quality, good_production_time_seconds,
             slow_production_time_seconds, planned_time_seconds,
             ideal_production_quantity, planned_stop_seconds,
             unplanned_stop_seconds, good_quantity, total_quantity)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            oee_rows,
        )
        downtime_rows = [
            (3, 2, "before_lss", "2025-01-01", "P1", "FAILURE", "JAM", "Unplanned", "A", None, "2025-01-01 08:00:00", "2025-01-01 08:10:00", 10),
            (3, 3, "before_lss", "2025-01-01", "P1", "OPERATIONAL", "CLEANING", "Planned - Included in OEE", "B", None, "2025-01-01 09:00:00", "2025-01-01 09:20:00", 20),
            (3, 4, "before_lss", "2025-01-02", "P2", "OPERATIONAL", "NO PRODUCTION SCHEDULE", "Planned - Not included in OEE", "B", None, "2025-01-02 10:00:00", "2025-01-02 10:30:00", 30),
            (4, 2, "after_lss", "2025-02-01", "P1", "FAILURE", "JAM", "Unplanned", "A", None, "2025-02-01 08:00:00", "2025-02-01 08:35:00", 35),
            (4, 3, "after_lss", "2025-02-01", "P1", "OPERATIONAL", "CLEANING", "Planned - Included in OEE", "A", None, "2025-02-01 09:00:00", "2025-02-01 09:08:00", 8),
        ]
        connection.executemany(
            """INSERT INTO downtime_events
            (source_file_id, source_row_number, period, event_date, product_code,
             stop_group, stop_reason, stop_type, stop_location, operator_comment,
             stop_start_at, stop_end_at, stop_duration_minutes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            downtime_rows,
        )
        connection.commit()
    finally:
        connection.close()
    return path

