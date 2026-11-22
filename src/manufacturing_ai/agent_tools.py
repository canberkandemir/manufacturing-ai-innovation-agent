"""Validated SDK tools backed by deterministic analytics, ML, and innovation."""

from __future__ import annotations

import json
from typing import Annotated, Literal

from agents import RunContextWrapper, function_tool
from pydantic import Field

from .analytics import (
    analyze_downtime as calculate_downtime,
    analyze_stop_locations as calculate_stop_locations,
    compare_lss_periods as calculate_lss_comparison,
    get_kpi_summary as calculate_kpi_summary,
    get_oee_component_discrepancies as calculate_oee_discrepancies,
    get_production_trends as calculate_production_trends,
)
from .agent_models import AnalyticsAgentContext, json_compatible
from .innovation import (
    DEFAULT_RANKING_WEIGHTS,
    create_validation_plan as calculate_validation_plan,
    evaluate_improvement_idea as calculate_idea_evaluation,
    generate_improvement_ideas as calculate_improvement_ideas,
    identify_improvement_opportunities as calculate_opportunities,
    rank_improvement_ideas as calculate_ranked_ideas,
)
from .ml_analysis import (
    investigate_anomalous_shift as calculate_anomaly_investigation,
    run_anomaly_detection,
    summarize_anomaly_results,
)


Period = Literal["before_lss", "after_lss"]
GroupBy = Literal["stop_group", "stop_reason", "stop_location", "stop_type"]
ISODate = Annotated[
    str,
    Field(pattern=r"^\d{4}-\d{2}-\d{2}$", description="ISO date in YYYY-MM-DD format."),
]
Category = Annotated[str, Field(min_length=1, max_length=200)]


def _tool_result(ctx: RunContextWrapper[AnalyticsAgentContext], name: str, data: object) -> str:
    payload = {"ok": True, "tool": name, "data": json_compatible(data)}
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":"))


@function_tool(name_override="get_kpi_summary")
def get_kpi_summary_tool(
    ctx: RunContextWrapper[AnalyticsAgentContext],
    period: Period | None = None,
    start_date: ISODate | None = None,
    end_date: ISODate | None = None,
    stop_group: Category | None = None,
    stop_reason: Category | None = None,
    stop_location: Category | None = None,
    stop_type: Category | None = None,
    product_code: Category | None = None,
) -> str:
    """Get line-level shift KPIs, production quantities, and downtime summary.

    Use for OEE, availability, performance, quality, production quantities, total
    downtime, average duration, or per-shift normalization. Downtime dimension
    filters affect downtime only because OEE records have no machine/category fields.
    """
    ctx.context.consume_tool_call("get_kpi_summary")
    return _tool_result(
        ctx,
        "get_kpi_summary",
        calculate_kpi_summary(
            ctx.context.database_path,
            period=period,
            start_date=start_date,
            end_date=end_date,
            stop_group=stop_group,
            stop_reason=stop_reason,
            stop_location=stop_location,
            stop_type=stop_type,
            product_code=product_code,
        ),
    )


@function_tool(name_override="analyze_downtime")
def analyze_downtime_tool(
    ctx: RunContextWrapper[AnalyticsAgentContext],
    group_by: GroupBy = "stop_reason",
    period: Period | None = None,
    start_date: ISODate | None = None,
    end_date: ISODate | None = None,
    stop_group: Category | None = None,
    stop_reason: Category | None = None,
    stop_location: Category | None = None,
    stop_type: Category | None = None,
    product_code: Category | None = None,
    top_n: Annotated[int, Field(ge=1, le=50)] = 10,
) -> str:
    """Rank downtime frequency and duration by an original dataset dimension.

    Use exact source stop types to distinguish Unplanned, Planned - Included in
    OEE, and Planned - Not included in OEE. Pareto shares use total selected
    downtime minutes as the denominator.
    """
    ctx.context.consume_tool_call("analyze_downtime")
    return _tool_result(
        ctx,
        "analyze_downtime",
        calculate_downtime(
            ctx.context.database_path,
            group_by=group_by,
            period=period,
            start_date=start_date,
            end_date=end_date,
            stop_group=stop_group,
            stop_reason=stop_reason,
            stop_location=stop_location,
            stop_type=stop_type,
            product_code=product_code,
            top_n=top_n,
        ),
    )


@function_tool(name_override="compare_lss_periods")
def compare_lss_periods_tool(
    ctx: RunContextWrapper[AnalyticsAgentContext],
    start_date: ISODate | None = None,
    end_date: ISODate | None = None,
) -> str:
    """Compare before/after LSS KPIs with absolute, relative, and per-shift metrics.

    Results are observational differences and are not causal effect estimates.
    """
    ctx.context.consume_tool_call("compare_lss_periods")
    result = calculate_lss_comparison(
        ctx.context.database_path, start_date=start_date, end_date=end_date
    )
    compact = {
        "methodology": result["methodology"],
        "comparisons": result["comparisons"],
        "period_date_ranges": {
            period: summary["oee_date_range"]
            for period, summary in result["period_summaries"].items()
        },
    }
    return _tool_result(ctx, "compare_lss_periods", compact)


@function_tool(name_override="analyze_stop_locations")
def analyze_stop_locations_tool(
    ctx: RunContextWrapper[AnalyticsAgentContext],
    period: Period | None = None,
    start_date: ISODate | None = None,
    end_date: ISODate | None = None,
    stop_type: Category | None = None,
    top_n: Annotated[int, Field(ge=1, le=50)] = 10,
) -> str:
    """Rank original stop locations by downtime frequency and duration."""
    ctx.context.consume_tool_call("analyze_stop_locations")
    return _tool_result(
        ctx,
        "analyze_stop_locations",
        calculate_stop_locations(
            ctx.context.database_path,
            period=period,
            start_date=start_date,
            end_date=end_date,
            stop_type=stop_type,
            top_n=top_n,
        ),
    )


@function_tool(name_override="get_production_trends")
def get_production_trends_tool(
    ctx: RunContextWrapper[AnalyticsAgentContext],
    period: Period | None = None,
    start_date: ISODate | None = None,
    end_date: ISODate | None = None,
    max_records: Annotated[int, Field(ge=1, le=105)] = 50,
) -> str:
    """Return chronological line-level shift KPI and production records.

    Prefer KPI summary for aggregate questions. Use trends when dates or shift-level
    patterns matter. Results may be truncated to control token usage.
    """
    ctx.context.consume_tool_call("get_production_trends")
    records = calculate_production_trends(
        ctx.context.database_path,
        period=period,
        start_date=start_date,
        end_date=end_date,
    )
    data = {
        "record_count": len(records),
        "returned_count": min(len(records), max_records),
        "truncated": len(records) > max_records,
        "records": records[:max_records],
    }
    return _tool_result(ctx, "get_production_trends", data)


@function_tool(name_override="get_oee_component_discrepancies")
def get_oee_component_discrepancies_tool(
    ctx: RunContextWrapper[AnalyticsAgentContext],
    tolerance: Annotated[float, Field(ge=0, le=1)] = 0.001,
    period: Period | None = None,
    start_date: ISODate | None = None,
    end_date: ISODate | None = None,
    max_records: Annotated[int, Field(ge=1, le=105)] = 50,
) -> str:
    """Inspect reported OEE versus availability × performance × quality.

    Reported OEE remains authoritative and is never overwritten. By default the
    compact result returns only discrepancy or performance-above-one records.
    """
    ctx.context.consume_tool_call("get_oee_component_discrepancies")
    result = calculate_oee_discrepancies(
        ctx.context.database_path,
        tolerance=tolerance,
        period=period,
        start_date=start_date,
        end_date=end_date,
    )
    noteworthy = [
        record
        for record in result["records"]
        if record["exceeds_tolerance"] or record["performance_above_one"]
    ]
    compact = {key: value for key, value in result.items() if key != "records"}
    compact.update(
        {
            "noteworthy_record_count": len(noteworthy),
            "returned_count": min(len(noteworthy), max_records),
            "truncated": len(noteworthy) > max_records,
            "noteworthy_records": noteworthy[:max_records],
        }
    )
    return _tool_result(ctx, "get_oee_component_discrepancies", compact)


@function_tool(name_override="detect_anomalous_shifts")
def detect_anomalous_shifts_tool(
    ctx: RunContextWrapper[AnalyticsAgentContext],
    period: Period | None = None,
    start_date: ISODate | None = None,
    end_date: ISODate | None = None,
    contamination: Annotated[float, Field(gt=0, le=0.5)] = 0.08,
    mad_threshold: Annotated[float, Field(gt=0, le=20)] = 3.5,
    include_date_aligned_downtime: bool = False,
    max_results: Annotated[int, Field(ge=1, le=30)] = 10,
) -> str:
    """Detect unusual line-level OEE shifts with robust and Isolation Forest signals.

    Returns compact ranked evidence. Flags are unsupervised investigation signals,
    not confirmed failures. Downtime features use calendar-date alignment only.
    """
    ctx.context.consume_tool_call("detect_anomalous_shifts")
    dataset, _baseline, bundle, results = run_anomaly_detection(
        ctx.context.database_path,
        contamination=contamination,
        mad_threshold=mad_threshold,
        include_downtime=include_date_aligned_downtime,
        period=period,
        start_date=start_date,
        end_date=end_date,
    )
    flagged = results[results["any_method_anomaly"]].sort_values(
        ["method_count", "isolation_forest_anomaly_score", "statistical_anomaly_score"],
        ascending=False,
    )
    records = []
    for _, row in flagged.head(max_results).iterrows():
        records.append(
            {
                "oee_shift_id": int(row["oee_shift_id"]),
                "period": row["period"],
                "shift_date": row["shift_date"],
                "reported_oee": float(row["oee"]),
                "robust_score": float(row["statistical_anomaly_score"]),
                "robust_flag": bool(row["statistical_anomaly"]),
                "isolation_forest_score": float(row["isolation_forest_anomaly_score"]),
                "isolation_forest_flag": bool(row["isolation_forest_anomaly"]),
                "consensus": bool(row["consensus_anomaly"]),
                "flagged_features": list(row["statistical_flagged_features"]),
            }
        )
    data = {
        "selected_shift_count": len(results),
        "flagged_by_either_count": int(results["any_method_anomaly"].sum()),
        "returned_count": len(records),
        "truncated": len(flagged) > max_results,
        "records": records,
        "model": {"contamination": bundle.contamination, "random_seed": bundle.random_seed},
        "feature_metadata": dataset.metadata,
        "interpretation": "Unsupervised signals for investigation, not confirmed failures or root causes.",
    }
    return _tool_result(ctx, "detect_anomalous_shifts", data)


@function_tool(name_override="investigate_anomalous_shift")
def investigate_anomalous_shift_tool(
    ctx: RunContextWrapper[AnalyticsAgentContext],
    shift_date: ISODate,
    period: Period | None = None,
    contamination: Annotated[float, Field(gt=0, le=0.5)] = 0.08,
    mad_threshold: Annotated[float, Field(gt=0, le=20)] = 3.5,
    include_date_aligned_downtime: bool = False,
) -> str:
    """Investigate one shift using observed features and numerical deviations."""
    ctx.context.consume_tool_call("investigate_anomalous_shift")
    result = calculate_anomaly_investigation(
        ctx.context.database_path,
        shift_date=shift_date,
        period=period,
        contamination=contamination,
        mad_threshold=mad_threshold,
        include_downtime=include_date_aligned_downtime,
    )
    return _tool_result(ctx, "investigate_anomalous_shift", result)


@function_tool(name_override="summarize_anomaly_patterns")
def summarize_anomaly_patterns_tool(
    ctx: RunContextWrapper[AnalyticsAgentContext],
    period: Period | None = None,
    contamination: Annotated[float, Field(gt=0, le=0.5)] = 0.08,
    mad_threshold: Annotated[float, Field(gt=0, le=20)] = 3.5,
) -> str:
    """Summarize anomaly counts, method agreement, periods, and top shifts."""
    ctx.context.consume_tool_call("summarize_anomaly_patterns")
    dataset, _baseline, bundle, results = run_anomaly_detection(
        ctx.context.database_path,
        contamination=contamination,
        mad_threshold=mad_threshold,
        period=period,
    )
    return _tool_result(
        ctx,
        "summarize_anomaly_patterns",
        summarize_anomaly_results(dataset, bundle, results),
    )


@function_tool(name_override="identify_improvement_opportunities")
def identify_improvement_opportunities_tool(
    ctx: RunContextWrapper[AnalyticsAgentContext],
    top_unplanned_reasons: Annotated[int, Field(ge=1, le=15)] = 8,
    max_results: Annotated[int, Field(ge=1, le=20)] = 10,
) -> str:
    """Identify evidence-supported opportunities without proposing root causes."""
    ctx.context.consume_tool_call("identify_improvement_opportunities")
    records = calculate_opportunities(
        ctx.context.database_path, top_unplanned_reasons=top_unplanned_reasons
    )
    return _tool_result(
        ctx,
        "identify_improvement_opportunities",
        {
            "opportunity_count": len(records),
            "returned_count": min(len(records), max_results),
            "truncated": len(records) > max_results,
            "records": records[:max_results],
            "interpretation": "Verified observations for investigation; no root cause or intervention effect is established.",
        },
    )


@function_tool(name_override="generate_improvement_ideas")
def generate_improvement_ideas_tool(
    ctx: RunContextWrapper[AnalyticsAgentContext],
    max_results: Annotated[int, Field(ge=1, le=15)] = 5,
) -> str:
    """Generate traceable hypotheses and interventions from deterministic evidence."""
    ctx.context.consume_tool_call("generate_improvement_ideas")
    ideas = calculate_ranked_ideas(calculate_improvement_ideas(ctx.context.database_path))
    return _tool_result(
        ctx,
        "generate_improvement_ideas",
        {
            "idea_count": len(ideas),
            "returned_count": min(len(ideas), max_results),
            "truncated": len(ideas) > max_results,
            "ideas": ideas[:max_results],
            "autonomous_action_permitted": False,
        },
    )


@function_tool(name_override="evaluate_improvement_idea")
def evaluate_improvement_idea_tool(
    ctx: RunContextWrapper[AnalyticsAgentContext],
    idea_id: Annotated[str, Field(min_length=1, max_length=200)],
) -> str:
    """Evaluate one known idea, its scenarios, evidence, and validation needs."""
    ctx.context.consume_tool_call("evaluate_improvement_idea")
    return _tool_result(
        ctx,
        "evaluate_improvement_idea",
        calculate_idea_evaluation(ctx.context.database_path, idea_id=idea_id),
    )


@function_tool(name_override="rank_improvement_ideas")
def rank_improvement_ideas_tool(
    ctx: RunContextWrapper[AnalyticsAgentContext],
    ranking_profile: Literal["balanced", "impact_focused", "evidence_focused"] = "balanced",
    max_results: Annotated[int, Field(ge=1, le=15)] = 10,
) -> str:
    """Rank ideas using a documented score and selectable weight profile."""
    ctx.context.consume_tool_call("rank_improvement_ideas")
    profiles = {
        "balanced": DEFAULT_RANKING_WEIGHTS,
        "impact_focused": {**DEFAULT_RANKING_WEIGHTS, "magnitude": 0.35, "frequency": 0.10},
        "evidence_focused": {**DEFAULT_RANKING_WEIGHTS, "evidence_strength": 0.30, "potential_operational_impact": 0.05},
    }
    ranked = calculate_ranked_ideas(
        calculate_improvement_ideas(ctx.context.database_path),
        weights=profiles[ranking_profile],
    )
    compact = [
        {
            "priority_rank": item["priority_rank"],
            "idea_id": item["idea_id"],
            "title": item["title"],
            "priority_score": item["priority_score"],
            "ranking_components": item["ranking_components"],
            "requires_further_investigation": item["requires_further_investigation"],
        }
        for item in ranked[:max_results]
    ]
    return _tool_result(
        ctx,
        "rank_improvement_ideas",
        {
            "ranking_profile": ranking_profile,
            "idea_count": len(ranked),
            "returned_count": len(compact),
            "records": compact,
            "interpretation": "Relative investigation priority, not expected ROI or predicted benefit.",
        },
    )


@function_tool(name_override="create_validation_plan")
def create_validation_plan_tool(
    ctx: RunContextWrapper[AnalyticsAgentContext],
    idea_id: Annotated[str, Field(min_length=1, max_length=200)],
) -> str:
    """Create a controlled-comparison-oriented plan for a known idea."""
    ctx.context.consume_tool_call("create_validation_plan")
    return _tool_result(
        ctx,
        "create_validation_plan",
        calculate_validation_plan(ctx.context.database_path, idea_id=idea_id),
    )


ANALYTICS_TOOLS = [
    get_kpi_summary_tool,
    analyze_downtime_tool,
    compare_lss_periods_tool,
    analyze_stop_locations_tool,
    get_production_trends_tool,
    get_oee_component_discrepancies_tool,
    detect_anomalous_shifts_tool,
    investigate_anomalous_shift_tool,
    summarize_anomaly_patterns_tool,
    identify_improvement_opportunities_tool,
    generate_improvement_ideas_tool,
    evaluate_improvement_idea_tool,
    rank_improvement_ideas_tool,
    create_validation_plan_tool,
]
