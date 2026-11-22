"""Command-line interface for the Stage 1 pipeline."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .config import PipelinePaths
from .pipeline import run_pipeline


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run Stage 1 manufacturing data pipeline")
    parser.add_argument("--raw-dir", type=Path, default=Path("data/raw"))
    parser.add_argument(
        "--database", type=Path, default=Path("data/processed/manufacturing.sqlite")
    )
    parser.add_argument("--report", type=Path, default=Path("reports/eda_summary.json"))
    return parser


def main() -> None:
    args = build_parser().parse_args()
    result = run_pipeline(PipelinePaths(args.raw_dir, args.database, args.report))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
