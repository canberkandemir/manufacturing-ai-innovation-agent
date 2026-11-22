"""Deterministic Isolation Forest training, persistence, and inference."""

from __future__ import annotations

import os
import tempfile
from dataclasses import dataclass
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.ensemble import IsolationForest
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import RobustScaler

from .ml_features import ShiftFeatureDataset


@dataclass
class IsolationForestBundle:
    feature_names: tuple[str, ...]
    imputer: SimpleImputer
    scaler: RobustScaler
    model: IsolationForest
    contamination: float
    random_seed: int
    training_row_count: int
    training_start_date: str
    training_end_date: str
    sklearn_version: str


def _validate_contamination(contamination: float) -> float:
    value = float(contamination)
    if not 0 < value <= 0.5:
        raise ValueError("contamination must be greater than 0 and at most 0.5")
    return value


def _training_mask(
    dataset: ShiftFeatureDataset, train_end_date: str | None
) -> pd.Series:
    if train_end_date is None:
        return pd.Series(True, index=dataset.features.index)
    try:
        cutoff = pd.Timestamp(train_end_date)
    except ValueError as exc:
        raise ValueError("train_end_date must be a valid ISO date") from exc
    dates = pd.to_datetime(dataset.identifiers["shift_date"], errors="raise")
    return dates <= cutoff


def fit_isolation_forest(
    dataset: ShiftFeatureDataset,
    *,
    contamination: float = 0.08,
    random_seed: int = 42,
    train_end_date: str | None = None,
) -> IsolationForestBundle:
    contamination = _validate_contamination(contamination)
    if len(dataset.features) < 2:
        raise ValueError("Isolation Forest requires at least two shift records")
    mask = _training_mask(dataset, train_end_date)
    training = dataset.features.loc[mask, dataset.feature_names]
    if len(training) < 2:
        raise ValueError("Training window must contain at least two shift records")
    if training.isna().all(axis=0).any():
        missing = training.columns[training.isna().all(axis=0)].tolist()
        raise ValueError(f"Training features are entirely missing: {missing}")

    imputer = SimpleImputer(strategy="median", keep_empty_features=True)
    imputed = imputer.fit_transform(training)
    scaler = RobustScaler()
    transformed = scaler.fit_transform(imputed)
    model = IsolationForest(
        n_estimators=300,
        contamination=contamination,
        random_state=int(random_seed),
        max_samples="auto",
        n_jobs=1,
    )
    model.fit(transformed)
    dates = dataset.identifiers.loc[mask, "shift_date"].astype(str)
    return IsolationForestBundle(
        feature_names=tuple(dataset.feature_names),
        imputer=imputer,
        scaler=scaler,
        model=model,
        contamination=contamination,
        random_seed=int(random_seed),
        training_row_count=int(mask.sum()),
        training_start_date=str(dates.min()),
        training_end_date=str(dates.max()),
        sklearn_version=sklearn.__version__,
    )


def infer_isolation_forest(
    bundle: IsolationForestBundle, dataset: ShiftFeatureDataset
) -> pd.DataFrame:
    missing = set(bundle.feature_names) - set(dataset.features.columns)
    if missing:
        raise ValueError(f"Missing model features: {sorted(missing)}")
    ordered = dataset.features.loc[:, list(bundle.feature_names)]
    imputed = bundle.imputer.transform(ordered)
    transformed = bundle.scaler.transform(imputed)
    decision = bundle.model.decision_function(transformed)
    prediction = bundle.model.predict(transformed)
    raw_score = bundle.model.score_samples(transformed)
    output = dataset.identifiers.copy()
    output["isolation_forest_raw_score"] = raw_score.astype(float)
    output["isolation_forest_decision_function"] = decision.astype(float)
    output["isolation_forest_anomaly_score"] = (-decision).astype(float)
    output["isolation_forest_prediction"] = prediction.astype(int)
    output["isolation_forest_anomaly"] = prediction == -1
    return output


def fit_and_score_isolation_forest(
    dataset: ShiftFeatureDataset,
    *,
    contamination: float = 0.08,
    random_seed: int = 42,
    train_end_date: str | None = None,
) -> tuple[IsolationForestBundle, pd.DataFrame]:
    bundle = fit_isolation_forest(
        dataset,
        contamination=contamination,
        random_seed=random_seed,
        train_end_date=train_end_date,
    )
    return bundle, infer_isolation_forest(bundle, dataset)


def save_model_bundle(bundle: IsolationForestBundle, path: Path) -> None:
    """Atomically persist a trusted local model bundle.

    Joblib artifacts use pickle internally. Load only artifacts produced by this
    project and never accept an untrusted model file.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{path.name}.", suffix=".tmp", dir=path.parent
    )
    os.close(descriptor)
    temporary = Path(temporary_name)
    try:
        joblib.dump(bundle, temporary)
        temporary.replace(path)
    finally:
        if temporary.exists():
            temporary.unlink()


def load_model_bundle(path: Path) -> IsolationForestBundle:
    if not path.is_file():
        raise FileNotFoundError(f"Model artifact not found: {path}")
    bundle = joblib.load(path)
    if not isinstance(bundle, IsolationForestBundle):
        raise ValueError("Artifact is not a Manufacturing AI IsolationForestBundle")
    if not bundle.feature_names:
        raise ValueError("Model artifact contains no feature names")
    return bundle
