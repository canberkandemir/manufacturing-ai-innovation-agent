"""Reproducible Stage 4 analysis and report generation."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

from .ml_analysis import (
    contamination_sensitivity,
    run_anomaly_detection,
    stability_across_seeds,
    summarize_anomaly_results,
)
from .ml_isolation import save_model_bundle
from .ml_visualization import generate_anomaly_plots


def _json_default(value: Any) -> Any:
    if hasattr(value, "item"):
        return value.item()
    raise TypeError(f"Not JSON serializable: {type(value).__name__}")


def _report_markdown(summary: dict[str, Any], diagnostics: dict[str, Any]) -> str:
    comparison = summary["comparison"]
    model = summary["model"]
    lines = [
        "# Stage 4 Anomaly Detection Report",
        "",
        "This report contains unsupervised signals for investigation. Flags are not confirmed failures, labels, or proven root causes.",
        "",
        "## Configuration",
        "",
        f"- Shifts: {comparison['shift_count']}",
        f"- Features: {', '.join(model['feature_names'])}",
        f"- Isolation Forest: 300 trees, contamination {model['contamination']:.3f}, seed {model['random_seed']}",
        f"- Robust baseline threshold: {diagnostics['mad_threshold']:.2f} robust scale units",
        "- Missing values: median imputation fitted only on the model training scope",
        "- Scaling: RobustScaler fitted only on the model training scope",
        "",
        "## Results",
        "",
        f"- Robust statistical flags: {comparison['statistical_anomaly_count']}",
        f"- Isolation Forest flags: {comparison['isolation_forest_anomaly_count']}",
        f"- Consensus flags: {comparison['consensus_anomaly_count']}",
        f"- Flagged by either method: {comparison['any_method_anomaly_count']}",
        f"- Flag Jaccard agreement: {comparison['method_jaccard_agreement']:.4f}",
        f"- Score rank correlation: {comparison['score_rank_correlation']:.4f}" if comparison["score_rank_correlation"] is not None else "- Score rank correlation: unavailable",
        "",
        "### By period",
        "",
        "| Period | Shifts | Robust flags | Isolation Forest flags | Consensus | Either |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for row in comparison["by_period"]:
        lines.append(
            f"| {row['period']} | {row['shift_count']} | {row['statistical_anomaly_count']} | "
            f"{row['isolation_forest_anomaly_count']} | {row['consensus_anomaly_count']} | {row['any_method_anomaly_count']} |"
        )
    lines.extend(
        [
            "",
            "## Most anomalous shifts",
            "",
            "The table export contains scores, flags, feature values, and a structured deviation explanation for every shift; the ten highest-priority records are summarized here.",
            "",
        ]
    )
    for row in summary["top_anomalous_shifts"]:
        lines.extend(
            [
                f"### {row['shift_date']} ({row['period']}, shift ID {row['oee_shift_id']})",
                "",
                f"- Reported OEE: {row['reported_oee']:.6f}",
                f"- Robust score: {row['statistical_anomaly_score']:.4f}; flagged: {row['statistical_anomaly']}",
                f"- Isolation Forest score: {row['isolation_forest_anomaly_score']:.4f}; flagged: {row['isolation_forest_anomaly']}",
                f"- Consensus: {row['consensus_anomaly']}",
                f"- Observed deviations: {row['explanation']}",
                "",
            ]
        )
    alignment = diagnostics["downtime_feature_sensitivity"]["alignment"]
    lines.extend(
        [
            "## Unsupervised diagnostics",
            "",
            f"- Mean seed-to-seed flag Jaccard: {diagnostics['seed_stability']['mean_flag_jaccard']:.4f}",
            f"- Mean seed-to-seed score rank correlation: {diagnostics['seed_stability']['mean_score_rank_correlation']:.4f}",
            f"- Core-vs-date-aligned-downtime flag Jaccard: {diagnostics['downtime_feature_sensitivity']['flag_jaccard']:.4f}",
            f"- Date-aligned OEE dates matched to events: {alignment['matched_oee_dates']} of {alignment['oee_dates']}",
            f"- Downtime-only dates excluded: {alignment['downtime_only_dates_excluded']}",
            "",
            "Contamination sensitivity:",
            "",
        ]
    )
    for row in diagnostics["contamination_sensitivity"]:
        lines.append(f"- {row['contamination']:.2f}: {row['anomaly_count']} Isolation Forest flags")
    lines.extend(
        [
            "",
            "## Limitations",
            "",
            "- There are only 105 OEE shifts and no verified anomaly or failure labels.",
            "- Accuracy, precision, recall, ROC-AUC, and causal claims are therefore not reported.",
            "- The periods are non-overlapping and may differ for reasons not captured in the data.",
            "- Core feature correlations can give several measures of the same operating pattern substantial influence.",
            f"- Downtime sensitivity uses calendar-date alignment only: {alignment['limitation']}",
            "- Time-aware fitting is supported for inference, but a defensible temporal holdout performance estimate is not possible without labels and with this small dataset.",
            "- Joblib model files use pickle internally and must be loaded only from trusted project output.",
            "",
        ]
    )
    return "\n".join(lines)


def run_stage4_analysis(
    database_path: Path,
    output_dir: Path,
    model_dir: Path,
    *,
    contamination: float = 0.08,
    mad_threshold: float = 3.5,
    random_seed: int = 42,
) -> dict[str, Any]:
    dataset, baseline, bundle, results = run_anomaly_detection(
        database_path,
        contamination=contamination,
        mad_threshold=mad_threshold,
        random_seed=random_seed,
    )
    summary = summarize_anomaly_results(dataset, bundle, results)
    downtime_dataset, _, _, downtime_results = run_anomaly_detection(
        database_path,
        contamination=contamination,
        mad_threshold=mad_threshold,
        random_seed=random_seed,
        include_downtime=True,
    )
    core_flags = set(results.loc[results["isolation_forest_anomaly"], "oee_shift_id"])
    downtime_flags = set(downtime_results.loc[downtime_results["isolation_forest_anomaly"], "oee_shift_id"])
    union = core_flags | downtime_flags
    diagnostics = {
        "mad_threshold": mad_threshold,
        "seed_stability": stability_across_seeds(dataset, contamination=contamination),
        "contamination_sensitivity": contamination_sensitivity(dataset, random_seed=random_seed),
        "downtime_feature_sensitivity": {
            "core_feature_flag_count": len(core_flags),
            "date_aligned_feature_flag_count": len(downtime_flags),
            "flag_jaccard": 1.0 if not union else len(core_flags & downtime_flags) / len(union),
            "alignment": downtime_dataset.metadata["downtime_alignment"],
        },
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    export = results.copy()
    export["statistical_flagged_features"] = export["statistical_flagged_features"].map(
        lambda values: "|".join(values)
    )
    export.to_csv(output_dir / "anomaly_results.csv", index=False)
    (output_dir / "anomaly_report.md").write_text(
        _report_markdown(summary, diagnostics), encoding="utf-8"
    )
    save_model_bundle(bundle, model_dir / "isolation_forest.joblib")
    plot_paths = generate_anomaly_plots(results, output_dir / "plots")
    return {
        "report": str(output_dir / "anomaly_report.md"),
        "results": str(output_dir / "anomaly_results.csv"),
        "model_artifact": str(model_dir / "isolation_forest.joblib"),
        "plots": [str(path) for path in plot_paths],
        "summary": json.loads(json.dumps(summary, default=_json_default)),
        "diagnostics": json.loads(json.dumps(diagnostics, default=_json_default)),
    }
