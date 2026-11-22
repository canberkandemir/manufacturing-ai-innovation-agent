"""Structured inputs, outputs, and runtime records for the Stage 3 agent."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from threading import Lock
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class AgentAnswer(BaseModel):
    """Strict dashboard-ready final answer produced by the manufacturing agent."""

    model_config = ConfigDict(extra="forbid")

    direct_answer: str = Field(min_length=1, description="Concise answer to the question.")
    supporting_numerical_evidence: list[str] = Field(
        description="Evidence copied or derived only from analytical tool results."
    )
    tools_used: list[str] = Field(
        description="Analytical tool names used during this investigation."
    )
    important_observations: list[str] = Field(
        description="Important distinctions, conflicts, or contextual observations."
    )
    limitations_and_uncertainty: list[str] = Field(
        description="Missing data, uncertainty, and limits on interpretation."
    )
    suggested_next_analytical_steps: list[str] = Field(
        description="Concrete follow-up analyses supported by available tools or new data."
    )


class ExecutionStep(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event: str
    detail: str


class AgentRunResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: str
    model: str
    answer: AgentAnswer
    execution_steps: list[ExecutionStep]
    usage: dict[str, int]


class ToolBudgetExceeded(RuntimeError):
    """Raised when an agent exceeds the configured analytical tool budget."""


@dataclass
class AnalyticsAgentContext:
    database_path: Path
    max_tool_calls: int
    tool_call_count: int = 0
    tools_used: list[str] = field(default_factory=list)
    _lock: Lock = field(default_factory=Lock, repr=False)

    def consume_tool_call(self, tool_name: str) -> None:
        with self._lock:
            if self.tool_call_count >= self.max_tool_calls:
                raise ToolBudgetExceeded(
                    f"Analytical tool-call limit ({self.max_tool_calls}) reached"
                )
            self.tool_call_count += 1
            self.tools_used.append(tool_name)


def json_compatible(value: Any) -> Any:
    """Recursively assert that a value can be represented by JSON primitives."""
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, list):
        return [json_compatible(item) for item in value]
    if isinstance(value, dict):
        return {str(key): json_compatible(item) for key, item in value.items()}
    raise TypeError(f"Tool output contains non-JSON value: {type(value).__name__}")
