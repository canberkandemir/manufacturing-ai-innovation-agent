# Manufacturing AI Innovation Agent

Stages 1 and 2 provide a reproducible data and deterministic analytics foundation for the published heavy-clay production-line dataset. The project ingests line-level OEE shift measurements and downtime events from before and after Lean Six Sigma (LSS), validates and normalizes them, writes SQLite tables, calculates manufacturing KPIs, and generates reusable reports and Plotly visualizations.

Implemented scope:

- **Stage 1: Data Engineering & SQL**
- **Stage 2: Manufacturing Data Analytics**

There is no agentic AI, machine learning, recommendation engine, or dashboard in this repository.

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
        |
        v
analytics.py ----- read-only KPI, downtime, Pareto, and LSS comparison tools
        |
        +--> analytics_report.py -- JSON, CSV, and Markdown
        |
        +--> visualization.py ---- Plotly HTML reports
```

The modules under `src/manufacturing_ai/` separate configuration, ingestion, preprocessing, storage, analysis, orchestration, and the CLI. Source CSVs are never rewritten. Generated data and real CSVs are excluded from Git.

## Requirements and installation

- Python 3.11 or newer
- pandas, NumPy, Plotly, SQLite (included with Python), and pytest for development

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

## Run Stage 2 analytics

After generating the Stage 1 database:

```bash
manufacturing-stage2
```

Equivalent module invocation with explicit paths:

```bash
python -m manufacturing_ai.analytics_cli \
  --database data/processed/manufacturing.sqlite \
  --output-dir reports
```

Stage 1 commands remain unchanged. Stage 2 opens SQLite in read-only/query-only mode and does not alter source or normalized records.

## Analytics API

The deterministic functions in `manufacturing_ai.analytics` are independent of any LLM or user interface:

- `get_kpi_summary()`: shift KPI distributions, planned-time-weighted means, quantities, source stop totals, downtime frequency, duration, and normalization per shift.
- `analyze_downtime()`: duration/frequency aggregation and Pareto percentages by stop group, reason, location, or exact source stop type.
- `analyze_stop_locations()`: location-specific convenience wrapper.
- `compare_lss_periods()`: before/after values, absolute differences, and relative percentage changes.
- `get_production_trends()`: JSON-ready shift-level KPI and quantity records.
- `get_oee_component_discrepancies()`: reported OEE, component product, tolerance flags, and performance-above-one flags.

Functions support ISO date ranges, LSS period filters, and available downtime dimensions including group, reason, location, type, and product code. Results contain only built-in JSON-compatible values.

## KPI methodology

| Metric | Definition | Unit / denominator |
|---|---|---|
| Reported OEE | Arithmetic mean of source-reported line OEE | Ratio per selected OEE shift |
| Availability / Performance / Quality | Arithmetic mean of the corresponding reported shift KPI | Ratio per selected OEE shift |
| Planned-time-weighted KPI | Weighted arithmetic mean of a reported KPI using planned-time seconds | Ratio; not a recalculated OEE formula |
| Total downtime | Sum of source-reported event duration | Minutes |
| Downtime frequency | Count of source downtime events | Events |
| Average event duration | Total duration divided by event count | Minutes per event |
| Downtime per shift | Event downtime divided by selected OEE shift count | Minutes per shift |
| Events per shift | Event count divided by selected OEE shift count | Events per shift |
| Quantity-weighted quality | Total good quantity divided by total quantity | Ratio |

Average shift-level metrics and aggregate/weighted measures are returned separately. Reported OEE is never overwritten with `availability × performance × quality`. Performance values above 1 and documented component-product discrepancies remain visible.

Planned downtime uses the exact source classifications:

- `Planned - Included in OEE`
- `Planned - Not included in OEE`
- `Unplanned`

## Stage 2 outputs

Running Stage 2 creates:

```text
reports/
├── analytics_summary.json
├── analytics_report.md
├── tables/
│   ├── kpi_by_period.csv
│   ├── lss_comparison.csv
│   ├── downtime_by_stop_group.csv
│   ├── downtime_by_stop_reason.csv
│   ├── downtime_by_stop_location.csv
│   ├── planned_vs_unplanned.csv
│   ├── planned_vs_unplanned_by_period.csv
│   ├── oee_component_discrepancies.csv
│   └── production_trends.csv
└── plots/
    ├── oee_trends.html
    ├── apq_comparison.html
    ├── downtime_pareto.html
    ├── downtime_by_location.html
    ├── planned_vs_unplanned.html
    └── lss_kpi_comparison.html
```

Plotly HTML files use the CDN build to remain small and interactive. Plotting functions are reusable by a future dashboard but no dashboard is implemented.

## Verified real-data findings

| Metric | Before LSS | After LSS | Observed relative change |
|---|---:|---:|---:|
| Average reported OEE | 59.07% | 64.30% | +8.86% |
| Average availability | 64.37% | 69.73% | +8.33% |
| Average performance | 92.93% | 95.01% | +2.23% |
| Average quality | 98.35% | 97.05% | −1.32% |
| Downtime minutes per shift | 167.55 | 202.56 | +20.90% |
| Downtime events per shift | 10.24 | 12.56 | +22.61% |
| Good quantity per shift | 31,070.69 | 30,224.70 | −2.72% |

Across both periods, `NO PRODUCTION SCHEDULE` contributes the most downtime by reason (4,180.7 minutes), while `EXTRUDER PRESS` contributes the most by location (5,482.6 minutes). These are observed associations and prioritization signals, not causal findings. Periods differ in dates, shift counts, and potentially product mix and operating conditions.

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

Tests use temporary, clearly synthetic fixtures. They cover Stage 1 contracts and integrity plus KPI calculations, weighted measures, filtering, empty scopes, zero denominators, downtime aggregation, Pareto percentages, source stop types, normalized comparisons, performance above 1, component-product discrepancies, Plotly generation, JSON consistency, and independent SQL agreement.

See [PROGRESS.md](PROGRESS.md) for status and limitations.

The verified real-data results are recorded in [reports/data_validation.md](reports/data_validation.md).
Stage 2 findings are recorded in [reports/analytics_report.md](reports/analytics_report.md).

