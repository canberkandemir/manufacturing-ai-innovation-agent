"""Secure environment configuration for the Stage 3 agent."""

from __future__ import annotations

import os
from dataclasses import dataclass, replace
from pathlib import Path

from dotenv import load_dotenv


class AgentConfigurationError(RuntimeError):
    """Raised when live-agent configuration is missing or invalid."""


def _bounded_integer(name: str, default: int, minimum: int, maximum: int) -> int:
    raw = os.environ.get(name, str(default))
    try:
        value = int(raw)
    except ValueError as exc:
        raise AgentConfigurationError(f"{name} must be an integer") from exc
    if not minimum <= value <= maximum:
        raise AgentConfigurationError(
            f"{name} must be between {minimum} and {maximum}; got {value}"
        )
    return value


def _boolean(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    normalized = raw.strip().casefold()
    if normalized in {"1", "true", "yes", "on"}:
        return True
    if normalized in {"0", "false", "no", "off"}:
        return False
    raise AgentConfigurationError(f"{name} must be a boolean value")


@dataclass(frozen=True)
class AgentSettings:
    database_path: Path
    model: str
    max_turns: int
    max_tool_calls: int
    enable_tracing: bool

    @classmethod
    def from_environment(cls, *, load_environment_file: bool = True) -> "AgentSettings":
        if load_environment_file:
            load_dotenv(override=False)
        model = os.environ.get("MANUFACTURING_AGENT_MODEL") or os.environ.get(
            "OPENAI_DEFAULT_MODEL", "gpt-5.6-luna"
        )
        if not model.strip():
            raise AgentConfigurationError("Agent model must not be blank")
        return cls(
            database_path=Path(
                os.environ.get(
                    "MANUFACTURING_DATABASE_PATH", "data/processed/manufacturing.sqlite"
                )
            ),
            model=model.strip(),
            max_turns=_bounded_integer("MANUFACTURING_AGENT_MAX_TURNS", 6, 2, 12),
            max_tool_calls=_bounded_integer(
                "MANUFACTURING_AGENT_MAX_TOOL_CALLS", 8, 1, 20
            ),
            enable_tracing=_boolean("MANUFACTURING_AGENT_ENABLE_TRACING", False),
        )

    def with_overrides(
        self,
        *,
        database_path: Path | None = None,
        model: str | None = None,
        max_turns: int | None = None,
        max_tool_calls: int | None = None,
    ) -> "AgentSettings":
        updated = replace(
            self,
            database_path=database_path or self.database_path,
            model=model or self.model,
            max_turns=max_turns if max_turns is not None else self.max_turns,
            max_tool_calls=(
                max_tool_calls if max_tool_calls is not None else self.max_tool_calls
            ),
        )
        if not 2 <= updated.max_turns <= 12:
            raise AgentConfigurationError("max_turns must be between 2 and 12")
        if not 1 <= updated.max_tool_calls <= 20:
            raise AgentConfigurationError("max_tool_calls must be between 1 and 20")
        return updated

    @staticmethod
    def require_api_key() -> None:
        if not os.environ.get("OPENAI_API_KEY", "").strip():
            raise AgentConfigurationError(
                "OPENAI_API_KEY is not set. Copy .env.example to .env, add a valid key, "
                "or export the variable before running manufacturing-agent."
            )
