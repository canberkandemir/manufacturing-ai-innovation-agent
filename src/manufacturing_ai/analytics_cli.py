"""Command-line entry point for deterministic Stage 2 analytics."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .analytics_report import run_stage2_analytics


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run Stage 2 manufacturing analytics")
    parser.add_argument(
        "--database", type=Path, default=Path("data/processed/manufacturing.sqlite")
    )
    parser.add_argument("--output-dir", type=Path, default=Path("reports"))
    return parser


def main() -> None:
    args = build_parser().parse_args()
    print(json.dumps(run_stage2_analytics(args.database, args.output_dir), indent=2))


if __name__ == "__main__":
    main()
