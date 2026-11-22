# Stage 1 Progress

Last updated: 2026-11-22

## Completed

- Created a Python 3.11+ package with separate configuration, ingestion, preprocessing, persistence, analysis, pipeline, and CLI modules.
- Defined contracts for all four published CSV files and their documented source columns.
- Added explicit `before_lss` and `after_lss` labels.
- Added SHA-256 source provenance without modifying raw inputs.
- Added deterministic date/time and numeric conversion, missing/invalid handling, OEE `[0,1]` validation, nonnegative checks, quantity consistency validation, and overnight downtime handling.
- Added duplicate identification and a rejected-row audit trail.
- Added normalized SQLite schema, constraints, foreign keys, and indexes.
- Added JSON EDA for dimensions, missing values, date ranges, OEE distributions, downtime categories/types/locations, and duration statistics.
- Added automated tests with explicitly synthetic temporary fixtures.
- Documented installation, manual data preparation, execution, schema, validation, and tests.
- Added a TLS-verified Zenodo downloader with live metadata lookup, size and MD5 verification, atomic writes, valid-file skipping, and refusal to overwrite invalid files.
- Downloaded and checksum-verified all four real source files locally (raw files remain Git-ignored).
- Added exact per-file source contracts based on the real CSV headers, including after-LSS naming differences.
- Added explicit accounting for completely blank spreadsheet-export rows and columns.
- Verified all real OEE shifts and downtime events through the SQLite pipeline and generated the real EDA report.
- Added `reports/data_validation.md` with real statistics and integrity results.

## Verification

- Repository inspection: no pre-existing project files or `AGENTS.md`; Git repository initially had no commits.
- Zenodo metadata and the dataset's published README were inspected to establish the actual compact headers, the separate downtime group/reason fields, timestamp formats, units, and OEE `[0,1]` scale.
- Verified virtual environment: Python 3.13.7, pandas 2.3.3, NumPy 2.5.5, pytest 9.2.0.
- Python compilation check (`compileall`): passed for `src/` and `tests/`.
- Offline end-to-end run with clearly synthetic, temporary fixtures: passed. It verified source immutability, four source records, period-aware accepted/rejected counts, duplicate rejection, `[0,1]` validation, full timestamps, stop groups, EDA sections, SQLite `integrity_check = ok`, and no foreign-key violations.
- `git diff --check`: passed.
- Final pytest suite: 10 passed with deprecation warnings treated as errors.
- Downloader idempotency: first run downloaded and verified four files; second run skipped four already-valid files.
- Real pipeline: 105 accepted OEE shifts, 1,175 accepted downtime events, zero rejected business records, and zero duplicate business records.
- Source padding: 2,485 completely blank rows identified and ignored while preserving raw files.
- SQLite `integrity_check`: `ok`; `foreign_key_check`: no violations.
- Persisted EDA JSON exactly matched a fresh recomputation from SQLite.

## Current limitations

- The after-LSS downtime CSV contains 1,002 blank trailing columns and 2,482 blank trailing rows; these are export padding and are ignored explicitly.
- Three blank trailing rows in the before-LSS OEE CSV are also ignored explicitly.
- Date parsing is deliberately limited to documented explicit formats. A genuinely different source format will be rejected instead of guessed.
- OEE, availability, and quality are validated on `[0,1]`. Performance is nonnegative and may exceed 1; the real data contains 11 such shifts whose OEE values remain consistent with the multiplicative formula.
- Ten before-LSS OEE rows differ from `availability × performance × quality` by more than 0.001; the maximum absolute difference is 0.011815. Source values are preserved and the discrepancy is documented rather than corrected.
- Source downtime duration is preserved; the pipeline does not overwrite it with a timestamp-derived value because those measures may follow source-system conventions.
- SQLite is appropriate for Stage 1/local analysis, not a production multi-user data platform.

## Remaining before Stage 2

1. Treat the documented before-LSS OEE formula discrepancies as a source-data caveat in downstream analysis.
2. Preserve the current line-level interpretation and period labels when Stage 2 begins.

Stage 2 has not started and requires explicit user instruction.
