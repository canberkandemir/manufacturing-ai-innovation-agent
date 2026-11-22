# Project Progress

Last updated: 2026-11-23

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

### Stage 4 — Machine Learning & Anomaly Detection

- Audited real feature availability and confirmed the unit is one line-level OEE record per period/date, not machine telemetry.
- Added a reusable shift feature layer preserving all source-reported values, including performance above 1.
- Kept downtime out of the default feature set; added an explicitly limited period/date aggregation for sensitivity analysis.
- Implemented a median/MAD robust baseline with IQR, standard-deviation, and constant-feature fallbacks.
- Implemented deterministic median imputation, robust scaling, and 300-tree Isolation Forest training/inference.
- Added configurable contamination, seed, and temporal training cutoff without fitting preprocessing on future records.
- Added atomic trusted-local joblib model persistence; model artifacts remain Git-ignored.
- Added method agreement, anomaly ranking, seed stability, contamination sensitivity, feature-selection sensitivity, and period comparisons.
- Added structured shift investigations that describe observed deviations without assigning failures or root causes.
- Added three validated, read-only Agent tools while preserving all six Stage 3 analytics tools.
- Added five interactive plots, a 105-row anomaly result table, an actual-data Markdown report, and ML methodology documentation.
- Added synthetic regression coverage for feature engineering, missing/constant/small data, reproducibility, scores, persistence, leakage prevention, tool schemas, and mocked Agent orchestration.

### Stage 5 — AI Innovation & Recommendation Engine

- Added deterministic opportunity discovery using existing unplanned-downtime Pareto, recurrence, location, KPI comparison, and anomaly calculations.
- Kept `NO PRODUCTION SCHEDULE` explicitly classified as planned time not included in OEE and separate from equipment failures.
- Added structured proposals separating verified observations, hypotheses, interventions requiring validation, mechanisms, additional data, risks, evidence limitations, and source references.
- Added sample downtime event IDs and consensus anomaly shift IDs/dates for evidence traceability.
- Added 5%, 10%, and 20% arithmetic downtime-reduction scenarios labeled hypothetical and excluded OEE, production, financial, and ROI conversions.
- Added a configurable weighted ranking with balanced, impact-focused, and evidence-focused sensitivity profiles.
- Added validation plans with baselines, guardrails, comparison designs, confounders, success-criteria procedure, and explicit causal limits.
- Added five typed, read-only Agent tools and stronger observation/hypothesis/scenario and no-autonomous-action instructions.
- Added an offline `manufacturing-stage5` CLI that requires no API key.
- Generated the real-data Innovation report, 11-proposal JSON backlog, CSV backlog, and validation plans.
- Documented the evidence contract, opportunity rules, scenarios, ranking, and validation methodology.

### Stage 6 — Dashboard, Integration & Final Delivery

- Added a polished local Streamlit application with responsive navigation and consistent styling.
- Added Manufacturing Overview, Production Analytics, Anomaly Detection, Improvement Opportunities, and AI Agent Chat sections.
- Reused Stage 2 analytics, Stage 4 anomaly detection, Stage 5 innovation functions, and the existing Agent service without duplicating formulas.
- Added period, date, stop type, stop reason, and stop location filters with useful empty states.
- Added KPI cards, OEE trends, before/after comparisons, Pareto and location charts, source-event inspection, anomaly timelines, shift-level deviations, ranked ideas, scenarios, and validation plans.
- Added active-session chat history, configurable model/limits, optional tool-execution details, and a truthful missing-key state that never presents mocked output as live AI.
- Added read-only SQLite validation, integrity/table/count checks, stale/missing artifact status, recovery instructions, and data-source attribution.
- Added cached dashboard integration functions to avoid repeated work across ordinary Streamlit reruns.
- Added a read-only `manufacturing-verify` command that checks cross-stage database, analytics, anomaly, innovation, Agent-tool, and report consistency.
- Added local Streamlit theme/configuration and final six-stage architecture documentation.
- Added reproducible Streamlit `AppTest` coverage using only synthetic database fixtures.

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
- Stage 4 full suite: 35 tests passed with warnings treated as errors.
- Stage 5 full suite: 44 tests passed with warnings treated as errors.
- Stage 6 final suite: 54 tests passed with warnings treated as errors.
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
- Real Stage 4 run used 105 OEE shifts, 12 core source features, contamination 0.08, MAD threshold 3.5, and seed 42.
- Robust baseline flagged 28 shifts; Isolation Forest flagged 9; all 9 model flags were also robust flags (Jaccard 0.3214).
- Method score-rank correlation was 0.8842; three-seed mean rank correlation was 0.9914 and mean flag Jaccard was 0.8000.
- Isolation Forest contamination sensitivity was 6, 9, and 11 flags at contamination 0.05, 0.08, and 0.10 respectively.
- All 105 OEE dates matched period/date downtime aggregates; two downtime-only dates were excluded. Core-vs-downtime feature flag Jaccard was 0.6364.
- Offline mocked Agent execution selected the new anomaly tool and returned structured output without an API request.
- Real Stage 5 run generated 11 opportunities and validation plans with deterministic evidence references.
- The top three investigation priorities were manual brick handling, automation failure, and mechanical failure.
- Manual brick handling accounted for 214 unplanned events and 2,522.9 minutes; its 5%/10%/20% arithmetic scenarios were 126.145/252.29/504.58 minutes.
- Automation failure accounted for 155 unplanned events and 2,196.1 minutes; mechanical failure accounted for 124 events and 2,269.0 minutes.
- Nine consensus anomaly shifts were retained as higher-priority investigation candidates without treating them as confirmed failures.
- Offline mocked Agent execution selected the Innovation tool and returned separately typed observations and hypotheses without an API request.
- Streamlit `AppTest` verified startup, five navigation sections, filters, KPI agreement, anomaly output, innovation scenarios, missing credentials, missing data, error recovery, and mocked Agent integration.
- Real local application launched successfully and returned HTTP 200 with `/_stcore/health = ok`.
- Visible local-browser verification confirmed the real overview rendered 105 shifts, 1,175 events, 61.2% average reported OEE, and all primary charts.
- `manufacturing-verify` passed all available consistency checks for the real database and generated reports.
- Live OpenAI API verification remains pending because no API key/paid-call approval was available; no paid request was made.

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
- Only 105 shifts are available and no verified anomaly/failure labels exist; supervised evaluation metrics are neither valid nor reported.
- Several core features are correlated representations of production performance and may amplify a shared operating pattern.
- Calendar-date downtime alignment is available, but explicit OEE shift start/end timestamps are absent; event-to-subshift membership is not proven.
- Isolation Forest contamination sets an expected outlier fraction and materially affects flag counts.
- Robust-baseline multiple-feature flags are descriptive deviations, not formal root-cause or failure tests.
- Periods are non-overlapping, so period-specific flag counts may reflect distribution shift or unmeasured conditions.
- Persisted joblib artifacts use pickle internally and must only be loaded from trusted project output.
- Stage 5 proposals are rule-based hypotheses; their mechanisms and interventions have not been validated by manufacturing subject-matter experts.
- Ranking component scales support transparent relative prioritization but are judgment-based and are not cost, ROI, or probability estimates.
- Scenario minutes assume proportional reduction of the historical category total and do not predict future performance.
- Validation success thresholds require owner input because no intervention target, safety tolerance, or business cost data is available.
- The current data cannot establish whether planned no-schedule time is avoidable or operationally desirable.
- Streamlit is verified for local single-process use; multi-user concurrency, authentication, load, and hosted persistence are not production-tested.
- Dashboard chat history is session-local and not supplied as persistent model conversation context; each live answer is independently grounded through current tools.
- Cached anomaly and innovation calculations are invalidated by Streamlit input/cache state, but external database replacement may require clearing the application cache or restarting.
- The dashboard does not require loading the joblib artifact; it uses cached deterministic model fitting, while trusted artifact loading remains available in Stage 4 APIs.
- Live Agent model behavior, latency, access, and cost are not validated without an explicitly approved paid API call.

## Recommended post-project improvements

1. Run the guarded live smoke test only after the user explicitly approves a paid request and configures a valid key.
2. Evaluate live answers against `evals/stage3_scenarios.json` before production use.
3. Review anomaly flags and improvement hypotheses with manufacturing, safety, quality, and planning owners.
4. Define intervention-specific targets, guardrails, cost inputs, and approved experimental designs before operational trials.
5. Add private-host authentication, secret management, durable data preparation, monitoring, and load testing before deployment.
6. Run the protected live Agent smoke test only after explicit paid-call approval and valid credentials.
7. Add persistent, privacy-reviewed conversation storage only if a future product requirement justifies it.

All six planned stages are implemented and reproducible locally. Live Agent API verification and external deployment are explicitly pending and were not claimed as complete.
