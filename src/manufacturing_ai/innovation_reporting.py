"""Stage 5 deterministic report and backlog generation."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

from .innovation import (
    generate_improvement_ideas,
    rank_improvement_ideas,
    ranking_sensitivity,
    validation_plan_for_idea,
)


def _markdown(ranked: list[dict[str, Any]], sensitivity: dict[str, Any]) -> str:
    lines = [
        "# Stage 5 Innovation and Recommendation Report",
        "",
        "This report separates verified observations from hypotheses and hypothetical scenarios. It does not authorize or autonomously apply process changes.",
        "",
        "## Backlog summary",
        "",
        f"- Evidence-supported opportunities: {len(ranked)}",
        "- Numerical evidence source: deterministic Stage 2 analytics and Stage 4 anomaly detection",
        "- Ranking meaning: relative investigation priority, not expected ROI or predicted benefit",
        "",
        "## Top five proposals",
        "",
    ]
    for idea in ranked[:5]:
        lines.extend(
            [
                f"### {idea['priority_rank']}. {idea['title']}",
                "",
                f"- Idea ID: `{idea['idea_id']}`",
                f"- Priority score: {idea['priority_score']:.2f}/100",
                f"- Observed opportunity: {idea['problem_or_observed_opportunity']['statement']}",
                f"- Hypothesis: {idea['improvement_hypothesis']['statement']}",
                f"- Suggested intervention to validate: {idea['suggested_operational_intervention']['statement']}",
                f"- Confidence: {idea['confidence']}",
                "- Evidence:",
            ]
        )
        for evidence in idea["supporting_numerical_evidence"]:
            lines.append(f"  - {evidence['metric']}: {evidence['value']} ({evidence['source']})")
        if idea["scenario_analysis"]:
            lines.append("- Hypothetical scenarios:")
            for scenario in idea["scenario_analysis"]["scenarios"]:
                lines.append(
                    f"  - {scenario['reduction_percent']:.0f}% reduction = "
                    f"{scenario['theoretical_minutes_saved']:.2f} theoretical minutes saved"
                )
        lines.extend([f"- Limit: {idea['evidence_limitations']}", ""])

    lines.extend(
        [
            "## Ranking methodology",
            "",
            "The default score is a weighted sum of 0–100 component scores: magnitude 20%, frequency 15%, evidence strength 15%, potential operational impact 15%, data availability 10%, implementation certainty 10%, and validation feasibility 15%. Implementation uncertainty is also shown and does not represent a cost estimate.",
            "",
            "Sensitivity runs compare balanced, impact-focused, and evidence-focused weights. The full rankings are preserved in `improvement_ideas.json`.",
            "",
            "## Required interpretation",
            "",
            "- Observed counts, durations, KPI values, and anomaly flags are verified calculations.",
            "- Proposed mechanisms and interventions are hypotheses requiring validation.",
            "- Minutes-saved values are arithmetic scenarios, not forecasts.",
            "- No OEE conversion, financial ROI, causal effect, or autonomous process modification is produced.",
            "- `NO PRODUCTION SCHEDULE` is planned time not included in OEE, not an equipment failure.",
            "",
            f"Sensitivity configurations generated: {', '.join(sensitivity)}.",
            "",
        ]
    )
    return "\n".join(lines)


def run_stage5_innovation(database_path: Path, output_dir: Path) -> dict[str, Any]:
    ideas = generate_improvement_ideas(database_path)
    ranked = rank_improvement_ideas(ideas)
    sensitivity = ranking_sensitivity(ideas)
    plans = {item["idea_id"]: validation_plan_for_idea(item) for item in ranked}
    payload = {
        "methodology": {
            "mode": "offline_deterministic",
            "observation_hypothesis_separation": True,
            "financial_roi_calculated": False,
            "autonomous_process_changes": False,
        },
        "idea_count": len(ranked),
        "ideas": ranked,
        "validation_plans": plans,
        "ranking_sensitivity": sensitivity,
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    ideas_path = output_dir / "improvement_ideas.json"
    ideas_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    rows = []
    for item in ranked:
        scenario = item["scenario_analysis"]
        rows.append(
            {
                "priority_rank": item["priority_rank"],
                "idea_id": item["idea_id"],
                "title": item["title"],
                "priority_score": item["priority_score"],
                "confidence": item["confidence"],
                "hypothesis": item["improvement_hypothesis"]["statement"],
                "suggested_intervention": item["suggested_operational_intervention"]["statement"],
                "baseline_duration_minutes": None if scenario is None else scenario["baseline_duration_minutes"],
                "baseline_event_count": None if scenario is None else scenario["baseline_event_count"],
                "scenario_10_percent_minutes": None if scenario is None else scenario["scenarios"][1]["theoretical_minutes_saved"],
                "requires_further_investigation": item["requires_further_investigation"],
                "autonomous_action_permitted": item["autonomous_action_permitted"],
            }
        )
    backlog_path = output_dir / "idea_backlog.csv"
    pd.DataFrame(rows).to_csv(backlog_path, index=False)
    report_path = output_dir / "innovation_report.md"
    report_path.write_text(_markdown(ranked, sensitivity), encoding="utf-8")
    return {
        "report": str(report_path),
        "ideas": str(ideas_path),
        "backlog": str(backlog_path),
        "idea_count": len(ranked),
        "top_idea_ids": [item["idea_id"] for item in ranked[:5]],
    }
