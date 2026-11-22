from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from pathlib import Path

from manufacturing_ai.config import PipelinePaths
from manufacturing_ai.pipeline import run_pipeline


def test_pipeline_database_integrity_and_report(
    synthetic_raw_dir: Path, tmp_path: Path
) -> None:
    database = tmp_path / "output" / "manufacturing.sqlite"
    report = tmp_path / "reports" / "eda.json"
    result = run_pipeline(PipelinePaths(synthetic_raw_dir, database, report))

    assert result["database"] == str(database)
    assert database.is_file()
    assert report.is_file()
    with closing(sqlite3.connect(database)) as connection:
        assert connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert connection.execute("PRAGMA foreign_key_check").fetchall() == []
        assert connection.execute("SELECT COUNT(*) FROM source_files").fetchone()[0] == 4
        assert connection.execute("SELECT COUNT(*) FROM oee_shift_records").fetchone()[0] == 1
        assert connection.execute("SELECT COUNT(*) FROM downtime_events").fetchone()[0] == 1
        assert connection.execute("SELECT COUNT(*) FROM rejected_records").fetchone()[0] == 3

    summary = json.loads(report.read_text(encoding="utf-8"))
    assert "oee_distributions" in summary
    assert "downtime_categories" in summary
    assert "stop_locations" in summary
    assert "downtime_duration_statistics" in summary

