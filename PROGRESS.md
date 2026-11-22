# Project Progress

Last updated: 2026-11-22

## Completed

### Stage 1 — Data Engineering & SQL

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

### Stage 2 — Manufacturing Data Analytics

- Added deterministic, JSON-ready analytics functions using parameterized read-only SQLite queries.
- Added period, date-range, stop group/reason/location/type, and product-code filters where applicable.
- Added explicit KPI definitions, units, denominators, shift-average distributions, and planned-time-weighted means.
- Added production quantity totals, per-shift values, distributions, and quantity-weighted quality.
- Added downtime aggregation by group, reason, location, and exact source stop type with frequency, duration, rank, share, and cumulative Pareto share.
- Added observed before/after LSS comparisons with absolute differences, relative changes, and exposure normalization per shift.
- Preserved reported OEE, all 11 performance-above-one shifts, and the 10 documented component-product discrepancies.
- Added six reusable interactive Plotly visualizations under `reports/plots/`.
- Added deterministic JSON, Markdown, and nine CSV output tables.
- Added a separate `manufacturing-stage2` CLI without changing Stage 1 commands.
- Added Stage 2 analytics tests, including independent SQL agreement and JSON output checks.

### Stage 3 — Agentic AI Core

- Added the official OpenAI Agents SDK and strict Pydantic structured responses.
- Added secure environment-based API key, model, database, tracing, turn-limit, and tool-limit configuration.
- Added `.env.example`; all real `.env` variants remain ignored.
- Exposed the six requested Stage 2 functions as typed read-only function tools.
- Added compact JSON tool envelopes and truncation controls for high-volume trend/discrepancy results.
- Added thread-safe per-run analytical tool-call budgets and SDK model-turn limits.
- Added dynamic SDK orchestration with lifecycle traces for optional verbose CLI output.
- Added post-run enforcement that rejects affirmative unsupported LSS causal claims.
- Added text, structured JSON, repeated-question, and interactive CLI modes through `manufacturing-agent`.
- Added a guarded live smoke-test script requiring explicit paid-call confirmation.
- Added six evaluation scenarios and offline mocked-runner tests.
- Documented agent architecture, security, tools, examples, reliability rules, and live-test procedure.

## Verification

- Repository inspection: no pre-existing project files or `AGENTS.md`; Git repository initially had no commits.
- Zenodo metadata and the dataset's published README were inspected to establish the actual compact headers, the separate downtime group/reason fields, timestamp formats, units, and OEE `[0,1]` scale.
- Verified virtual environment: Python 3.13.7, pandas 2.3.3, NumPy 2.5.5, pytest 9.2.0.
- Python compilation check (`compileall`): passed for `src/` and `tests/`.
- Offline end-to-end run with clearly synthetic, temporary fixtures: passed. It verified source immutability, four source records, period-aware accepted/rejected counts, duplicate rejection, `[0,1]` validation, full timestamps, stop groups, EDA sections, SQLite `integrity_check = ok`, and no foreign-key violations.
- `git diff --check`: passed.
- Stage 1 checkpoint: 10 tests passed with deprecation warnings treated as errors.
- Stage 2 checkpoint: 16 tests passed with deprecation warnings treated as errors.
- Stage 3 full suite: 26 tests passed with deprecation warnings treated as errors.
- Downloader idempotency: first run downloaded and verified four files; second run skipped four already-valid files.
- Real pipeline: 105 accepted OEE shifts, 1,175 accepted downtime events, zero rejected business records, and zero duplicate business records.
- Source padding: 2,485 completely blank rows identified and ignored while preserving raw files.
- SQLite `integrity_check`: `ok`; `foreign_key_check`: no violations.
- Persisted EDA JSON exactly matched a fresh recomputation from SQLite.
- Stage 2 real reports were regenerated from SQLite and compared with direct SQL/Pandas recomputations.
- Generated six Plotly HTML files using actual database values; each is small and uses the Plotly CDN runtime.
- Stage 2 CLI completed successfully with one JSON summary, one Markdown report, nine CSV tables, and six plots.
- Official Agents SDK 0.25.0 was verified locally.
- Mocked SDK execution performed function calls, multi-turn orchestration, structured-output parsing, hooks, and tool attribution without an API request.
- `OPENAI_API_KEY` was absent; no live or paid API request was made.
- CLI missing-key behavior was verified to fail before model execution with setup guidance.

## Stage 2 observed findings

- Average reported OEE: 0.590697 before LSS and 0.643029 after LSS (+8.86% relative).
- Average availability: 0.643708 before and 0.697307 after (+8.33%).
- Average performance: 0.929342 before and 0.950057 after (+2.23%).
- Average quality: 0.983479 before and 0.970501 after (−1.32%).
- Downtime per shift: 167.545 minutes before and 202.558 minutes after (+20.90%).
- Downtime events per shift: 10.242 before and 12.558 after (+22.61%).
- Good quantity per shift: 31,070.694 before and 30,224.698 after (−2.72%).
- Largest duration contributor by reason: `NO PRODUCTION SCHEDULE`, 4,180.7 minutes (21.89%).
- Largest duration contributor by location: `EXTRUDER PRESS`, 5,482.6 minutes (28.71%).
- Planned/unplanned source totals: 10,306.2 unplanned minutes; 4,604.9 planned minutes included in OEE; 4,186.7 planned minutes not included in OEE.

These are descriptive, observational differences. They do not demonstrate a causal Lean Six Sigma effect.

## Current limitations

- The after-LSS downtime CSV contains 1,002 blank trailing columns and 2,482 blank trailing rows; these are export padding and are ignored explicitly.
- Three blank trailing rows in the before-LSS OEE CSV are also ignored explicitly.
- Date parsing is deliberately limited to documented explicit formats. A genuinely different source format will be rejected instead of guessed.
- OEE, availability, and quality are validated on `[0,1]`. Performance is nonnegative and may exceed 1; the real data contains 11 such shifts whose OEE values remain consistent with the multiplicative formula.
- Ten before-LSS OEE rows differ from `availability × performance × quality` by more than 0.001; the maximum absolute difference is 0.011815. Source values are preserved and the discrepancy is documented rather than corrected.
- Source downtime duration is preserved; the pipeline does not overwrite it with a timestamp-derived value because those measures may follow source-system conventions.
- SQLite is appropriate for Stage 1/local analysis, not a production multi-user data platform.
- Periods contain different shift counts and non-overlapping calendar windows.
- Event frequency lacks a complete common time-at-risk denominator; OEE shifts provide the available normalization exposure.
- Quantity comparisons are not adjusted for product mix.
- Descriptive before/after results do not control for calendar effects, operating conditions, or other confounders.
- Live model quality, latency, model access, and token cost remain unverified because a paid call was not authorized.
- Offline tests use deterministic mocked model responses; they validate orchestration and tools, not live-model reasoning quality.
- The causal-claim validator targets explicit affirmative wording and complements, rather than replaces, strong agent instructions.
- Agent conversations are independent unless the caller manages question history externally; no persistent conversation store is implemented.

## Remaining before Stage 4

1. Run the guarded live smoke test only after the user explicitly approves a paid request and configures a valid key.
2. Evaluate live answers against `evals/stage3_scenarios.json` before production use.
3. Preserve the deterministic analytics tools as the evidence layer for future ML integration.
4. Add anomaly detection only after explicit Stage 4 instruction.

Stage 3 is complete offline. Stage 4 has not started and requires explicit user instruction.
