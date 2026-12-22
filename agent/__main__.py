"""Command-line entry point for the UnderCover Agent."""

import sys
from uuid import uuid4

from agent import main as agent_main


def main(argv: list[str]) -> int:
    """Run the agent on the waiting queue or on one claim ID."""
    if not argv:
        for line in agent_main.run_queue():
            print(line)
        return 0
    if argv[0] in {"-h", "--help"}:
        print("Usage: uv run -m agent [CLAIM_ID]")
        return 0
    if len(argv) != 1:
        print("Usage: uv run -m agent [CLAIM_ID]", file=sys.stderr)
        return 2
    claim_id = argv[0]
    thread_id = f"{claim_id}-{uuid4().hex[:8]}"
    print(agent_main.run(claim_id, thread_id))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
