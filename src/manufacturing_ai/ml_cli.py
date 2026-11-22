"""Command-line entry point for Stage 4 anomaly detection."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .ml_reporting import run_stage4_analysis


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run Stage 4 unsupervised anomaly detection")
    parser.add_argument("--database", type=Path, default=Path("data/processed/manufacturing.sqlite"))
    parser.add_argument("--output-dir", type=Path, default=Path("reports"))
    parser.add_argument("--model-dir", type=Path, default=Path("data/models"))
    parser.add_argument("--contamination", type=float, default=0.08)
    parser.add_argument("--mad-threshold", type=float, default=3.5)
    parser.add_argument("--random-seed", type=int, default=42)
    return parser


def main() -> None:
    args = build_parser().parse_args()
    result = run_stage4_analysis(
        args.database,
        args.output_dir,
        args.model_dir,
        contamination=args.contamination,
        mad_threshold=args.mad_threshold,
        random_seed=args.random_seed,
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
