"""Deterministic, evidence-traceable Stage 5 innovation engine."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from .analytics import (
    analyze_downtime,
    compare_lss_periods,
    load_downtime_events,
)
from .ml_analysis import run_anomaly_detection


DEFAULT_RANKING_WEIGHTS = {
    "magnitude": 0.20,
    "frequency": 0.15,
    "evidence_strength": 0.15,
    "potential_operational_impact": 0.15,
    "data_availability": 0.10,
    "implementation_certainty": 0.10,
    "validation_feasibility": 0.15,
}
SCENARIO_REDUCTION_PERCENTS = (5.0, 10.0, 20.0)


def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.casefold()).strip("-")


def _validate_weights(weights: dict[str, float] | None) -> dict[str, float]:
    selected = dict(DEFAULT_RANKING_WEIGHTS if weights is None else weights)
    if set(selected) != set(DEFAULT_RANKING_WEIGHTS):
        raise ValueError(f"Ranking weights must contain exactly {sorted(DEFAULT_RANKING_WEIGHTS)}")
    if any(value < 0 for value in selected.values()):
        raise ValueError("Ranking weights must be nonnegative")
    total = sum(selected.values())
    if total <= 0:
        raise ValueError("At least one ranking weight must be positive")
    return {name: float(value) / total for name, value in selected.items()}


def _scenario_rows(minutes: float, percents: tuple[float, ...]) -> list[dict[str, Any]]:
    output = []
    for percent in percents:
        if not 0 <= percent <= 100:
            raise ValueError("Scenario reduction percentages must be between 0 and 100")
        output.append(
            {
                "reduction_percent": float(percent),
                "theoretical_minutes_saved": float(minutes * percent / 100),
                "remaining_minutes": float(minutes * (1 - percent / 100)),
                "label": "hypothetical arithmetic scenario, not a prediction",
            }
        )
    return output


def calculate_downtime_scenarios(
    database_path: Path,
    *,
    stop_reason: str,
    stop_type: str = "Unplanned",
    reduction_percents: tuple[float, ...] = SCENARIO_REDUCTION_PERCENTS,
) -> dict[str, Any]:
    analysis = analyze_downtime(
        database_path,
        group_by="stop_reason",
        stop_reason=stop_reason,
        stop_type=stop_type,
    )
    baseline_minutes = round(float(analysis["total_duration_minutes"]), 10)
    return {
        "scenario_type": "hypothetical_downtime_reduction",
        "stop_reason": stop_reason,
        "stop_type": stop_type,
        "baseline_event_count": analysis["total_event_count"],
        "baseline_duration_minutes": baseline_minutes,
        "scenarios": _scenario_rows(baseline_minutes, reduction_percents),
        "assumptions": [
            "The selected historical event set is the arithmetic baseline.",
            "Only duration minutes are varied; event mix and operating conditions are held constant.",
            "No conversion to OEE, production quantity, financial value, or forecast probability is made.",
        ],
    }


def identify_improvement_opportunities(
    database_path: Path, *, top_unplanned_reasons: int = 8
) -> list[dict[str, Any]]:
    if top_unplanned_reasons < 1 or top_unplanned_reasons > 25:
        raise ValueError("top_unplanned_reasons must be between 1 and 25")
    reasons = analyze_downtime(
        database_path,
        group_by="stop_reason",
        stop_type="Unplanned",
        top_n=top_unplanned_reasons,
    )
    events = load_downtime_events(database_path, stop_type="Unplanned")
    total_events = reasons["total_event_count"]
    opportunities: list[dict[str, Any]] = []
    for row in reasons["records"]:
        reason = str(row["stop_reason"])
        selected = events[events["stop_reason"].eq(reason)]
        locations = analyze_downtime(
            database_path,
            group_by="stop_location",
            stop_reason=reason,
            stop_type="Unplanned",
            top_n=3,
        )
        source_ids = (
            selected.sort_values("stop_duration_minutes", ascending=False)["downtime_event_id"]
            .astype(int)
            .head(5)
            .tolist()
        )
        opportunities.append(
            {
                "opportunity_id": f"unplanned-{_slug(reason)}",
                "opportunity_type": "unplanned_downtime_reason",
                "title": f"Investigate recurring unplanned downtime: {reason}",
                "classification": "verified_observation",
                "stop_reason": reason,
                "stop_type": "Unplanned",
                "observed_metrics": {
                    "event_count": row["event_count"],
                    "duration_minutes": round(float(row["total_duration_minutes"]), 10),
                    "share_of_unplanned_duration_percent": row["duration_percentage"],
                    "share_of_unplanned_events_percent": (
                        row["event_count"] / total_events * 100 if total_events else 0.0
                    ),
                    "average_event_minutes": row["average_duration_minutes"],
                    "maximum_event_minutes": row["maximum_duration_minutes"],
                },
                "dominant_locations": locations["records"],
                "source_references": {
                    "analytics": [
                        "analyze_downtime(group_by='stop_reason', stop_type='Unplanned')",
                        f"analyze_downtime(group_by='stop_location', stop_reason={reason!r}, stop_type='Unplanned')",
                    ],
                    "sample_downtime_event_ids": source_ids,
                },
                "requires_further_investigation": True,
            }
        )

    planned = analyze_downtime(
        database_path,
        group_by="stop_reason",
        stop_reason="NO PRODUCTION SCHEDULE",
        stop_type="Planned - Not included in OEE",
    )
    if planned["total_event_count"]:
        opportunities.append(
            {
                "opportunity_id": "planned-no-production-schedule",
                "opportunity_type": "production_scheduling_review",
                "title": "Review planned time with no production schedule",
                "classification": "verified_observation",
                "stop_reason": "NO PRODUCTION SCHEDULE",
                "stop_type": "Planned - Not included in OEE",
                "observed_metrics": {
                    "event_count": planned["total_event_count"],
                    "duration_minutes": round(float(planned["total_duration_minutes"]), 10),
                },
                "source_references": {
                    "analytics": ["analyze_downtime(stop_reason='NO PRODUCTION SCHEDULE')"],
                    "sample_downtime_event_ids": [],
                },
                "classification_note": "This is planned scheduling time, not an equipment failure and not included in OEE.",
                "requires_further_investigation": True,
            }
        )

    comparison = compare_lss_periods(database_path)
    comparisons = {row["metric"]: row for row in comparison["comparisons"]}
    quality = comparisons["average_quality"]
    if quality["absolute_difference"] < 0:
        opportunities.append(
            {
                "opportunity_id": "quality-after-lss-observed-decline",
                "opportunity_type": "kpi_pattern",
                "title": "Investigate the lower observed after-LSS average quality",
                "classification": "verified_observation",
                "observed_metrics": quality,
                "source_references": {"analytics": ["compare_lss_periods()"], "sample_oee_shift_ids": []},
                "classification_note": "The before/after difference is observational and does not establish an LSS effect.",
                "requires_further_investigation": True,
            }
        )

    _dataset, _baseline, _bundle, anomalies = run_anomaly_detection(database_path)
    consensus = anomalies[anomalies["consensus_anomaly"]].sort_values(
        "isolation_forest_anomaly_score", ascending=False
    )
    opportunities.append(
        {
            "opportunity_id": "consensus-anomalous-shifts",
            "opportunity_type": "anomaly_investigation",
            "title": "Investigate shifts flagged by both anomaly methods",
            "classification": "verified_observation",
            "observed_metrics": {
                "consensus_anomaly_count": int(len(consensus)),
                "statistical_anomaly_count": int(anomalies["statistical_anomaly"].sum()),
                "isolation_forest_anomaly_count": int(anomalies["isolation_forest_anomaly"].sum()),
            },
            "source_references": {
                "analytics": ["run_anomaly_detection(contamination=0.08, mad_threshold=3.5, random_seed=42)"],
                "oee_shift_ids": consensus["oee_shift_id"].astype(int).tolist(),
                "shift_dates": consensus["shift_date"].tolist(),
            },
            "classification_note": "Consensus flags are higher-priority investigation signals, not confirmed failures.",
            "requires_further_investigation": True,
        }
    )
    return opportunities


def _proposal_text(opportunity: dict[str, Any]) -> dict[str, Any]:
    kind = opportunity["opportunity_type"]
    if kind == "unplanned_downtime_reason":
        reason = opportunity["stop_reason"]
        if reason == "MANUAL BRICK HANDLING":
            hypothesis = "Specific product, breakage, handling-point, or work-method conditions may contribute to recurring manual brick handling stops."
            intervention = "Observe and code handling events by product and handling point, then pilot one ergonomically and safety-reviewed handling standard or fixture for the verified dominant condition."
            mechanism = "A verified handling control could reduce the frequency or duration of the selected stop reason."
        else:
            hypothesis = f"One or more repeatable operating conditions may contribute to recurring {reason.casefold()} events."
            intervention = f"Stratify {reason} events by location, product, duration, and observed condition; verify the dominant mode before piloting a targeted standard, inspection, or response change."
            mechanism = "Targeting a verified recurring mode could reduce event frequency or recovery time."
        return {"hypothesis": hypothesis, "intervention": intervention, "mechanism": mechanism}
    if kind == "production_scheduling_review":
        return {
            "hypothesis": "Some planned no-schedule intervals may be reducible through planning or demand coordination, subject to production requirements.",
            "intervention": "Review the planned schedule, demand constraints, and staffing assumptions for the longest intervals before considering a scheduling pilot.",
            "mechanism": "Better coordination could convert avoidable planned idle intervals into scheduled production time where demand and constraints permit.",
        }
    if kind == "kpi_pattern":
        return {
            "hypothesis": "The lower after-LSS average quality may be associated with product mix or operating conditions not represented in the current shift table.",
            "intervention": "Collect defect type, product mix, material, and process-setting data and compare like-for-like production cohorts before selecting a quality intervention.",
            "mechanism": "Stratification can identify whether a repeatable and controllable condition is associated with quality loss.",
        }
    return {
        "hypothesis": "The consensus-anomalous shifts may share operating conditions that are not represented in the current aggregate features.",
        "intervention": "Perform a structured shift review using logs, product context, staffing, material, and maintenance records before proposing any process change.",
        "mechanism": "Additional context can distinguish exceptional but valid operation from a repeatable improvement opportunity.",
    }


def _score_components(opportunity: dict[str, Any], max_duration: float, max_events: int) -> dict[str, float]:
    kind = opportunity["opportunity_type"]
    metrics = opportunity["observed_metrics"]
    if kind == "unplanned_downtime_reason":
        magnitude = metrics["duration_minutes"] / max_duration * 100 if max_duration else 0
        frequency = metrics["event_count"] / max_events * 100 if max_events else 0
        evidence, data, validation, uncertainty = 95, 90, 85, 35
    elif kind == "production_scheduling_review":
        magnitude, frequency, evidence, data, validation, uncertainty = 100, 30, 95, 80, 55, 55
    elif kind == "kpi_pattern":
        magnitude = min(abs(metrics["relative_change_percent"]) * 10, 100)
        frequency, evidence, data, validation, uncertainty = 45, 75, 55, 55, 65
    else:
        magnitude = min(metrics["consensus_anomaly_count"] / 9 * 100, 100)
        frequency, evidence, data, validation, uncertainty = 35, 90, 65, 70, 60
    return {
        "magnitude": float(magnitude),
        "frequency": float(frequency),
        "evidence_strength": float(evidence),
        "potential_operational_impact": float(magnitude),
        "data_availability": float(data),
        "validation_feasibility": float(validation),
        "implementation_certainty": float(100 - uncertainty),
        "implementation_uncertainty": float(uncertainty),
    }


def generate_improvement_ideas(database_path: Path) -> list[dict[str, Any]]:
    opportunities = identify_improvement_opportunities(database_path)
    reason_ops = [item for item in opportunities if item["opportunity_type"] == "unplanned_downtime_reason"]
    max_duration = max((item["observed_metrics"]["duration_minutes"] for item in reason_ops), default=0)
    max_events = max((item["observed_metrics"]["event_count"] for item in reason_ops), default=0)
    ideas = []
    for opportunity in opportunities:
        text = _proposal_text(opportunity)
        kind = opportunity["opportunity_type"]
        evidence = []
        for name, value in opportunity["observed_metrics"].items():
            evidence.append(
                {
                    "metric": name,
                    "value": value,
                    "source": opportunity["source_references"]["analytics"][0],
                    "statement_type": "verified_observation",
                }
            )
        idea = {
            "idea_id": opportunity["opportunity_id"],
            "title": opportunity["title"],
            "problem_or_observed_opportunity": {
                "statement": opportunity["title"],
                "statement_type": "verified_observation",
            },
            "supporting_numerical_evidence": evidence,
            "source_references": opportunity["source_references"],
            "improvement_hypothesis": {"statement": text["hypothesis"], "statement_type": "hypothesis"},
            "suggested_operational_intervention": {"statement": text["intervention"], "statement_type": "hypothesis_requiring_validation"},
            "expected_mechanism": {"statement": text["mechanism"], "statement_type": "hypothesis"},
            "additional_data_required": [
                "Contemporaneous product and operating-condition context",
                "Consistent event cause coding and intervention exposure",
                "Safety, quality, and production outcomes during validation",
            ],
            "potential_risks_and_limitations": [
                "The observed association does not establish root cause.",
                "A change could shift losses to quality, safety, or another process stage.",
                "Product mix, schedule, staffing, maintenance, and calendar effects may confound comparisons.",
            ],
            "proposed_validation_method": "Use a pre-specified baseline and a controlled or matched comparison where feasible; monitor downtime, quality, throughput, and safety together.",
            "confidence": "moderate" if kind == "unplanned_downtime_reason" else "low-to-moderate",
            "evidence_limitations": opportunity.get("classification_note", "Cause and intervention effectiveness are not established by the available observations."),
            "scenario_analysis": (
                calculate_downtime_scenarios(
                    database_path,
                    stop_reason=opportunity["stop_reason"],
                    stop_type=opportunity["stop_type"],
                )
                if kind in {"unplanned_downtime_reason", "production_scheduling_review"}
                else None
            ),
            "ranking_components": _score_components(opportunity, max_duration, max_events),
            "requires_further_investigation": True,
            "autonomous_action_permitted": False,
        }
        ideas.append(idea)
    return ideas


def rank_improvement_ideas(
    ideas: list[dict[str, Any]], *, weights: dict[str, float] | None = None
) -> list[dict[str, Any]]:
    normalized = _validate_weights(weights)
    ranked = []
    for idea in ideas:
        components = idea["ranking_components"]
        score = sum(components[name] * weight for name, weight in normalized.items())
        item = dict(idea)
        item["priority_score"] = float(score)
        item["ranking_weights"] = normalized
        item["priority_interpretation"] = "relative evidence-based investigation priority, not expected ROI"
        ranked.append(item)
    ranked.sort(key=lambda item: (-item["priority_score"], item["idea_id"]))
    for index, item in enumerate(ranked, start=1):
        item["priority_rank"] = index
    return ranked


def ranking_sensitivity(
    ideas: list[dict[str, Any]], weight_sets: dict[str, dict[str, float]] | None = None
) -> dict[str, Any]:
    selected = weight_sets or {
        "balanced": DEFAULT_RANKING_WEIGHTS,
        "impact_focused": {**DEFAULT_RANKING_WEIGHTS, "magnitude": 0.35, "frequency": 0.10},
        "evidence_focused": {**DEFAULT_RANKING_WEIGHTS, "evidence_strength": 0.30, "potential_operational_impact": 0.05},
    }
    return {
        name: [
            {"idea_id": item["idea_id"], "rank": item["priority_rank"], "score": item["priority_score"]}
            for item in rank_improvement_ideas(ideas, weights=weights)
        ]
        for name, weights in selected.items()
    }


def validation_plan_for_idea(idea: dict[str, Any]) -> dict[str, Any]:
    """Build a validation plan from one already generated, traceable idea."""
    downtime = idea["scenario_analysis"]
    baseline = (
        {
            "metric": "selected stop duration minutes and event count",
            "value": {
                "minutes": downtime["baseline_duration_minutes"],
                "events": downtime["baseline_event_count"],
            },
        }
        if downtime
        else {"metric": "idea-specific source KPI or anomaly evidence", "value": idea["supporting_numerical_evidence"]}
    )
    return {
        "idea_id": idea["idea_id"],
        "hypothesis": idea["improvement_hypothesis"],
        "required_data": idea["additional_data_required"],
        "baseline_kpi": baseline,
        "proposed_intervention": idea["suggested_operational_intervention"],
        "evaluation_metrics": [
            baseline["metric"],
            "reported line-level OEE components",
            "good and total production quantity",
            "quality and safety guardrails",
        ],
        "comparison_methodology": "Pre-register the analysis window and intervention exposure; prefer randomized, staggered, or matched concurrent comparison. If only before/after is feasible, normalize exposure and report it as observational.",
        "potential_confounders": ["product mix", "production schedule", "staffing", "maintenance activity", "material conditions", "calendar effects"],
        "success_criteria": "Before execution, manufacturing owners must set a numeric target and guardrails. Evidence should show improvement versus the pre-specified comparator without unacceptable quality or safety deterioration.",
        "risks_and_limitations": idea["potential_risks_and_limitations"],
        "causal_claim_policy": "Do not claim causality from an uncontrolled before/after difference.",
        "autonomous_process_change": False,
    }


def create_validation_plan(database_path: Path, *, idea_id: str) -> dict[str, Any]:
    ideas = {item["idea_id"]: item for item in generate_improvement_ideas(database_path)}
    if idea_id not in ideas:
        raise ValueError(f"Unknown idea_id: {idea_id}")
    return validation_plan_for_idea(ideas[idea_id])


def evaluate_improvement_idea(database_path: Path, *, idea_id: str) -> dict[str, Any]:
    ranked = rank_improvement_ideas(generate_improvement_ideas(database_path))
    match = next((item for item in ranked if item["idea_id"] == idea_id), None)
    if match is None:
        raise ValueError(f"Unknown idea_id: {idea_id}")
    return {
        "idea": match,
        "validation_plan": validation_plan_for_idea(match),
        "evaluation_status": "requires_validation",
        "decision_boundary": "No operational implementation decision can be made from this engine alone.",
    }
