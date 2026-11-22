"""One-question live smoke test with an explicit paid-call confirmation gate."""

from __future__ import annotations

import argparse
import asyncio
import json

from manufacturing_ai.agent_config import AgentSettings
from manufacturing_ai.agent_core import ManufacturingAgentService


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run one live OpenAI Agents SDK smoke test (may incur API charges)"
    )
    parser.add_argument(
        "--confirm-paid-call",
        action="store_true",
        help="Required acknowledgment that this command will make a live API request",
    )
    parser.add_argument(
        "--question",
        default="Compare reported OEE before and after LSS without making a causal claim.",
    )
    return parser


async def _run(question: str) -> None:
    result = await ManufacturingAgentService(AgentSettings.from_environment()).ask(
        question, verbose=True
    )
    print(json.dumps(result.model_dump(mode="json"), indent=2))


def main() -> None:
    args = build_parser().parse_args()
    if not args.confirm_paid_call:
        raise SystemExit(
            "Refusing live API request without --confirm-paid-call. This test may incur charges."
        )
    asyncio.run(_run(args.question))


if __name__ == "__main__":
    main()
