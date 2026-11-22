# Real Dataset Validation Report

Validated: 2026-11-22  
Source: Zenodo record `17855209`, version 1.0  
Pipeline scope: Stage 1 only

## Acquisition and provenance

All four CSV files were downloaded through the Zenodo API. File size and publisher-provided MD5 were verified before each file was moved into `data/raw/`. A second downloader run classified every local copy as already valid.

| File | Bytes | Zenodo MD5 | Period |
|---|---:|---|---|
| `OEEdataset.csv` | 5,623 | `f271a9a337fe58f8bc5c9eda2d38f43d` | before LSS |
| `OEEdataset_afterLSS.csv` | 4,721 | `806676e334595f3914d4646e286473a3` | after LSS |
| `DowntimeDataset.csv` | 91,259 | `7b46e04694809a1c510c2ff1c48d0a50` | before LSS |
| `DowntimeDataset_afterLSS.csv` | 3,131,020 | `bb192fb4fccb945f679f85a2c52530e0` | after LSS |

The database also stores SHA-256 provenance for each source file. Raw files were not modified and remain excluded from Git.

## Ingestion results

| File | Physical data rows | Ignored blank padding | Accepted | Rejected | Duplicates |
|---|---:|---:|---:|---:|---:|
| `OEEdataset.csv` | 65 | 3 | 62 | 0 | 0 |
| `OEEdataset_afterLSS.csv` | 43 | 0 | 43 | 0 | 0 |
| `DowntimeDataset.csv` | 635 | 0 | 635 | 0 | 0 |
| `DowntimeDataset_afterLSS.csv` | 3,022 | 2,482 | 540 | 0 | 0 |

The after-LSS downtime export contains 1,002 entirely blank trailing columns on every row. These columns and the blank rows are treated as spreadsheet-export padding. They are ignored only after confirming all affected cells are blank; the source file itself is preserved.

Normalized table counts:

| Table | Rows |
|---|---:|
| `source_files` | 4 |
| `oee_shift_records` | 105 |
| `downtime_events` | 1,175 |
| `rejected_records` | 0 |

## OEE validation

| Period | Shifts | Date range | OEE min | OEE median | OEE mean | OEE max | Performance > 1 |
|---|---:|---|---:|---:|---:|---:|---:|
| Before LSS | 62 | 2025-09-22 to 2025-12-18 | 0.140800 | 0.608350 | 0.590697 | 0.900300 | 2 |
| After LSS | 43 | 2026-01-30 to 2026-04-03 | 0.390794 | 0.666445 | 0.643029 | 0.754013 | 9 |

- OEE, availability, and quality are present and within `[0,1]` for every accepted shift.
- Performance is nonnegative. Eleven shifts exceed 1, representing production above ideal speed; these are retained rather than misclassified as invalid.
- After-LSS OEE agrees with `availability × performance × quality` to a maximum absolute difference of `1.38e-9`.
- Ten before-LSS rows differ from that product by more than `0.001`; the maximum absolute difference is `0.011815` on 2025-10-22. This is retained as a source-data caveat, not silently corrected.
- No OEE field is missing in the normalized table.

## Downtime validation

| Period | Events | Event date range | Duration min | Median | Mean | Duration max |
|---|---:|---|---:|---:|---:|---:|
| Before LSS | 635 | 2025-09-22 to 2025-12-18 | 3.1 min | 11.0 min | 16.3587 min | 276.8 min |
| After LSS | 540 | 2026-01-30 to 2026-04-03 | 2.0 min | 9.0 min | 16.1296 min | 480.0 min |

- All 1,175 events have valid start and end timestamps.
- No event has a negative duration or an end timestamp before its start.
- Every supplied duration is within one minute of its timestamp-derived duration, consistent with minute-resolution timestamps and decimal source durations.
- Twenty-five operator comments are missing; this field is optional. No required normalized downtime field is missing.
- The period date ranges are disjoint and match their explicit `before_lss` and `after_lss` labels.

Largest downtime groups across both periods:

| Group | Events |
|---|---:|
| MATERIALS | 447 |
| FAILURE | 338 |
| OPERATIONAL | 215 |
| SETUPS-CHANGEOVERS | 175 |

Most frequent stop locations across both periods:

| Location | Events |
|---|---:|
| EXTRUDER PRESS | 366 |
| HACKING STATION | 338 |
| DRYER | 138 |
| CUTTER | 92 |
| `-` (source placeholder) | 62 |

## Database and EDA integrity

- `PRAGMA integrity_check`: `ok`.
- `PRAGMA foreign_key_check`: no violations.
- Accepted plus ignored/rejected counts reconcile to every physical source row.
- There are zero rejected business records and zero detected duplicate business records.
- `reports/eda_summary.json` exactly equals a fresh `create_eda_report()` result from the generated SQLite database.
- EDA table dimensions, missing counts, date ranges, OEE summaries, downtime groups/reasons/types, stop locations, and duration statistics therefore match SQLite.

## Automated verification

Command:

```bash
python -m pytest -W error::DeprecationWarning
```

Result: **10 passed**. Tests cover acquisition idempotency, checksum verification behavior, overwrite refusal, exact source contracts, blank export padding, preprocessing, performance above 1, duplicate auditing, timestamps, SQLite integrity, and EDA generation.

## Known source-data caveats

1. Real CSV headers differ between periods and include a source typo (`Sum of goodProdction`). Contracts are filename-specific and preserve the source meaning.
2. The after-LSS downtime file contains substantial blank spreadsheet padding.
3. The before-LSS OEE component product does not exactly reproduce reported OEE for 10 shifts at a tolerance of 0.001.
4. Source downtime durations are preserved instead of being replaced by timestamp-derived values.
