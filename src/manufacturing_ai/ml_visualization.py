"""Interactive Stage 4 anomaly-detection visualizations."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go


PERIOD_LABELS = {"before_lss": "Before LSS", "after_lss": "After LSS"}


def _write(figure: go.Figure, path: Path, title: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    figure.update_layout(
        title={"text": title, "x": 0.02},
        template="plotly_white",
        font={"family": "Arial, sans-serif", "size": 13},
        margin={"l": 70, "r": 50, "t": 80, "b": 70},
    )
    figure.write_html(path, include_plotlyjs="cdn", full_html=True)
    return path


def generate_anomaly_plots(results: pd.DataFrame, output_dir: Path) -> list[Path]:
    """Generate the five requested reusable Stage 4 plots."""
    frame = results.copy()
    frame["period_label"] = frame["period"].map(PERIOD_LABELS)
    frame["shift_date"] = pd.to_datetime(frame["shift_date"])
    frame["method_label"] = frame["method_count"].map(
        {0: "Not flagged", 1: "One method", 2: "Both methods"}
    )

    paths: list[Path] = []
    score = px.histogram(
        frame,
        x="isolation_forest_anomaly_score",
        color="period_label",
        barmode="overlay",
        opacity=0.7,
        labels={"isolation_forest_anomaly_score": "Isolation Forest anomaly score"},
    )
    paths.append(_write(score, output_dir / "anomaly_score_distribution.html", "Anomaly Score Distribution"))

    timeline = px.line(
        frame,
        x="shift_date",
        y="oee",
        color="period_label",
        markers=True,
        labels={"shift_date": "Shift date", "oee": "Reported OEE", "period_label": "Period"},
    )
    flagged = frame[frame["any_method_anomaly"]]
    timeline.add_trace(
        go.Scatter(
            x=flagged["shift_date"],
            y=flagged["oee"],
            mode="markers",
            marker={"symbol": "diamond", "size": 13, "color": "crimson"},
            name="Flagged by ≥1 method",
            text=flagged["method_label"],
        )
    )
    timeline.update_yaxes(tickformat=".0%")
    paths.append(_write(timeline, output_dir / "oee_anomaly_timeline.html", "Reported OEE and Anomaly Flags"))

    comparison = pd.DataFrame(
        {
            "method": ["Robust statistical", "Isolation Forest", "Both", "Either"],
            "count": [
                int(frame["statistical_anomaly"].sum()),
                int(frame["isolation_forest_anomaly"].sum()),
                int(frame["consensus_anomaly"].sum()),
                int(frame["any_method_anomaly"].sum()),
            ],
        }
    )
    figure = px.bar(comparison, x="method", y="count", text_auto=True)
    paths.append(_write(figure, output_dir / "anomaly_method_comparison.html", "Detected Anomalies by Method"))

    z_columns = [column for column in frame if column.startswith("robust_z__")]
    deviations = frame.loc[frame["any_method_anomaly"], ["shift_date", *z_columns]].melt(
        id_vars="shift_date", var_name="feature", value_name="robust_z"
    )
    deviations["feature"] = deviations["feature"].str.removeprefix("robust_z__")
    deviations["absolute_robust_z"] = deviations["robust_z"].abs()
    deviations = deviations.sort_values("absolute_robust_z", ascending=False).head(40)
    figure = px.bar(
        deviations,
        x="absolute_robust_z",
        y="feature",
        color="shift_date",
        orientation="h",
        labels={"absolute_robust_z": "Absolute robust deviation", "feature": "Feature"},
    )
    paths.append(_write(figure, output_dir / "anomaly_feature_deviations.html", "Largest Feature Deviations Among Flagged Shifts"))

    period = (
        frame.groupby("period_label", as_index=False)
        .agg(shifts=("oee_shift_id", "size"), anomalies=("any_method_anomaly", "sum"))
    )
    period["anomaly_rate"] = period["anomalies"] / period["shifts"]
    figure = px.bar(
        period,
        x="period_label",
        y="anomaly_rate",
        text=period["anomaly_rate"].map(lambda value: f"{value:.1%}"),
        labels={"period_label": "Period", "anomaly_rate": "Flagged by either method / shifts"},
    )
    figure.update_yaxes(tickformat=".0%")
    paths.append(_write(figure, output_dir / "anomaly_by_period.html", "Anomaly Signals by LSS Period"))
    return paths
