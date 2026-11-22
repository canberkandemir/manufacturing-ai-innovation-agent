"""Robust statistical anomaly baseline using median-centered feature deviations."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

from .ml_features import ShiftFeatureDataset


MAD_NORMALIZATION = 0.6744897501960817


@dataclass(frozen=True)
class RobustBaseline:
    feature_names: tuple[str, ...]
    medians: dict[str, float]
    scales: dict[str, float]
    scale_methods: dict[str, str]
    threshold: float


def fit_robust_baseline(
    features: pd.DataFrame, *, threshold: float = 3.5
) -> RobustBaseline:
    if threshold <= 0:
        raise ValueError("threshold must be positive")
    if features.empty:
        raise ValueError("At least one feature row is required")
    medians: dict[str, float] = {}
    scales: dict[str, float] = {}
    methods: dict[str, str] = {}
    for column in features.columns:
        values = pd.to_numeric(features[column], errors="coerce")
        median = float(values.median()) if values.notna().any() else 0.0
        clean = values.fillna(median).astype(float)
        mad = float(np.median(np.abs(clean - median)))
        if mad > 1e-12:
            scale = mad / MAD_NORMALIZATION
            method = "mad"
        else:
            q1, q3 = clean.quantile([0.25, 0.75])
            iqr = float(q3 - q1)
            if iqr > 1e-12:
                scale = iqr / 1.349
                method = "iqr_fallback"
            else:
                standard_deviation = float(clean.std(ddof=0))
                if standard_deviation > 1e-12:
                    scale = standard_deviation
                    method = "std_fallback"
                else:
                    scale = 0.0
                    method = "constant"
        medians[column] = median
        scales[column] = scale
        methods[column] = method
    return RobustBaseline(
        feature_names=tuple(features.columns),
        medians=medians,
        scales=scales,
        scale_methods=methods,
        threshold=float(threshold),
    )


def score_robust_baseline(
    baseline: RobustBaseline, dataset: ShiftFeatureDataset
) -> pd.DataFrame:
    missing = set(baseline.feature_names) - set(dataset.features.columns)
    if missing:
        raise ValueError(f"Missing baseline features: {sorted(missing)}")
    scored = dataset.identifiers.copy()
    z_columns: list[str] = []
    for feature in baseline.feature_names:
        values = pd.to_numeric(dataset.features[feature], errors="coerce").fillna(
            baseline.medians[feature]
        )
        scale = baseline.scales[feature]
        z = (values - baseline.medians[feature]) / scale if scale > 0 else values * 0.0
        column = f"robust_z__{feature}"
        scored[column] = z.astype(float)
        z_columns.append(column)

    absolute = scored[z_columns].abs()
    scored["statistical_anomaly_score"] = absolute.max(axis=1).fillna(0.0)
    scored["statistical_anomaly"] = (
        scored["statistical_anomaly_score"] >= baseline.threshold
    )
    flagged: list[list[str]] = []
    explanations: list[str] = []
    for row_index in scored.index:
        row_flags = [
            feature
            for feature in baseline.feature_names
            if abs(scored.at[row_index, f"robust_z__{feature}"]) >= baseline.threshold
        ]
        flagged.append(row_flags)
        ranked = sorted(
            baseline.feature_names,
            key=lambda feature: abs(scored.at[row_index, f"robust_z__{feature}"]),
            reverse=True,
        )
        evidence = []
        for feature in (row_flags or ranked[:3]):
            z_value = float(scored.at[row_index, f"robust_z__{feature}"])
            direction = "above" if z_value > 0 else "below" if z_value < 0 else "at"
            observed = dataset.features.at[row_index, feature]
            evidence.append(
                f"{feature}={observed:.6g}, {abs(z_value):.2f} robust scale units {direction} median"
            )
        explanations.append("; ".join(evidence) if evidence else "No variable deviation available")
    scored["statistical_flagged_features"] = flagged
    scored["statistical_explanation"] = explanations
    return scored


def detect_statistical_anomalies(
    dataset: ShiftFeatureDataset, *, threshold: float = 3.5
) -> tuple[RobustBaseline, pd.DataFrame]:
    baseline = fit_robust_baseline(dataset.features, threshold=threshold)
    return baseline, score_robust_baseline(baseline, dataset)


def baseline_metadata(baseline: RobustBaseline) -> dict[str, Any]:
    return {
        "threshold": baseline.threshold,
        "feature_names": list(baseline.feature_names),
        "medians": baseline.medians,
        "scales": baseline.scales,
        "scale_methods": baseline.scale_methods,
    }
