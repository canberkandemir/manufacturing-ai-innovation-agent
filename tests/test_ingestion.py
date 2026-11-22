from __future__ import annotations

from pathlib import Path

import pytest

from manufacturing_ai.config import DATASETS
from manufacturing_ai.ingestion import IngestionError, ingest_all, read_dataset


def test_ingests_all_four_files_and_preserves_source(synthetic_raw_dir: Path) -> None:
    before = (synthetic_raw_dir / "OEEdataset.csv").read_bytes()
    datasets = ingest_all(synthetic_raw_dir)
    assert len(datasets) == 4
    assert {dataset.spec.period for dataset in datasets} == {"before_lss", "after_lss"}
    assert all(len(dataset.checksum_sha256) == 64 for dataset in datasets)
    assert (synthetic_raw_dir / "OEEdataset.csv").read_bytes() == before


def test_rejects_unexpected_headers(synthetic_raw_dir: Path) -> None:
    path = synthetic_raw_dir / DATASETS[0].filename
    path.write_text("unexpected\nvalue\n", encoding="utf-8")
    with pytest.raises(IngestionError, match="column contract mismatch"):
        read_dataset(synthetic_raw_dir, DATASETS[0])


def test_missing_source_file_is_actionable(synthetic_raw_dir: Path) -> None:
    (synthetic_raw_dir / DATASETS[0].filename).unlink()
    with pytest.raises(FileNotFoundError, match="Download it manually"):
        ingest_all(synthetic_raw_dir)


def test_ignores_only_fully_blank_unnamed_export_columns(
    synthetic_raw_dir: Path,
) -> None:
    path = synthetic_raw_dir / "DowntimeDataset_afterLSS.csv"
    lines = path.read_text(encoding="utf-8").splitlines()
    path.write_text("\n".join(f"{line},," for line in lines) + "\n", encoding="utf-8")
    datasets = ingest_all(synthetic_raw_dir)
    after = next(item for item in datasets if item.spec.filename == path.name)
    assert tuple(after.frame.columns) == after.spec.expected_columns


def test_counts_and_ignores_fully_blank_source_rows(synthetic_raw_dir: Path) -> None:
    path = synthetic_raw_dir / "OEEdataset.csv"
    with path.open("a", encoding="utf-8") as handle:
        handle.write("," * 12 + "\n")
    dataset = read_dataset(synthetic_raw_dir, DATASETS[0])
    assert len(dataset.frame) == 2
    assert dataset.ignored_blank_rows == 1

