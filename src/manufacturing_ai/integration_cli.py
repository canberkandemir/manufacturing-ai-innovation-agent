"""CLI for read-only end-to-end workflow verification."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .integration import verify_end_to_end


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Verify all six project stages")
    parser.add_argument("--database", type=Path, default=Path("data/processed/manufacturing.sqlite"))
    parser.add_argument("--reports-dir", type=Path, default=Path("reports"))
    parser.add_argument("--model", type=Path, default=Path("data/models/isolation_forest.joblib"))
    return parser


def main() -> None:
    args = build_parser().parse_args()
    print(
        json.dumps(
            verify_end_to_end(
                args.database, reports_dir=args.reports_dir, model_path=args.model
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
