"""Command-line interface for the Stage 3 manufacturing agent."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

from .agent_config import AgentConfigurationError, AgentSettings
from .agent_core import AgentExecutionError, ManufacturingAgentService
from .agent_models import AgentRunResult


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Ask evidence-based manufacturing questions using analytical tools"
    )
    parser.add_argument(
        "--question",
        action="append",
        help="Question to ask; repeat this option for multiple independent questions",
    )
    parser.add_argument("--interactive", action="store_true", help="Open a question prompt loop")
    parser.add_argument("--database", type=Path, help="Override the SQLite database path")
    parser.add_argument("--model", help="Override MANUFACTURING_AGENT_MODEL")
    parser.add_argument("--max-turns", type=int, help="Maximum model turns (2-12)")
    parser.add_argument("--max-tool-calls", type=int, help="Maximum analytical tool calls (1-20)")
    parser.add_argument("--verbose", action="store_true", help="Show model/tool execution steps on stderr")
    parser.add_argument("--json", action="store_true", help="Print dashboard-ready structured JSON")
    return parser


def _print_text(result: AgentRunResult) -> None:
    answer = result.answer
    print(f"\nAnswer\n{answer.direct_answer}")
    sections = (
        ("Supporting numerical evidence", answer.supporting_numerical_evidence),
        ("Analyses used", answer.tools_used),
        ("Important observations", answer.important_observations),
        ("Limitations and uncertainty", answer.limitations_and_uncertainty),
        ("Suggested next analytical steps", answer.suggested_next_analytical_steps),
    )
    for title, items in sections:
        print(f"\n{title}")
        if items:
            for item in items:
                print(f"- {item}")
        else:
            print("- None reported")


async def _run(args: argparse.Namespace) -> int:
    settings = AgentSettings.from_environment().with_overrides(
        database_path=args.database,
        model=args.model,
        max_turns=args.max_turns,
        max_tool_calls=args.max_tool_calls,
    )
    service = ManufacturingAgentService(settings)
    questions = list(args.question or [])
    if args.interactive:
        print("Interactive manufacturing agent. Type 'exit' or 'quit' to stop.")
        while True:
            try:
                question = input("manufacturing> ").strip()
            except EOFError:
                break
            if question.casefold() in {"exit", "quit"}:
                break
            if question:
                questions.append(question)
    if not questions:
        raise AgentConfigurationError("Provide --question or use --interactive")

    results = []
    for question in questions:
        result = await service.ask(question, verbose=args.verbose)
        results.append(result)
        if not args.json:
            if len(questions) > 1:
                print(f"\n{'=' * 72}\nQuestion: {question}")
            _print_text(result)
    if args.json:
        payload = [item.model_dump(mode="json") for item in results]
        print(json.dumps(payload[0] if len(payload) == 1 else payload, indent=2))
    return 0


def main() -> None:
    args = build_parser().parse_args()
    try:
        raise SystemExit(asyncio.run(_run(args)))
    except (AgentConfigurationError, AgentExecutionError) as exc:
        print(f"manufacturing-agent: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc


if __name__ == "__main__":
    main()
