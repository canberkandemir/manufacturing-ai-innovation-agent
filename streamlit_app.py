"""Local Streamlit entry point for the Manufacturing AI Innovation Agent."""

from __future__ import annotations

import os
from datetime import date
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

from manufacturing_ai.agent_config import AgentConfigurationError, AgentSettings
from manufacturing_ai.agent_core import AgentExecutionError, ManufacturingAgentService
from manufacturing_ai.dashboard import (
    DashboardDataError,
    artifact_status,
    category_options,
    custom_idea_scenario,
    dashboard_anomalies,
    dashboard_innovation,
    dashboard_overview,
    dashboard_production,
    date_bounds,
    run_agent_question,
    validate_dashboard_database,
)


APP_TITLE = "Manufacturing AI Innovation Agent"
NAVIGATION = (
    "Manufacturing Overview",
    "Production Analytics",
    "Anomaly Detection",
    "Improvement Opportunities",
    "AI Agent Chat",
)
PERIOD_LABELS = {None: "All periods", "before_lss": "Before LSS", "after_lss": "After LSS"}


st.set_page_config(
    page_title=APP_TITLE,
    page_icon="◈",
    layout="wide",
    initial_sidebar_state="expanded",
)


st.markdown(
    """
    <style>
    :root { --ink: #102a43; --accent: #007f73; --warm: #f59e0b; }
    .stApp { background: linear-gradient(180deg, #f7fafc 0%, #ffffff 42%); }
    .block-container { max-width: 1440px; padding-top: 1.6rem; padding-bottom: 3rem; }
    h1, h2, h3 { color: var(--ink); letter-spacing: -0.02em; }
    [data-testid="stMetric"] { background: white; border: 1px solid #d9e2ec; border-radius: 14px; padding: 1rem; box-shadow: 0 6px 20px rgba(16,42,67,.05); }
    [data-testid="stSidebar"] { background: #102a43; }
    [data-testid="stSidebar"] * { color: #f0f4f8; }
    .evidence-card { background: white; border: 1px solid #d9e2ec; border-left: 5px solid #007f73; border-radius: 12px; padding: 1rem 1.1rem; margin: .5rem 0 1rem; }
    .caption-chip { display:inline-block; padding:.2rem .55rem; margin-right:.35rem; border-radius:999px; background:#e6fffa; color:#00665d; font-size:.82rem; font-weight:600; }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_data(show_spinner=False)
def _validate(path: str) -> dict:
    return validate_dashboard_database(Path(path))


@st.cache_data(show_spinner=False)
def _bounds(path: str) -> tuple[str, str]:
    return date_bounds(Path(path))


@st.cache_data(show_spinner="Calculating manufacturing analytics…")
def _overview(path: str, period: str | None, start: str, end: str) -> dict:
    return dashboard_overview(
        Path(path), period=period, start_date=start, end_date=end
    )


@st.cache_data(show_spinner="Loading filtered production records…")
def _production(
    path: str,
    period: str | None,
    start: str,
    end: str,
    stop_type: str | None,
    stop_reason: str | None,
    stop_location: str | None,
) -> dict:
    return dashboard_production(
        Path(path),
        period=period,
        start_date=start,
        end_date=end,
        stop_type=stop_type,
        stop_reason=stop_reason,
        stop_location=stop_location,
    )


@st.cache_data(show_spinner=False)
def _categories(path: str) -> dict[str, list[str]]:
    return category_options(Path(path))


@st.cache_data(show_spinner="Scoring shifts with the Stage 4 models…")
def _anomalies(path: str) -> dict:
    return dashboard_anomalies(Path(path))


@st.cache_data(show_spinner="Building the evidence-based opportunity backlog…")
def _innovation(path: str) -> dict:
    return dashboard_innovation(Path(path))


def _ratio(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.1%}"


def _number(value: float | int | None, digits: int = 1) -> str:
    return "n/a" if value is None else f"{value:,.{digits}f}"


def _header(title: str, subtitle: str) -> None:
    st.title(title)
    st.caption(subtitle)


def _render_overview(path: Path, period: str | None, start: str, end: str) -> None:
    _header(
        "Manufacturing Overview",
        "Source-reported line-level performance. Before/after differences are observational, not causal effects.",
    )
    data = _overview(str(path), period, start, end)
    kpi = data["kpi"]
    metrics = kpi["shift_level_kpis"]
    columns = st.columns(6)
    columns[0].metric("Reported OEE", _ratio(metrics["oee"]["mean"]))
    columns[1].metric("Availability", _ratio(metrics["availability"]["mean"]))
    columns[2].metric("Performance", _ratio(metrics["performance"]["mean"]))
    columns[3].metric("Quality", _ratio(metrics["quality"]["mean"]))
    columns[4].metric("Downtime", f"{_number(kpi['downtime']['total_duration_minutes'])} min")
    columns[5].metric("Selected shifts", f"{kpi['oee_shift_count']:,}")

    left, right = st.columns((1.7, 1))
    trends = data["trends"].copy()
    if trends.empty:
        left.info("No OEE shifts match the selected filters.")
    else:
        trends["shift_date"] = pd.to_datetime(trends["shift_date"])
        trends["period_label"] = trends["period"].map(
            {"before_lss": "Before LSS", "after_lss": "After LSS"}
        )
        figure = px.line(
            trends,
            x="shift_date",
            y="oee",
            color="period_label",
            markers=True,
            labels={"shift_date": "Shift date", "oee": "Reported OEE", "period_label": "Period"},
            title="Reported OEE trend",
        )
        figure.update_yaxes(tickformat=".0%")
        left.plotly_chart(figure, width="stretch")

    comparison = pd.DataFrame(data["comparison"]["comparisons"])
    selected = comparison[
        comparison["metric"].isin(
            ["average_reported_oee", "average_availability", "average_performance", "average_quality", "downtime_minutes_per_shift"]
        )
    ].copy()
    selected["metric"] = selected["metric"].str.replace("_", " ").str.title()
    right.subheader("Before / after LSS")
    right.dataframe(
        selected[["metric", "before_lss", "after_lss", "relative_change_percent"]],
        hide_index=True,
        width="stretch",
    )
    right.caption("Reported ratios and normalized downtime are shown separately. Periods have different dates and exposures.")

    pareto, locations = st.columns(2)
    reason_frame = pd.DataFrame(data["downtime_reasons"]["records"])
    if not reason_frame.empty:
        figure = px.bar(
            reason_frame,
            x="total_duration_minutes",
            y="stop_reason",
            orientation="h",
            labels={"total_duration_minutes": "Minutes", "stop_reason": "Stop reason"},
            title="Downtime Pareto — top reasons",
        )
        figure.update_yaxes(categoryorder="total ascending")
        pareto.plotly_chart(figure, width="stretch")
    location_frame = pd.DataFrame(data["stop_locations"]["records"])
    if not location_frame.empty:
        figure = px.bar(
            location_frame,
            x="total_duration_minutes",
            y="stop_location",
            orientation="h",
            labels={"total_duration_minutes": "Minutes", "stop_location": "Stop location"},
            title="Downtime by stop location",
        )
        figure.update_yaxes(categoryorder="total ascending")
        locations.plotly_chart(figure, width="stretch")


def _render_production(path: Path, period: str | None, start: str, end: str) -> None:
    _header(
        "Production Analytics",
        "Filter source downtime classifications without changing reported OEE or merging planned and unplanned stops.",
    )
    options = _categories(str(path))
    filters = st.columns(3)
    stop_type = filters[0].selectbox("Stop type", ["All", *options["stop_type"]])
    stop_reason = filters[1].selectbox("Stop reason", ["All", *options["stop_reason"]])
    stop_location = filters[2].selectbox("Stop location", ["All", *options["stop_location"]])
    data = _production(
        str(path),
        period,
        start,
        end,
        None if stop_type == "All" else stop_type,
        None if stop_reason == "All" else stop_reason,
        None if stop_location == "All" else stop_location,
    )
    kpi = data["kpi"]
    columns = st.columns(4)
    columns[0].metric("Matching events", f"{kpi['downtime']['event_count']:,}")
    columns[1].metric("Event minutes", _number(kpi["downtime"]["total_duration_minutes"]))
    columns[2].metric("Minutes / selected shift", _number(kpi["downtime"]["duration_minutes_per_shift"]))
    columns[3].metric("Good quantity / shift", _number(kpi["production_quantities"]["good_quantity_per_shift"], 0))
    if data["downtime_events"].empty:
        st.info("No downtime events match these filters. Broaden the date or category selection.")
        return
    left, right = st.columns(2)
    reasons = pd.DataFrame(data["by_reason"]["records"]).head(15)
    locations = pd.DataFrame(data["by_location"]["records"]).head(15)
    left.plotly_chart(
        px.bar(reasons, x="total_duration_minutes", y="stop_reason", orientation="h", title="Filtered reasons"),
        width="stretch",
    )
    right.plotly_chart(
        px.bar(locations, x="total_duration_minutes", y="stop_location", orientation="h", title="Filtered locations"),
        width="stretch",
    )
    with st.expander("Inspect matching source events"):
        st.dataframe(
            data["downtime_events"][
                ["downtime_event_id", "period", "event_date", "stop_type", "stop_reason", "stop_location", "stop_duration_minutes"]
            ],
            hide_index=True,
            width="stretch",
        )


def _render_anomalies(path: Path) -> None:
    _header(
        "Anomaly Detection",
        "Unsupervised flags are investigation signals—not confirmed equipment failures, labels, or root causes.",
    )
    data = _anomalies(str(path))
    counts = data["counts"]
    columns = st.columns(4)
    columns[0].metric("Robust flags", counts["statistical"])
    columns[1].metric("Isolation Forest", counts["isolation_forest"])
    columns[2].metric("Consensus", counts["consensus"])
    columns[3].metric("Either method", counts["either"])
    results = data["results"].copy()
    results["shift_date"] = pd.to_datetime(results["shift_date"])
    timeline = px.scatter(
        results,
        x="shift_date",
        y="oee",
        color="method_count",
        size=results["isolation_forest_anomaly_score"].rank().clip(lower=1),
        hover_data=["period", "statistical_anomaly", "isolation_forest_anomaly", "consensus_anomaly"],
        title="OEE timeline and anomaly-method count",
        labels={"oee": "Reported OEE", "shift_date": "Shift date", "method_count": "Methods"},
    )
    timeline.update_yaxes(tickformat=".0%")
    st.plotly_chart(timeline, width="stretch")
    flagged = results[results["any_method_anomaly"]].sort_values(
        ["method_count", "isolation_forest_anomaly_score"], ascending=False
    )
    st.dataframe(
        flagged[
            ["oee_shift_id", "period", "shift_date", "oee", "statistical_anomaly_score", "isolation_forest_anomaly_score", "statistical_anomaly", "isolation_forest_anomaly", "consensus_anomaly"]
        ],
        hide_index=True,
        width="stretch",
    )
    labels = {
        f"{row.shift_date.date()} · {row.period} · ID {int(row.oee_shift_id)}": int(row.oee_shift_id)
        for row in flagged.itertuples()
    }
    if labels:
        selected_label = st.selectbox("Inspect an anomalous shift", list(labels))
        row = results[results["oee_shift_id"].eq(labels[selected_label])].iloc[0]
        st.markdown(
            f"<div class='evidence-card'><span class='caption-chip'>Observed shift</span> "
            f"<b>{row['shift_date'].date()}</b> · OEE {_ratio(row['oee'])}<br>"
            f"{row['statistical_explanation']}</div>",
            unsafe_allow_html=True,
        )
        deviation_rows = [
            {"feature": feature, "robust_z": float(row[f"robust_z__{feature}"]), "value": row[feature]}
            for feature in data["feature_names"]
        ]
        deviations = pd.DataFrame(deviation_rows).sort_values(
            "robust_z", key=lambda series: series.abs(), ascending=False
        ).head(8)
        st.plotly_chart(
            px.bar(
                deviations,
                x="robust_z",
                y="feature",
                orientation="h",
                color="robust_z",
                color_continuous_scale="RdBu",
                title="Largest robust feature deviations",
            ),
            width="stretch",
        )


def _render_innovation(path: Path) -> None:
    _header(
        "Improvement Opportunities",
        "Verified observations support hypotheses and validation plans. Rankings are investigation priorities, not ROI or guaranteed impact.",
    )
    data = _innovation(str(path))
    ideas = data["ideas"]
    st.metric("Evidence-supported backlog", len(ideas))
    st.dataframe(
        pd.DataFrame(
            [
                {
                    "rank": item["priority_rank"],
                    "idea_id": item["idea_id"],
                    "opportunity": item["title"],
                    "score": item["priority_score"],
                    "confidence": item["confidence"],
                }
                for item in ideas
            ]
        ),
        hide_index=True,
        width="stretch",
    )
    labels = {f"#{item['priority_rank']} · {item['title']}": item for item in ideas}
    selected_label = st.selectbox("Review a proposal", list(labels))
    idea = labels[selected_label]
    st.markdown(
        f"<div class='evidence-card'><span class='caption-chip'>Verified observation</span>"
        f"<h3>{idea['title']}</h3>"
        f"<b>Hypothesis:</b> {idea['improvement_hypothesis']['statement']}<br><br>"
        f"<b>Intervention to validate:</b> {idea['suggested_operational_intervention']['statement']}</div>",
        unsafe_allow_html=True,
    )
    evidence, considerations = st.columns(2)
    evidence.subheader("Numerical evidence")
    evidence.dataframe(pd.DataFrame(idea["supporting_numerical_evidence"]), hide_index=True, width="stretch")
    considerations.subheader("Implementation considerations")
    for item in idea["potential_risks_and_limitations"]:
        considerations.markdown(f"- {item}")
    scenario = idea.get("scenario_analysis")
    if scenario:
        st.subheader("Hypothetical downtime scenario")
        reduction = st.slider("Selected reduction (%)", min_value=0, max_value=50, value=10, step=1)
        calculated = custom_idea_scenario(path, idea, reduction)
        row = calculated["scenarios"][0]
        columns = st.columns(3)
        columns[0].metric("Historical baseline", f"{calculated['baseline_duration_minutes']:,.1f} min")
        columns[1].metric("Hypothetical minutes", f"{row['theoretical_minutes_saved']:,.2f}")
        columns[2].metric("Arithmetic remainder", f"{row['remaining_minutes']:,.2f} min")
        st.warning("This is proportional arithmetic—not a prediction, measured benefit, OEE improvement, financial saving, or implementation recommendation.")
    with st.expander("Validation plan", expanded=True):
        plan = data["validation_plans"][idea["idea_id"]]
        st.markdown(f"**Hypothesis:** {plan['hypothesis']['statement']}")
        st.markdown(f"**Comparison:** {plan['comparison_methodology']}")
        st.markdown(f"**Success criteria:** {plan['success_criteria']}")
        st.markdown("**Potential confounders:** " + ", ".join(plan["potential_confounders"]))
        st.caption(plan["causal_claim_policy"])


def _render_chat(path: Path) -> None:
    _header(
        "AI Agent Chat",
        "Live OpenAI Agent answers use the same read-only analytics, anomaly, and innovation tools shown in the dashboards.",
    )
    if "agent_messages" not in st.session_state:
        st.session_state.agent_messages = []
    settings = AgentSettings.from_environment().with_overrides(database_path=path)
    with st.expander("Agent configuration and limits"):
        model = st.text_input("Model", value=settings.model, help="Configured locally; no credential is displayed.")
        max_turns = st.slider("Maximum model turns", 2, 12, settings.max_turns)
        max_tools = st.slider("Maximum tool calls", 1, 20, settings.max_tool_calls)
    api_available = bool(os.environ.get("OPENAI_API_KEY", "").strip())
    if not api_available:
        st.info(
            "OPENAI_API_KEY is not configured. Deterministic dashboards remain fully available. "
            "Copy .env.example to .env and set the key to enable live chat; no mocked response is shown here."
        )
    for message in st.session_state.agent_messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
            if message.get("details"):
                with st.expander("Evidence, limitations, and tool execution"):
                    st.json(message["details"])
    prompt = st.chat_input("Ask about KPIs, downtime, anomalies, opportunities, or validation plans", disabled=not api_available)
    if prompt:
        st.session_state.agent_messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)
        try:
            selected = settings.with_overrides(
                model=model, max_turns=max_turns, max_tool_calls=max_tools
            )
            with st.spinner("The Agent is selecting read-only evidence tools…"):
                result = run_agent_question(ManufacturingAgentService(selected), prompt)
            answer = result["answer"]
            details = {
                "supporting_numerical_evidence": answer["supporting_numerical_evidence"],
                "tools_used": answer["tools_used"],
                "important_observations": answer["important_observations"],
                "limitations_and_uncertainty": answer["limitations_and_uncertainty"],
                "suggested_next_analytical_steps": answer["suggested_next_analytical_steps"],
                "execution_steps": result["execution_steps"],
                "usage": result["usage"],
            }
            st.session_state.agent_messages.append(
                {"role": "assistant", "content": answer["direct_answer"], "details": details}
            )
            st.rerun()
        except (AgentConfigurationError, AgentExecutionError, RuntimeError) as exc:
            st.error(f"Agent request could not be completed: {exc}")


def main() -> None:
    st.sidebar.markdown("## ◈ Manufacturing AI")
    st.sidebar.caption("Decision support · local read-only application")
    database_text = st.sidebar.text_input(
        "SQLite database", value=os.environ.get("MANUFACTURING_DATABASE_PATH", "data/processed/manufacturing.sqlite")
    )
    database_path = Path(database_text)
    try:
        validation = _validate(str(database_path))
        lower, upper = _bounds(str(database_path))
    except (DashboardDataError, FileNotFoundError, ValueError) as exc:
        st.error(str(exc))
        st.code("manufacturing-download-data\nmanufacturing-stage1", language="bash")
        st.info("The application remains stopped until a validated Stage 1 SQLite database is available.")
        st.stop()

    page = st.sidebar.radio("Navigation", NAVIGATION)
    period_label = st.sidebar.selectbox("LSS period", list(PERIOD_LABELS.values()))
    period = next(key for key, value in PERIOD_LABELS.items() if value == period_label)
    selected_dates = st.sidebar.date_input(
        "Date range",
        value=(date.fromisoformat(lower), date.fromisoformat(upper)),
        min_value=date.fromisoformat(lower),
        max_value=date.fromisoformat(upper),
    )
    if not isinstance(selected_dates, (tuple, list)) or len(selected_dates) != 2:
        st.sidebar.warning("Select both a start and end date.")
        st.stop()
    start, end = (item.isoformat() for item in selected_dates)
    if start > end:
        st.sidebar.error("Start date must not be later than end date.")
        st.stop()

    status = artifact_status(database_path)
    stale = [name for name, item in status["reports"].items() if item["exists"] and item["stale"]]
    missing = [name for name, item in status["reports"].items() if not item["exists"]]
    if stale or missing:
        st.sidebar.warning(
            "Generated reports are missing or older than SQLite. Dashboard values are calculated live. "
            "Run manufacturing-stage2, manufacturing-stage4, and manufacturing-stage5 to refresh files."
        )
    if not status["model_artifact_exists"]:
        st.sidebar.info("Persisted Stage 4 model is missing. The cached dashboard model remains available; run manufacturing-stage4 to recreate the artifact.")
    st.sidebar.caption(
        f"SQLite integrity: {validation['integrity']} · {validation['oee_shift_records']} shifts · {validation['downtime_events']} events"
    )

    try:
        if page == "Manufacturing Overview":
            _render_overview(database_path, period, start, end)
        elif page == "Production Analytics":
            _render_production(database_path, period, start, end)
        elif page == "Anomaly Detection":
            _render_anomalies(database_path)
        elif page == "Improvement Opportunities":
            _render_innovation(database_path)
        else:
            _render_chat(database_path)
    except (DashboardDataError, FileNotFoundError, ValueError, KeyError) as exc:
        st.error(f"This dashboard section could not load: {exc}")
        st.info("Check the selected filters. If the database changed, rerun Stages 1–5 and clear the Streamlit cache.")

    st.divider()
    st.caption(
        "Data source: Zenodo record 17855209 · validated SQLite · line-level OEE per shift. "
        "Read-only decision support; no autonomous manufacturing control."
    )


main()
