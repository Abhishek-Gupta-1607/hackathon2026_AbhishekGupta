from __future__ import annotations

import argparse
import asyncio
import json
import os
from collections import Counter

from src.agent import Agent, load_tickets
from src.llm_client import OpenAICompatibleLLM


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run autonomous support resolution agent")
    parser.add_argument("--tickets", default="data/tickets.json", help="Path to ticket JSON file")
    parser.add_argument("--out", default="audit_log.json", help="Path to output audit log")
    parser.add_argument("--dlq-out", default="dead_letter_queue.json", help="Path to dead-letter queue output")
    parser.add_argument("--concurrency", type=int, default=5, help="Concurrent ticket workers")
    parser.add_argument("--disable-llm", action="store_true", help="Disable LLM API usage and run heuristic-only")
    return parser.parse_args()


async def _run(args: argparse.Namespace) -> None:
    tickets = load_tickets(args.tickets)
    llm = OpenAICompatibleLLM.from_env()
    agent = Agent(concurrency=args.concurrency, llm=llm, enable_llm=not args.disable_llm)
    audits = await agent.run(tickets)

    with open(args.out, "w", encoding="utf-8") as f:
        json.dump([a.to_dict() for a in audits], f, indent=2)

    dlq_items = agent.dead_letter_items(audits)
    with open(args.dlq_out, "w", encoding="utf-8") as f:
        json.dump(dlq_items, f, indent=2)

    action_counts = Counter(a.final_action for a in audits)
    escalations = sum(1 for a in audits if a.escalated)
    print(f"Processed {len(audits)} tickets | Escalations: {escalations}")
    print("Actions:")
    for action, count in action_counts.items():
        print(f"  - {action}: {count}")
    print(f"LLM mode: {'enabled' if (not args.disable_llm and llm is not None) else 'fallback_only'}")
    print(f"Audit log written to: {os.path.abspath(args.out)}")
    print(f"Dead-letter queue written to: {os.path.abspath(args.dlq_out)}")


def main() -> None:
    args = parse_args()
    asyncio.run(_run(args))


if __name__ == "__main__":
    main()
