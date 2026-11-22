"""CLI for the offline deterministic Stage 5 Innovation Engine."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .innovation_reporting import run_stage5_innovation


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run Stage 5 evidence-based innovation analysis")
    parser.add_argument("--database", type=Path, default=Path("data/processed/manufacturing.sqlite"))
    parser.add_argument("--output-dir", type=Path, default=Path("reports"))
    return parser


def main() -> None:
    args = build_parser().parse_args()
    print(json.dumps(run_stage5_innovation(args.database, args.output_dir), indent=2))


if __name__ == "__main__":
    main()
