"""Read source CSVs without mutating or rewriting them."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from .config import DATASETS, DatasetSpec


class IngestionError(ValueError):
    """Raised when source files do not satisfy the published contract."""


@dataclass
class IngestedDataset:
    spec: DatasetSpec
    path: Path
    checksum_sha256: str
    frame: pd.DataFrame
    ignored_blank_rows: int = 0


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _normalized_header(value: object) -> str:
    return " ".join(str(value).lstrip("\ufeff").strip().split()).casefold()


def _validate_and_restore_headers(
    frame: pd.DataFrame, expected: tuple[str, ...], filename: str
) -> pd.DataFrame:
    actual_lookup = {_normalized_header(column): column for column in frame.columns}
    expected_lookup = {_normalized_header(column): column for column in expected}
    missing = [name for key, name in expected_lookup.items() if key not in actual_lookup]
    unexpected = [
        str(name) for name in frame.columns if _normalized_header(name) not in expected_lookup
    ]
    if missing or unexpected:
        raise IngestionError(
            f"{filename}: column contract mismatch; missing={missing}, "
            f"unexpected={unexpected}, actual={list(frame.columns)}"
        )
    rename = {
        actual_lookup[key]: canonical for key, canonical in expected_lookup.items()
    }
    return frame.rename(columns=rename).loc[:, list(expected)]


def _drop_empty_trailing_columns(frame: pd.DataFrame) -> pd.DataFrame:
    """Ignore spreadsheet-export padding only when its headers and cells are blank."""
    removable = []
    for column in frame.columns:
        normalized = _normalized_header(column)
        unnamed = not normalized or normalized.startswith("unnamed:")
        values_blank = frame[column].astype("string").str.strip().eq("").all()
        if unnamed and values_blank:
            removable.append(column)
    return frame.drop(columns=removable)


def _drop_fully_blank_rows(frame: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    blank = frame.apply(lambda column: column.astype("string").str.strip().eq(""))
    blank_rows = blank.all(axis=1)
    return frame.loc[~blank_rows].copy(), int(blank_rows.sum())


def read_dataset(raw_dir: Path, spec: DatasetSpec) -> IngestedDataset:
    path = raw_dir / spec.filename
    if not path.is_file():
        raise FileNotFoundError(
            f"Required source file not found: {path}. Download it manually from "
            "https://zenodo.org/records/17855209"
        )
    try:
        frame = pd.read_csv(
            path,
            dtype=str,
            keep_default_na=False,
            na_filter=False,
            encoding="utf-8-sig",
        )
    except UnicodeDecodeError:
        frame = pd.read_csv(
            path,
            dtype=str,
            keep_default_na=False,
            na_filter=False,
            encoding="cp1253",
        )
    frame = _drop_empty_trailing_columns(frame)
    frame = _validate_and_restore_headers(frame, spec.expected_columns, spec.filename)
    frame, ignored_blank_rows = _drop_fully_blank_rows(frame)
    return IngestedDataset(spec, path, sha256_file(path), frame, ignored_blank_rows)


def ingest_all(raw_dir: Path) -> list[IngestedDataset]:
    """Require and read exactly the four Stage 1 source datasets."""
    return [read_dataset(raw_dir, spec) for spec in DATASETS]

