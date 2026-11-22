"""Combined anomaly detection, comparison, and structured investigation."""

from __future__ import annotations

from itertools import combinations
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from .ml_features import ShiftFeatureDataset, build_shift_features
from .ml_isolation import (
    IsolationForestBundle,
    fit_and_score_isolation_forest,
)
from .ml_statistical import RobustBaseline, detect_statistical_anomalies


def _jaccard(left: set[int], right: set[int]) -> float:
    union = left | right
    return 1.0 if not union else len(left & right) / len(union)


def _flag_set(frame: pd.DataFrame, column: str) -> set[int]:
    return set(frame.loc[frame[column], "oee_shift_id"].astype(int))


def run_anomaly_detection(
    database_path: Path,
    *,
    contamination: float = 0.08,
    mad_threshold: float = 3.5,
    random_seed: int = 42,
    include_downtime: bool = False,
    period: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    train_end_date: str | None = None,
) -> tuple[
    ShiftFeatureDataset,
    RobustBaseline,
    IsolationForestBundle,
    pd.DataFrame,
]:
    dataset = build_shift_features(
        database_path,
        include_downtime=include_downtime,
        period=period,
        start_date=start_date,
        end_date=end_date,
    )
    if len(dataset.features) < 2:
        raise ValueError("Anomaly detection requires at least two shift records")
    baseline, statistical = detect_statistical_anomalies(
        dataset, threshold=mad_threshold
    )
    bundle, isolation = fit_and_score_isolation_forest(
        dataset,
        contamination=contamination,
        random_seed=random_seed,
        train_end_date=train_end_date,
    )
    feature_frame = dataset.identifiers.join(dataset.features)
    statistical_columns = [
        column for column in statistical.columns if column not in dataset.identifiers.columns
    ]
    isolation_columns = [
        column for column in isolation.columns if column not in dataset.identifiers.columns
    ]
    results = feature_frame.join(statistical[statistical_columns]).join(
        isolation[isolation_columns]
    )
    results["consensus_anomaly"] = (
        results["statistical_anomaly"] & results["isolation_forest_anomaly"]
    )
    results["any_method_anomaly"] = (
        results["statistical_anomaly"] | results["isolation_forest_anomaly"]
    )
    results["method_count"] = (
        results["statistical_anomaly"].astype(int)
        + results["isolation_forest_anomaly"].astype(int)
    )
    return dataset, baseline, bundle, results


def compare_anomaly_methods(results: pd.DataFrame) -> dict[str, Any]:
    statistical = _flag_set(results, "statistical_anomaly")
    isolation = _flag_set(results, "isolation_forest_anomaly")
    rank_correlation = results["statistical_anomaly_score"].rank().corr(
        results["isolation_forest_anomaly_score"].rank()
    )
    by_period = []
    for period, frame in results.groupby("period"):
        by_period.append(
            {
                "period": period,
                "shift_count": int(len(frame)),
                "statistical_anomaly_count": int(frame["statistical_anomaly"].sum()),
                "isolation_forest_anomaly_count": int(
                    frame["isolation_forest_anomaly"].sum()
                ),
                "consensus_anomaly_count": int(frame["consensus_anomaly"].sum()),
                "any_method_anomaly_count": int(frame["any_method_anomaly"].sum()),
                "isolation_forest_anomaly_rate": float(
                    frame["isolation_forest_anomaly"].mean()
                ),
            }
        )
    return {
        "shift_count": int(len(results)),
        "statistical_anomaly_count": len(statistical),
        "isolation_forest_anomaly_count": len(isolation),
        "consensus_anomaly_count": len(statistical & isolation),
        "any_method_anomaly_count": len(statistical | isolation),
        "method_jaccard_agreement": _jaccard(statistical, isolation),
        "score_rank_correlation": (
            None if pd.isna(rank_correlation) else float(rank_correlation)
        ),
        "by_period": by_period,
        "ground_truth_available": False,
        "accuracy_metrics_reported": False,
    }


def stability_across_seeds(
    dataset: ShiftFeatureDataset,
    *,
    contamination: float,
    seeds: tuple[int, ...] = (17, 42, 97),
) -> dict[str, Any]:
    runs: dict[int, pd.DataFrame] = {}
    for seed in seeds:
        _, scored = fit_and_score_isolation_forest(
            dataset, contamination=contamination, random_seed=seed
        )
        runs[seed] = scored
    pairwise = []
    for left, right in combinations(seeds, 2):
        left_flags = _flag_set(runs[left], "isolation_forest_anomaly")
        right_flags = _flag_set(runs[right], "isolation_forest_anomaly")
        correlation = runs[left]["isolation_forest_anomaly_score"].rank().corr(
            runs[right]["isolation_forest_anomaly_score"].rank()
        )
        pairwise.append(
            {
                "left_seed": left,
                "right_seed": right,
                "flag_jaccard": _jaccard(left_flags, right_flags),
                "score_rank_correlation": float(correlation),
            }
        )
    return {
        "seeds": list(seeds),
        "pairwise": pairwise,
        "mean_flag_jaccard": float(
            np.mean([item["flag_jaccard"] for item in pairwise])
        ),
        "mean_score_rank_correlation": float(
            np.mean([item["score_rank_correlation"] for item in pairwise])
        ),
    }


def contamination_sensitivity(
    dataset: ShiftFeatureDataset,
    *,
    values: tuple[float, ...] = (0.05, 0.08, 0.10),
    random_seed: int = 42,
) -> list[dict[str, Any]]:
    output = []
    for contamination in values:
        _, scored = fit_and_score_isolation_forest(
            dataset, contamination=contamination, random_seed=random_seed
        )
        output.append(
            {
                "contamination": contamination,
                "anomaly_count": int(scored["isolation_forest_anomaly"].sum()),
            }
        )
    return output


def summarize_anomaly_results(
    dataset: ShiftFeatureDataset,
    bundle: IsolationForestBundle,
    results: pd.DataFrame,
) -> dict[str, Any]:
    comparison = compare_anomaly_methods(results)
    top = results.sort_values(
        ["method_count", "isolation_forest_anomaly_score", "statistical_anomaly_score"],
        ascending=False,
    ).head(10)
    top_records = []
    for _, row in top.iterrows():
        top_records.append(
            {
                "oee_shift_id": int(row["oee_shift_id"]),
                "period": row["period"],
                "shift_date": row["shift_date"],
                "reported_oee": float(row["oee"]),
                "statistical_anomaly": bool(row["statistical_anomaly"]),
                "statistical_anomaly_score": float(row["statistical_anomaly_score"]),
                "isolation_forest_anomaly": bool(row["isolation_forest_anomaly"]),
                "isolation_forest_anomaly_score": float(
                    row["isolation_forest_anomaly_score"]
                ),
                "consensus_anomaly": bool(row["consensus_anomaly"]),
                "flagged_features": list(row["statistical_flagged_features"]),
                "explanation": row["statistical_explanation"],
            }
        )
    return {
        "feature_metadata": dataset.metadata,
        "model": {
            "algorithm": "IsolationForest",
            "contamination": bundle.contamination,
            "random_seed": bundle.random_seed,
            "training_row_count": bundle.training_row_count,
            "training_date_range": {
                "start": bundle.training_start_date,
                "end": bundle.training_end_date,
            },
            "feature_names": list(bundle.feature_names),
            "sklearn_version": bundle.sklearn_version,
        },
        "comparison": comparison,
        "top_anomalous_shifts": top_records,
        "interpretation": (
            "Flags are unsupervised statistical signals for investigation, not confirmed failures "
            "or proven root causes."
        ),
    }


def investigate_anomalous_shift(
    database_path: Path,
    *,
    shift_date: str,
    period: str | None = None,
    contamination: float = 0.08,
    mad_threshold: float = 3.5,
    include_downtime: bool = False,
) -> dict[str, Any]:
    dataset, baseline, bundle, results = run_anomaly_detection(
        database_path,
        contamination=contamination,
        mad_threshold=mad_threshold,
        include_downtime=include_downtime,
        period=period,
    )
    matches = results[results["shift_date"].eq(shift_date)]
    if period is not None:
        matches = matches[matches["period"].eq(period)]
    if matches.empty:
        raise ValueError(f"No OEE shift found for {shift_date} in the selected scope")
    if len(matches) > 1:
        raise ValueError("Multiple shifts match; specify period")
    row = matches.iloc[0]
    top_deviations = sorted(
        dataset.feature_names,
        key=lambda feature: abs(float(row[f"robust_z__{feature}"])),
        reverse=True,
    )[:5]
    return {
        "oee_shift_id": int(row["oee_shift_id"]),
        "period": row["period"],
        "shift_date": row["shift_date"],
        "feature_values": {
            feature: float(row[feature]) if pd.notna(row[feature]) else None
            for feature in dataset.feature_names
        },
        "statistical": {
            "anomaly": bool(row["statistical_anomaly"]),
            "score": float(row["statistical_anomaly_score"]),
            "threshold": baseline.threshold,
            "flagged_features": list(row["statistical_flagged_features"]),
            "explanation": row["statistical_explanation"],
        },
        "isolation_forest": {
            "anomaly": bool(row["isolation_forest_anomaly"]),
            "anomaly_score": float(row["isolation_forest_anomaly_score"]),
            "contamination": bundle.contamination,
        },
        "top_feature_deviations": [
            {
                "feature": feature,
                "value": float(row[feature]) if pd.notna(row[feature]) else None,
                "robust_z": float(row[f"robust_z__{feature}"]),
                "reference_median": baseline.medians[feature],
            }
            for feature in top_deviations
        ],
        "limitations": [
            "Unsupervised flags are not confirmed equipment failures.",
            "Feature deviations are associations and do not prove root cause.",
            *(
                [dataset.metadata["downtime_alignment"]["limitation"]]
                if include_downtime and dataset.metadata["downtime_alignment"]
                else []
            ),
        ],
    }
