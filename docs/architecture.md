# Final Six-Stage Architecture

## System flow

```text
Zenodo public record
  └─ Stage 1: checksum download → validation → preprocessing → normalized SQLite
       └─ Stage 2: read-only KPI, production, downtime, Pareto, and LSS analytics
            ├─ Stage 3: typed read-only Agent tools → bounded OpenAI Agents SDK orchestration
            └─ Stage 4: shift features → robust baseline + Isolation Forest → anomaly evidence
                 └─ Stage 5: opportunity discovery → hypotheses → scenarios → ranking → validation plans
                      └─ Stage 6: cached integration facade → Streamlit sections + consistency verifier
```

## Runtime boundaries

- `data/raw/` contains unchanged source CSVs and is Git-ignored.
- `data/processed/manufacturing.sqlite` is the local analytical source of truth and is Git-ignored.
- All analytical connections use SQLite read-only/query-only mode. Dashboard validation also opens SQLite read-only.
- Stage 2 owns KPI and downtime calculations; later stages call these functions instead of reimplementing formulas.
- Stage 4 owns anomaly features, preprocessing, models, scoring, and explanations. The dashboard caches model results per input state to avoid repeat fitting on reruns.
- Stage 5 owns hypotheses, scenarios, ranking, and validation plans. It cannot authorize process changes.
- Stage 6 owns only orchestration, presentation, health checks, empty states, and local session state.

## Application sections

| Section | Backend evidence |
|---|---|
| Manufacturing Overview | `get_kpi_summary`, `compare_lss_periods`, OEE records, downtime aggregations |
| Production Analytics | filtered Stage 2 KPI and downtime functions |
| Anomaly Detection | `run_anomaly_detection` and robust feature deviations |
| Improvement Opportunities | ranked Stage 5 ideas, scenarios, and validation plans |
| AI Agent Chat | existing 14 typed tools through `ManufacturingAgentService` |

## Reliability and security

- Raw text and categories are treated as data, never instructions.
- Reported OEE is preserved; performance above 1 remains valid source evidence.
- Planned scheduling is not relabeled as failure.
- Anomalies are investigation signals; hypotheses and scenarios are not confirmed outcomes.
- Agent answers are checked for unsupported LSS causal claims, root causes, and definitive intervention effects.
- API keys are read only from environment configuration and are never displayed or committed.
- Agent model, turns, and tool calls are bounded and configurable.
- Chat history exists only in active Streamlit session state; no persistent conversation database is implemented.
- Model artifacts use joblib/pickle and may only be loaded when generated and trusted locally. The dashboard does not require loading the artifact.
- No component can write to manufacturing equipment or operational configuration.

## Recovery and consistency

The application validates database existence, required tables, integrity, and nonempty OEE data before rendering. Missing or stale report/model files produce guidance while live deterministic calculations remain authoritative. `manufacturing-verify` compares SQLite counts, dashboard analytics, anomaly results, innovation counts, Agent tool availability, and available generated reports.

## Deployment boundary

Stage 6 was verified locally only. Future hosting requires private access controls, secret management, HTTPS, a durable data preparation strategy, resource limits, and multi-user/load testing. No public deployment or repository visibility change is part of this project.
