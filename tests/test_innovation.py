"""Stage 5 deterministic innovation tests; all fixture records are synthetic."""

from __future__ import annotations

import json

import pytest

from manufacturing_ai.innovation import (
    calculate_downtime_scenarios,
    create_validation_plan,
    evaluate_improvement_idea,
    generate_improvement_ideas,
    identify_improvement_opportunities,
    rank_improvement_ideas,
    ranking_sensitivity,
)
from manufacturing_ai.innovation_reporting import run_stage5_innovation


def test_opportunity_identification_is_traceable_and_classifies_schedule(analytics_database) -> None:
    opportunities = identify_improvement_opportunities(
        analytics_database, top_unplanned_reasons=3
    )
    jam = next(item for item in opportunities if item["opportunity_id"] == "unplanned-jam")
    assert jam["observed_metrics"]["event_count"] == 2
    assert jam["observed_metrics"]["duration_minutes"] == 45
    assert jam["source_references"]["sample_downtime_event_ids"]
    assert jam["classification"] == "verified_observation"

    schedule = next(
        item for item in opportunities if item["opportunity_id"] == "planned-no-production-schedule"
    )
    assert schedule["stop_type"] == "Planned - Not included in OEE"
    assert "not an equipment failure" in schedule["classification_note"]


def test_scenario_calculation_is_arithmetic_and_hypothetical(analytics_database) -> None:
    result = calculate_downtime_scenarios(
        analytics_database,
        stop_reason="JAM",
        reduction_percents=(5, 10, 20),
    )
    assert result["baseline_duration_minutes"] == 45
    assert [row["theoretical_minutes_saved"] for row in result["scenarios"]] == [2.25, 4.5, 9.0]
    assert all("not a prediction" in row["label"] for row in result["scenarios"])
    assert any("No conversion to OEE" in item for item in result["assumptions"])


def test_missing_category_returns_explicit_zero_baseline(analytics_database) -> None:
    result = calculate_downtime_scenarios(
        analytics_database, stop_reason="NOT IN SYNTHETIC DATA"
    )
    assert result["baseline_event_count"] == 0
    assert result["baseline_duration_minutes"] == 0
    assert result["scenarios"][2]["theoretical_minutes_saved"] == 0


def test_ideas_separate_facts_hypotheses_and_actions(analytics_database) -> None:
    ideas = generate_improvement_ideas(analytics_database)
    assert ideas
    for idea in ideas:
        assert idea["problem_or_observed_opportunity"]["statement_type"] == "verified_observation"
        assert idea["improvement_hypothesis"]["statement_type"] == "hypothesis"
        assert idea["suggested_operational_intervention"]["statement_type"] == "hypothesis_requiring_validation"
        assert idea["autonomous_action_permitted"] is False
        assert all(item["source"] for item in idea["supporting_numerical_evidence"])


def test_ranking_is_reproducible_and_weight_sensitive(analytics_database) -> None:
    ideas = generate_improvement_ideas(analytics_database)
    first = rank_improvement_ideas(ideas)
    second = rank_improvement_ideas(ideas)
    assert [(item["idea_id"], item["priority_score"]) for item in first] == [
        (item["idea_id"], item["priority_score"]) for item in second
    ]
    assert [item["priority_rank"] for item in first] == list(range(1, len(first) + 1))
    sensitivity = ranking_sensitivity(ideas)
    assert set(sensitivity) == {"balanced", "impact_focused", "evidence_focused"}
    with pytest.raises(ValueError, match="exactly"):
        rank_improvement_ideas(ideas, weights={"magnitude": 1})


def test_validation_plan_rejects_causal_claims_and_autonomous_action(analytics_database) -> None:
    plan = create_validation_plan(analytics_database, idea_id="unplanned-jam")
    assert "Do not claim causality" in plan["causal_claim_policy"]
    assert plan["autonomous_process_change"] is False
    assert plan["potential_confounders"]
    evaluation = evaluate_improvement_idea(analytics_database, idea_id="unplanned-jam")
    assert evaluation["evaluation_status"] == "requires_validation"
    assert "No operational implementation decision" in evaluation["decision_boundary"]


def test_stage5_reports_are_json_consistent(analytics_database, tmp_path) -> None:
    result = run_stage5_innovation(analytics_database, tmp_path / "reports")
    payload = json.loads((tmp_path / "reports" / "improvement_ideas.json").read_text())
    assert payload["idea_count"] == result["idea_count"]
    assert len(payload["ideas"]) == result["idea_count"]
    assert payload["methodology"]["financial_roi_calculated"] is False
    assert (tmp_path / "reports" / "idea_backlog.csv").is_file()
    assert (tmp_path / "reports" / "innovation_report.md").is_file()
