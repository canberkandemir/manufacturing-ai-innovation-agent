"""Reusable Plotly visualizations for Stage 2 analytics."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from .analytics import analyze_downtime, compare_lss_periods, load_downtime_events, load_oee_records


PERIOD_LABELS = {"before_lss": "Before LSS", "after_lss": "After LSS"}
COLORS = {"Before LSS": "#355C7D", "After LSS": "#F28E2B"}


def _style(figure: go.Figure, title: str) -> go.Figure:
    figure.update_layout(
        title={"text": title, "x": 0.02, "xanchor": "left"},
        template="plotly_white",
        font={"family": "Arial, sans-serif", "size": 13},
        legend_title_text="",
        margin={"l": 70, "r": 50, "t": 80, "b": 70},
        hovermode="closest",
    )
    return figure


def _write(figure: go.Figure, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    figure.write_html(path, include_plotlyjs="cdn", full_html=True)
    return path


def plot_oee_trends(database_path: Path, output_path: Path) -> Path:
    frame = load_oee_records(database_path)
    frame["period_label"] = frame["period"].map(PERIOD_LABELS)
    frame["shift_date"] = pd.to_datetime(frame["shift_date"])
    figure = px.line(
        frame,
        x="shift_date",
        y="oee",
        color="period_label",
        markers=True,
        color_discrete_map=COLORS,
        labels={"shift_date": "Shift date", "oee": "Reported OEE (ratio)", "period_label": "Period"},
    )
    figure.update_yaxes(tickformat=".0%", rangemode="tozero")
    return _write(_style(figure, "Reported Line-Level OEE by Shift"), output_path)


def plot_component_comparison(database_path: Path, output_path: Path) -> Path:
    frame = load_oee_records(database_path)
    means = frame.groupby("period")[["availability", "performance", "quality"]].mean().reset_index()
    long = means.melt(id_vars="period", var_name="metric", value_name="mean_ratio")
    long["period_label"] = long["period"].map(PERIOD_LABELS)
    long["metric"] = long["metric"].str.title()
    figure = px.bar(
        long,
        x="metric",
        y="mean_ratio",
        color="period_label",
        barmode="group",
        text_auto=".1%",
        color_discrete_map=COLORS,
        labels={"metric": "Shift-level KPI", "mean_ratio": "Arithmetic mean (ratio)", "period_label": "Period"},
    )
    figure.update_yaxes(tickformat=".0%", rangemode="tozero")
    return _write(_style(figure, "Average Availability, Performance, and Quality"), output_path)


def plot_downtime_pareto(database_path: Path, output_path: Path) -> Path:
    analysis = analyze_downtime(database_path, group_by="stop_reason")
    frame = pd.DataFrame(analysis["records"])
    figure = make_subplots(specs=[[{"secondary_y": True}]])
    figure.add_bar(
        x=frame["stop_reason"],
        y=frame["total_duration_minutes"],
        name="Downtime minutes",
        marker_color="#4E79A7",
        secondary_y=False,
    )
    figure.add_scatter(
        x=frame["stop_reason"],
        y=frame["cumulative_duration_percentage"],
        name="Cumulative share",
        mode="lines+markers",
        line={"color": "#E15759", "width": 3},
        secondary_y=True,
    )
    figure.update_xaxes(title_text="Stop reason", tickangle=-45)
    figure.update_yaxes(title_text="Total duration (minutes)", secondary_y=False)
    figure.update_yaxes(title_text="Cumulative duration share", ticksuffix="%", range=[0, 105], secondary_y=True)
    return _write(_style(figure, "Downtime Pareto by Stop Reason"), output_path)


def plot_downtime_locations(database_path: Path, output_path: Path) -> Path:
    analysis = analyze_downtime(database_path, group_by="stop_location", top_n=15)
    frame = pd.DataFrame(analysis["records"]).sort_values("total_duration_minutes")
    figure = px.bar(
        frame,
        x="total_duration_minutes",
        y="stop_location",
        orientation="h",
        color="event_count",
        color_continuous_scale="Blues",
        labels={
            "total_duration_minutes": "Total duration (minutes)",
            "stop_location": "Stop location",
            "event_count": "Events",
        },
    )
    return _write(_style(figure, "Top Stop Locations by Downtime Duration"), output_path)


def plot_planned_unplanned(database_path: Path, output_path: Path) -> Path:
    frame = load_downtime_events(database_path)
    grouped = frame.groupby(["period", "stop_type"], as_index=False)["stop_duration_minutes"].sum()
    grouped["period_label"] = grouped["period"].map(PERIOD_LABELS)
    figure = px.bar(
        grouped,
        x="stop_type",
        y="stop_duration_minutes",
        color="period_label",
        barmode="group",
        color_discrete_map=COLORS,
        labels={
            "stop_type": "Source stop type",
            "stop_duration_minutes": "Total duration (minutes)",
            "period_label": "Period",
        },
    )
    figure.update_xaxes(tickangle=-20)
    return _write(_style(figure, "Planned and Unplanned Downtime by Source Classification"), output_path)


def plot_lss_kpi_comparison(database_path: Path, output_path: Path) -> Path:
    comparison = compare_lss_periods(database_path)
    wanted = {
        "average_reported_oee": "Reported OEE",
        "average_availability": "Availability",
        "average_performance": "Performance",
        "average_quality": "Quality",
    }
    rows: list[dict[str, Any]] = []
    for item in comparison["comparisons"]:
        if item["metric"] not in wanted:
            continue
        for period in ("before_lss", "after_lss"):
            rows.append(
                {
                    "metric": wanted[item["metric"]],
                    "period": PERIOD_LABELS[period],
                    "ratio": item[period],
                }
            )
    frame = pd.DataFrame(rows)
    figure = px.bar(
        frame,
        x="metric",
        y="ratio",
        color="period",
        barmode="group",
        text_auto=".1%",
        color_discrete_map=COLORS,
        labels={"metric": "Shift-level KPI", "ratio": "Arithmetic mean (ratio)", "period": "Period"},
    )
    figure.update_yaxes(tickformat=".0%", rangemode="tozero")
    return _write(_style(figure, "Observed Before/After LSS KPI Comparison"), output_path)


def generate_all_plots(database_path: Path, output_dir: Path) -> dict[str, str]:
    builders = {
        "oee_trends": plot_oee_trends,
        "apq_comparison": plot_component_comparison,
        "downtime_pareto": plot_downtime_pareto,
        "downtime_by_location": plot_downtime_locations,
        "planned_vs_unplanned": plot_planned_unplanned,
        "lss_kpi_comparison": plot_lss_kpi_comparison,
    }
    return {
        name: str(builder(database_path, output_dir / f"{name}.html"))
        for name, builder in builders.items()
    }
