from __future__ import annotations

from pathlib import Path

from manufacturing_ai.ingestion import ingest_all
from manufacturing_ai.preprocessing import preprocess_all


def test_validation_duplicates_periods_and_overnight_time(synthetic_raw_dir: Path) -> None:
    processed = preprocess_all(ingest_all(synthetic_raw_dir))
    by_name = {item.source.spec.filename: item for item in processed}

    before_oee = by_name["OEEdataset.csv"]
    assert len(before_oee.valid) == 1
    assert len(before_oee.duplicate_rows) == 1
    assert "duplicate_record" in before_oee.rejected.iloc[0]["reasons"]
    assert before_oee.valid.iloc[0]["period"] == "before_lss"

    after_oee = by_name["OEEdataset_afterLSS.csv"]
    assert after_oee.valid.empty
    assert "oee_outside_0_1_scale" in after_oee.rejected.iloc[0]["reasons"]

    before_stop = by_name["DowntimeDataset.csv"].valid.iloc[0]
    assert before_stop["stop_start_at"] == "2025-01-15 23:55:00"
    assert before_stop["stop_end_at"] == "2025-01-16 00:05:00"

    after_stop = by_name["DowntimeDataset_afterLSS.csv"]
    assert after_stop.valid.empty
    assert "invalid_stop_duration_minutes" in after_stop.rejected.iloc[0]["reasons"]


def test_performance_above_one_is_preserved_when_other_metrics_are_valid(
    synthetic_raw_dir: Path,
) -> None:
    sources = ingest_all(synthetic_raw_dir)
    before = next(item for item in sources if item.spec.filename == "OEEdataset.csv")
    before.frame.loc[0, "Performance"] = "1.05"
    processed = preprocess_all([before])[0]
    assert processed.valid.iloc[0]["performance"] == 1.05

