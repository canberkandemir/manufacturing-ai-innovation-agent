from __future__ import annotations

import json
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import pytest
from agents.items import ModelResponse, TResponseStreamEvent
from agents.models.interface import Model, ModelTracing
from agents.tool_context import ToolContext
from agents.usage import Usage
from openai import OpenAIError
from openai.types.responses import ResponseFunctionToolCall, ResponseOutputMessage
from openai.types.responses.response_output_text import ResponseOutputText

from manufacturing_ai.agent_config import AgentConfigurationError, AgentSettings
from manufacturing_ai.agent_core import (
    AgentExecutionError,
    AgentReliabilityError,
    ManufacturingAgentService,
    validate_agent_answer,
)
from manufacturing_ai.agent_models import AgentAnswer, AnalyticsAgentContext
from manufacturing_ai.agent_tools import (
    ANALYTICS_TOOLS,
    analyze_downtime_tool,
    analyze_stop_locations_tool,
    compare_lss_periods_tool,
    detect_anomalous_shifts_tool,
    generate_improvement_ideas_tool,
    get_kpi_summary_tool,
)


def _answer(**overrides: Any) -> dict[str, Any]:
    value = {
        "direct_answer": "The available evidence supports a descriptive answer only.",
        "supporting_numerical_evidence": [],
        "tools_used": ["model_supplied_value_is_replaced"],
        "important_observations": [],
        "limitations_and_uncertainty": [
            "Before/after differences are observational and do not establish causality."
        ],
        "suggested_next_analytical_steps": ["Review the relevant normalized metrics."],
    }
    value.update(overrides)
    return value


def _tool_call(name: str, arguments: dict[str, Any], index: int) -> ResponseFunctionToolCall:
    return ResponseFunctionToolCall(
        arguments=json.dumps(arguments),
        call_id=f"call_{index}",
        name=name,
        type="function_call",
    )


def _final_message(answer: dict[str, Any], index: int) -> ResponseOutputMessage:
    return ResponseOutputMessage(
        id=f"message_{index}",
        content=[
            ResponseOutputText(
                annotations=[], text=json.dumps(answer), type="output_text"
            )
        ],
        role="assistant",
        status="completed",
        type="message",
    )


class SequenceModel(Model):
    def __init__(self, outputs: list[list[Any]]) -> None:
        self.outputs = outputs
        self.calls = 0

    async def get_response(
        self,
        system_instructions: str | None,
        input: Any,
        model_settings: Any,
        tools: Any,
        output_schema: Any,
        handoffs: Any,
        tracing: ModelTracing,
        *,
        previous_response_id: str | None,
        conversation_id: str | None,
        prompt: Any,
    ) -> ModelResponse:
        output = self.outputs[self.calls]
        self.calls += 1
        return ModelResponse(
            output=output,
            usage=Usage(
                requests=1,
                input_tokens=10,
                output_tokens=5,
                total_tokens=15,
            ),
            response_id=None,
        )

    async def stream_response(self, *args: Any, **kwargs: Any) -> AsyncIterator[TResponseStreamEvent]:
        if False:  # pragma: no cover - required async-generator shape
            yield None  # type: ignore[misc]


class ErrorModel(SequenceModel):
    async def get_response(self, *args: Any, **kwargs: Any) -> ModelResponse:
        raise OpenAIError("mock transport failure")


def _settings(database: Path, *, max_turns: int = 6, max_tools: int = 8) -> AgentSettings:
    return AgentSettings(database, "mock-model", max_turns, max_tools, False)


def _tool_context(database: Path, tool_name: str, max_tools: int = 8) -> ToolContext[Any]:
    return ToolContext(
        context=AnalyticsAgentContext(database, max_tools),
        tool_name=tool_name,
        tool_call_id="test_call",
        tool_arguments="{}",
    )


@pytest.mark.asyncio
async def test_tool_schema_validation_and_json_output(analytics_database: Path) -> None:
    ctx = _tool_context(analytics_database, "get_kpi_summary")
    output = await get_kpi_summary_tool.on_invoke_tool(
        ctx, '{"period":"before_lss"}'
    )
    payload = json.loads(output)
    assert payload["ok"] is True
    assert payload["tool"] == "get_kpi_summary"
    assert payload["data"]["oee_shift_count"] == 2
    assert payload["data"]["shift_level_kpis"]["oee"]["mean"] == 0.6

    invalid = await get_kpi_summary_tool.on_invoke_tool(ctx, '{"period":"invalid"}')
    assert "error" in invalid.casefold()
    assert ctx.context.tool_call_count == 1


@pytest.mark.asyncio
async def test_tool_call_budget_stops_additional_analysis(analytics_database: Path) -> None:
    ctx = _tool_context(analytics_database, "get_kpi_summary", max_tools=1)
    first = await get_kpi_summary_tool.on_invoke_tool(ctx, "{}")
    assert json.loads(first)["ok"] is True
    second = await get_kpi_summary_tool.on_invoke_tool(ctx, "{}")
    assert "error" in second.casefold()
    assert ctx.context.tool_call_count == 1


@pytest.mark.asyncio
async def test_ml_tool_schema_and_compact_output(analytics_database: Path) -> None:
    ctx = _tool_context(analytics_database, "detect_anomalous_shifts")
    output = await detect_anomalous_shifts_tool.on_invoke_tool(
        ctx, '{"contamination":0.34,"max_results":2}'
    )
    payload = json.loads(output)
    assert payload["ok"] is True
    assert payload["tool"] == "detect_anomalous_shifts"
    assert payload["data"]["selected_shift_count"] == 3
    assert payload["data"]["returned_count"] <= 2
    assert "not confirmed failures" in payload["data"]["interpretation"]

    invalid = await detect_anomalous_shifts_tool.on_invoke_tool(
        ctx, '{"contamination":0.9}'
    )
    assert "error" in invalid.casefold()


@pytest.mark.asyncio
async def test_innovation_tool_separates_evidence_and_hypotheses(
    analytics_database: Path,
) -> None:
    output = await generate_improvement_ideas_tool.on_invoke_tool(
        _tool_context(analytics_database, "generate_improvement_ideas"),
        '{"max_results":2}',
    )
    payload = json.loads(output)
    assert payload["ok"] is True
    assert payload["data"]["returned_count"] == 2
    first = payload["data"]["ideas"][0]
    assert first["problem_or_observed_opportunity"]["statement_type"] == "verified_observation"
    assert first["improvement_hypothesis"]["statement_type"] == "hypothesis"
    assert first["autonomous_action_permitted"] is False
    invalid = await generate_improvement_ideas_tool.on_invoke_tool(
        _tool_context(analytics_database, "generate_improvement_ideas"),
        '{"max_results":0}',
    )
    assert "error" in invalid.casefold()


@pytest.mark.asyncio
async def test_tools_execute_stage2_functions_and_respect_classification(
    analytics_database: Path,
) -> None:
    comparison = json.loads(
        await compare_lss_periods_tool.on_invoke_tool(
            _tool_context(analytics_database, "compare_lss_periods"), "{}"
        )
    )["data"]
    rows = {row["metric"]: row for row in comparison["comparisons"]}
    assert rows["average_reported_oee"]["before_lss"] == 0.6
    assert rows["average_reported_oee"]["after_lss"] == 0.792
    assert rows["total_downtime_minutes"]["before_lss"] == 60
    assert rows["total_downtime_minutes"]["after_lss"] == 43
    assert rows["downtime_minutes_per_shift"]["after_lss"] == 43

    classified = json.loads(
        await analyze_downtime_tool.on_invoke_tool(
            _tool_context(analytics_database, "analyze_downtime"),
            json.dumps(
                {
                    "group_by": "stop_type",
                    "stop_reason": "NO PRODUCTION SCHEDULE",
                }
            ),
        )
    )["data"]
    assert classified["records"][0]["stop_type"] == "Planned - Not included in OEE"

    unplanned = json.loads(
        await analyze_downtime_tool.on_invoke_tool(
            _tool_context(analytics_database, "analyze_downtime"),
            json.dumps(
                {"group_by": "stop_reason", "stop_type": "Unplanned", "top_n": 5}
            ),
        )
    )["data"]
    assert unplanned["records"][0]["stop_reason"] == "JAM"
    assert unplanned["records"][0]["event_count"] == 2
    assert unplanned["records"][0]["total_duration_minutes"] == 45

    locations = json.loads(
        await analyze_stop_locations_tool.on_invoke_tool(
            _tool_context(analytics_database, "analyze_stop_locations"),
            '{"top_n":5}',
        )
    )["data"]
    assert locations["records"][0]["stop_location"] == "A"
    assert locations["records"][0]["total_duration_minutes"] == 53


@pytest.mark.asyncio
async def test_missing_credentials_are_reported_before_model_call(
    analytics_database: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    service = ManufacturingAgentService(_settings(analytics_database))
    with pytest.raises(AgentConfigurationError, match="OPENAI_API_KEY"):
        await service.ask("Compare OEE")


def test_environment_model_and_limits_are_validated(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MANUFACTURING_AGENT_MODEL", "test-model")
    monkeypatch.setenv("MANUFACTURING_AGENT_MAX_TURNS", "5")
    monkeypatch.setenv("MANUFACTURING_AGENT_MAX_TOOL_CALLS", "4")
    settings = AgentSettings.from_environment(load_environment_file=False)
    assert settings.model == "test-model"
    assert settings.max_turns == 5
    assert settings.max_tool_calls == 4
    monkeypatch.setenv("MANUFACTURING_AGENT_MAX_TURNS", "99")
    with pytest.raises(AgentConfigurationError, match="between 2 and 12"):
        AgentSettings.from_environment(load_environment_file=False)


@pytest.mark.asyncio
async def test_api_errors_are_wrapped_gracefully(analytics_database: Path) -> None:
    service = ManufacturingAgentService(
        _settings(analytics_database), model_override=ErrorModel([])
    )
    with pytest.raises(AgentExecutionError, match="OpenAI API request failed"):
        await service.ask("Compare OEE")


@pytest.mark.asyncio
async def test_mocked_multi_step_orchestration_and_actual_tool_trace(
    analytics_database: Path,
) -> None:
    model = SequenceModel(
        [
            [_tool_call("compare_lss_periods", {}, 1)],
            [
                _tool_call(
                    "analyze_downtime",
                    {"group_by": "stop_type", "top_n": 10},
                    2,
                )
            ],
            [
                _final_message(
                    _answer(
                        direct_answer=(
                            "Total downtime was lower after LSS, while downtime per shift was higher; "
                            "this is an exposure-normalization difference, not a causal conclusion."
                        ),
                        supporting_numerical_evidence=[
                            "Total downtime: 60 before versus 43 after.",
                            "Downtime per shift: 30 before versus 43 after.",
                        ],
                    ),
                    3,
                )
            ],
        ]
    )
    result = await ManufacturingAgentService(
        _settings(analytics_database), model_override=model
    ).ask("Explain why total downtime decreased while downtime per shift increased.")
    assert result.answer.tools_used == ["compare_lss_periods", "analyze_downtime"]
    assert result.usage["tool_calls"] == 2
    assert result.usage["requests"] == 3
    assert [step.event for step in result.execution_steps].count("tool_completed") == 2
    assert "60 before versus 43 after" in result.answer.supporting_numerical_evidence[0]


@pytest.mark.asyncio
async def test_mocked_agent_selects_ml_tool_without_api_call(
    analytics_database: Path,
) -> None:
    model = SequenceModel(
        [
            [_tool_call("detect_anomalous_shifts", {"contamination": 0.34}, 1)],
            [
                _final_message(
                    _answer(
                        direct_answer="One or more shifts carry unsupervised anomaly signals for investigation.",
                        limitations_and_uncertainty=[
                            "The flags are not confirmed failures or proven root causes."
                        ],
                    ),
                    2,
                )
            ],
        ]
    )
    result = await ManufacturingAgentService(
        _settings(analytics_database), model_override=model
    ).ask("Find unusual manufacturing shifts.")
    assert result.answer.tools_used == ["detect_anomalous_shifts"]
    assert result.usage["tool_calls"] == 1
    assert model.calls == 2


@pytest.mark.asyncio
async def test_mocked_agent_selects_innovation_tool_without_api_call(
    analytics_database: Path,
) -> None:
    model = SequenceModel(
        [
            [_tool_call("generate_improvement_ideas", {"max_results": 3}, 1)],
            [
                _final_message(
                    _answer(
                        direct_answer="The ranked items are hypotheses for controlled validation, not authorized process changes.",
                        limitations_and_uncertainty=[
                            "Scenario minutes are hypothetical arithmetic and no causal effect or ROI is established."
                        ],
                    ),
                    2,
                )
            ],
        ]
    )
    result = await ManufacturingAgentService(
        _settings(analytics_database), model_override=model
    ).ask("What improvement ideas should we investigate?")
    assert result.answer.tools_used == ["generate_improvement_ideas"]
    assert result.usage["tool_calls"] == 1
    assert model.calls == 2


@pytest.mark.asyncio
async def test_machine_level_question_reports_unavailable_data(
    analytics_database: Path,
) -> None:
    model = SequenceModel(
        [
            [
                _final_message(
                    _answer(
                        direct_answer=(
                            "Machine-level OEE is unavailable; the dataset contains only "
                            "line-level OEE per shift."
                        ),
                        limitations_and_uncertainty=[
                            "No machine-level OEE records exist in the validated database."
                        ],
                    ),
                    1,
                )
            ]
        ]
    )
    result = await ManufacturingAgentService(
        _settings(analytics_database), model_override=model
    ).ask("Which machine has the lowest OEE?")
    assert result.answer.tools_used == []
    assert "line-level" in result.answer.direct_answer


def test_unsupported_causal_claim_is_rejected() -> None:
    with pytest.raises(AgentReliabilityError, match="causal"):
        validate_agent_answer(
            AgentAnswer.model_validate(
                _answer(direct_answer="Lean Six Sigma caused OEE to improve.")
            )
        )
    validate_agent_answer(
        AgentAnswer.model_validate(
            _answer(
                direct_answer="OEE was higher after LSS.",
                limitations_and_uncertainty=[
                    "The data cannot establish that LSS caused the observed difference."
                ],
            )
        )
    )
    with pytest.raises(AgentReliabilityError, match="unverified root cause"):
        validate_agent_answer(
            AgentAnswer.model_validate(
                _answer(direct_answer="The root cause is manual brick handling, and the intervention will reduce downtime.")
            )
        )
    validate_agent_answer(
        AgentAnswer.model_validate(
            _answer(
                direct_answer="The root cause is not confirmed; manual brick handling is an observed category for investigation.",
                limitations_and_uncertainty=[
                    "The root cause and intervention effect are not confirmed."
                ],
            )
        )
    )


def test_evaluation_catalog_covers_required_scenarios() -> None:
    catalog = json.loads(Path("evals/stage3_scenarios.json").read_text(encoding="utf-8"))
    assert {item["id"] for item in catalog} == {
        "compare_oee_lss",
        "unplanned_downtime_causes",
        "total_vs_normalized_downtime",
        "stop_location_investigation",
        "machine_level_oee_unavailable",
        "no_production_schedule_classification",
    }
    available = {tool.name for tool in ANALYTICS_TOOLS}
    assert all(set(item["expected_tools"]) <= available for item in catalog)
