"""Stage 4 tests use explicitly synthetic features and databases."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from manufacturing_ai.ml_analysis import compare_anomaly_methods, run_anomaly_detection
from manufacturing_ai.ml_features import ShiftFeatureDataset, build_shift_features
from manufacturing_ai.ml_isolation import (
    fit_and_score_isolation_forest,
    fit_isolation_forest,
    infer_isolation_forest,
    load_model_bundle,
    save_model_bundle,
)
from manufacturing_ai.ml_statistical import detect_statistical_anomalies, fit_robust_baseline


def _dataset(rows: int = 30) -> ShiftFeatureDataset:
    identifiers = pd.DataFrame(
        {
            "oee_shift_id": range(1, rows + 1),
            "period": ["before_lss"] * rows,
            "shift_date": pd.date_range("2025-01-01", periods=rows).strftime("%Y-%m-%d"),
            "source_file_id": [1] * rows,
            "source_row_number": range(2, rows + 2),
        }
    )
    x = np.linspace(0, 1, rows)
    features = pd.DataFrame(
        {
            "oee": 0.6 + x * 0.1,
            "availability": 0.7 + x * 0.1,
            "performance": 0.9 + x * 0.05,
            "quality": np.full(rows, 0.98),
        }
    )
    features.loc[rows - 1, ["oee", "availability", "performance"]] = [0.1, 0.2, 1.2]
    return ShiftFeatureDataset(identifiers, features, {"synthetic_fixture": True})


def test_feature_engineering_preserves_values_and_date_alignment(analytics_database) -> None:
    core = build_shift_features(analytics_database)
    assert len(core.features) == 3
    assert core.metadata["performance_above_one_count"] == 1
    assert core.features["performance"].max() == 1.1
    assert "downtime_event_count" not in core.features

    aligned = build_shift_features(analytics_database, include_downtime=True)
    assert aligned.metadata["downtime_alignment"]["matched_oee_dates"] == 3
    assert aligned.features["downtime_event_count"].tolist() == [2, 1, 2]
    assert aligned.features["total_downtime_minutes"].tolist() == [30, 30, 43]


def test_statistical_baseline_handles_missing_constant_and_zero_mad() -> None:
    dataset = _dataset(12)
    dataset.features["constant"] = 5.0
    dataset.features.loc[2, "oee"] = np.nan
    baseline, scored = detect_statistical_anomalies(dataset, threshold=3.5)
    assert baseline.scale_methods["constant"] == "constant"
    assert baseline.scales["constant"] == 0
    assert scored["robust_z__constant"].eq(0).all()
    assert np.isfinite(scored["statistical_anomaly_score"]).all()
    assert bool(scored.iloc[-1]["statistical_anomaly"])
    assert "oee" in scored.iloc[-1]["statistical_flagged_features"]


def test_small_dataset_requirements_are_explicit() -> None:
    one = _dataset(2)
    one.identifiers = one.identifiers.iloc[:1].copy()
    one.features = one.features.iloc[:1].copy()
    baseline = fit_robust_baseline(one.features)
    assert baseline.feature_names
    with pytest.raises(ValueError, match="at least two"):
        fit_isolation_forest(one)


def test_isolation_forest_is_reproducible_and_scores_predictions() -> None:
    dataset = _dataset()
    first_bundle, first = fit_and_score_isolation_forest(
        dataset, contamination=0.1, random_seed=42
    )
    second_bundle, second = fit_and_score_isolation_forest(
        dataset, contamination=0.1, random_seed=42
    )
    assert first_bundle.random_seed == second_bundle.random_seed == 42
    np.testing.assert_allclose(
        first["isolation_forest_anomaly_score"],
        second["isolation_forest_anomaly_score"],
    )
    assert first["isolation_forest_prediction"].isin([-1, 1]).all()
    assert first["isolation_forest_anomaly"].sum() == 3
    assert first.iloc[-1]["isolation_forest_anomaly"]


def test_model_round_trip_and_inference(tmp_path) -> None:
    dataset = _dataset()
    bundle, expected = fit_and_score_isolation_forest(dataset, contamination=0.1)
    path = tmp_path / "trusted-model.joblib"
    save_model_bundle(bundle, path)
    loaded = load_model_bundle(path)
    actual = infer_isolation_forest(loaded, dataset)
    np.testing.assert_allclose(
        expected["isolation_forest_anomaly_score"],
        actual["isolation_forest_anomaly_score"],
    )
    assert expected["isolation_forest_prediction"].equals(
        actual["isolation_forest_prediction"]
    )


def test_time_window_preprocessing_prevents_future_leakage() -> None:
    original = _dataset(20)
    original.features.loc[3, "oee"] = np.nan
    changed = ShiftFeatureDataset(
        original.identifiers.copy(), original.features.copy(), original.metadata.copy()
    )
    changed.features.loc[10:, "oee"] = 1000.0
    first = fit_isolation_forest(original, train_end_date="2025-01-10")
    second = fit_isolation_forest(changed, train_end_date="2025-01-10")
    np.testing.assert_allclose(first.imputer.statistics_, second.imputer.statistics_)
    np.testing.assert_allclose(first.scaler.center_, second.scaler.center_)
    assert first.training_row_count == second.training_row_count == 10


def test_combined_detection_and_unsupervised_comparison(analytics_database) -> None:
    _dataset_value, _baseline, _bundle, results = run_anomaly_detection(
        analytics_database, contamination=0.34, mad_threshold=2.0
    )
    comparison = compare_anomaly_methods(results)
    assert len(results) == 3
    assert comparison["ground_truth_available"] is False
    assert comparison["accuracy_metrics_reported"] is False
    assert 0 <= comparison["method_jaccard_agreement"] <= 1
