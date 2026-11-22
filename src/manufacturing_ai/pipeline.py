"""Stage 1 orchestration."""

from __future__ import annotations

from .analysis import write_eda_report
from .config import PipelinePaths
from .ingestion import ingest_all
from .preprocessing import preprocess_all
from .storage import write_database


def run_pipeline(paths: PipelinePaths) -> dict[str, object]:
    ingested = ingest_all(paths.raw_dir)
    processed = preprocess_all(ingested)
    write_database(paths.database_path, processed)
    report = write_eda_report(paths.database_path, paths.report_path)
    return {
        "database": str(paths.database_path),
        "report": str(paths.report_path),
        "datasets": report["dataset_dimensions"],
    }

