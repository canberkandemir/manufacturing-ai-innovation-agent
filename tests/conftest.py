"""Synthetic fixtures only; these are not manufacturing observations."""

from __future__ import annotations

from pathlib import Path

import pytest

from manufacturing_ai.config import (
    DOWNTIME_AFTER_COLUMNS,
    DOWNTIME_COLUMNS,
    OEE_AFTER_COLUMNS,
    OEE_COLUMNS,
)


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

