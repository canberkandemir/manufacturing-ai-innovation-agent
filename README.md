# Manufacturing AI Innovation Agent

Stage 1 establishes a reproducible data foundation for the published heavy-clay production-line dataset. It ingests line-level OEE shift measurements and downtime events from before and after Lean Six Sigma (LSS), validates and normalizes them, writes SQLite tables, and produces a compact exploratory JSON report.

Only **Stage 1: Data Engineering & SQL** is implemented. There is no agentic AI, machine learning, recommendation engine, dashboard, or Stage 2 analysis in this repository.

## Architecture

```text
Zenodo API ---- size + MD5 manifest
        |
        v
download.py ---- atomic, checksum-verified data/raw CSVs
        |
        v
ingestion.py ---- header contract + SHA-256 provenance
        |
        v
preprocessing.py - types + dates/times + validation + duplicate audit
        |
        v
storage.py ------- normalized SQLite tables + rejected records
        |
        v
analysis.py ------ reports/eda_summary.json
```

The modules under `src/manufacturing_ai/` separate configuration, ingestion, preprocessing, storage, analysis, orchestration, and the CLI. Source CSVs are never rewritten. Generated data and real CSVs are excluded from Git.

## Requirements and installation

- Python 3.11 or newer
- pandas, NumPy, SQLite (included with Python), and pytest for development

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install '.[dev]'
```

Installation and dataset acquisition are separate explicit commands. The application never installs its own dependencies.

## Dataset preparation

Download and verify the four files from the [Zenodo record](https://zenodo.org/records/17855209):

```bash
manufacturing-download-data
```

Equivalent module invocation:

```bash
python -m manufacturing_ai.download --raw-dir data/raw
```

The downloader reads the live Zenodo API manifest, restricts acquisition to the four required filenames, downloads through temporary files, and verifies both byte size and the publisher's MD5 checksum before making a file visible. A valid local file is skipped. An existing invalid file is never overwritten; move or remove it explicitly and rerun the command.

Verified files are stored unchanged in `data/raw/`:

```text
data/raw/OEEdataset.csv
data/raw/OEEdataset_afterLSS.csv
data/raw/DowntimeDataset.csv
data/raw/DowntimeDataset_afterLSS.csv
```

The source publication describes OEE at the **whole production-line, per-shift** level. This project does not infer machine-level OEE. Each accepted row receives `before_lss` or `after_lss`, based on its explicit source-file contract.

## Run the pipeline

With default paths:

```bash
manufacturing-stage1
```

Equivalent module invocation:

```bash
python -m manufacturing_ai.cli
```

Custom paths:

```bash
manufacturing-stage1 \
  --raw-dir data/raw \
  --database data/processed/manufacturing.sqlite \
  --report reports/eda_summary.json
```

The command requires all four files and fails with an actionable error when a file or required column is absent. It creates the generated SQLite database only after all inputs have been read and preprocessed.

## Validation and preprocessing

- Required source columns use exact per-file contracts derived from the real CSVs, with case-insensitive whitespace-normalized matching.
- Entirely blank spreadsheet-padding rows and entirely blank unnamed trailing columns are counted and ignored without modifying the source files.
- Files are read as UTF-8 with BOM support, with a Greek Windows encoding fallback for operator comments.
- Published source dates use `MM-DD-YYYY`; ISO `YYYY-MM-DD`, `DD/MM/YYYY`, `DD-MM-YYYY`, and `MM/DD/YYYY` are also accepted explicitly.
- Stop timestamps support source-format `YYYY-MM-DD HH:MM`, seconds, and time-only `HH:MM[:SS]`; a time-only stop end earlier than its start is treated as crossing midnight.
- Numeric fields accept percent signs and decimal commas. Invalid values are not imputed.
- OEE, availability, and quality must be present within `[0,1]`. Performance must be nonnegative and may exceed 1 when the line runs above ideal speed; values are never silently rescaled.
- Negative durations, times, and quantities are rejected; good quantity cannot exceed total quantity.
- Exact business-record duplicates are identified, excluded after the first occurrence, and counted.
- Invalid and duplicate source rows are retained in `rejected_records` as source-row references, reasons, and unmodified JSON values.
- Optional categorical values and operator comments may remain missing.

## SQLite schema

- `source_files`: one provenance and quality-summary row per input file, including SHA-256 checksum and row counts.
- `oee_shift_records`: normalized line-level shift date, four OEE metrics, production time, stop time, and quantity measures.
- `downtime_events`: normalized event date, product, stop group/reason/type/location fields, operator comment, timestamps, and duration.
- `rejected_records`: audit trail of invalid or duplicate rows.

Foreign keys, checks, uniqueness constraints, and query indexes enforce basic integrity. The database stores dates as ISO text, which SQLite sorts chronologically.

## Exploratory output

`reports/eda_summary.json` contains source and normalized dimensions, accepted/rejected/duplicate counts, missing-value counts, date ranges by period, distributions for the four OEE measures, downtime group/reason/type counts, stop locations, and downtime duration statistics. It is generated from accepted database records; no analytical result is hard-coded.

## Tests

```bash
python -m pytest
```

Tests use temporary, clearly synthetic fixtures and cover the four-file contract, immutability of source files, header failures, missing-file failures, period labeling, numeric validation, duplicate handling, overnight timestamps, SQLite integrity, foreign keys, row counts, and report sections.

See [PROGRESS.md](PROGRESS.md) for status and limitations.

The verified real-data results are recorded in [reports/data_validation.md](reports/data_validation.md).

