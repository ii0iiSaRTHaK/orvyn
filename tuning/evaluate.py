"""Check the held-out dataset, or optionally compare live Guide Mode providers."""

import argparse
import json
import os
from pathlib import Path
import sys
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import llm


def examples():
    path = Path(__file__).with_name("val.jsonl")
    for line in path.read_text(encoding="utf-8").splitlines():
        contents = json.loads(line)["contents"]
        expected = json.loads(contents[-1]["parts"][0]["text"])
        messages = [{"role": "assistant" if turn["role"] == "model" else "user",
                     "content": turn["parts"][0]["text"]} for turn in contents[:-1]]
        yield messages, expected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", choices=("baseline", "vertex", "both"),
                        help="Call real providers. Each example may incur charges.")
    parser.add_argument("--limit", type=int, help="Maximum examples per provider")
    args = parser.parse_args()
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be positive")
    rows = list(examples())[:args.limit]
    for messages, expected in rows:
        if expected["playbook"] not in [None, *llm.PLAYBOOK_IDS] or not messages:
            raise ValueError("Invalid validation example")
    print(f"Validated {len(rows)} held-out examples.")
    if not args.live:
        return 0
    providers = ("baseline", "vertex") if args.live == "both" else (args.live,)
    failed = False
    for provider in providers:
        with patch.dict(os.environ):
            if provider == "vertex":
                os.environ["ORVYN_AI_PROVIDER"] = "vertex"
            else:
                os.environ.pop("ORVYN_AI_PROVIDER", None)
            scores = {"completed": 0, "playbook_matches": 0, "control_intent_matches": 0, "errors": 0}
            for messages, expected in rows:
                try:
                    actual = llm.chat({"messages": messages})
                    scores["completed"] += 1
                    scores["playbook_matches"] += actual["playbook"] == expected["playbook"]
                    scores["control_intent_matches"] += bool(actual.get("control_task")) == bool(expected["control_task"])
                except llm.ChatError as exc:
                    scores["errors"] += 1
                    print(f"{provider}: request failed with status {exc.status}")
            print(f"{provider}: {json.dumps(scores)}")
            failed |= scores["errors"] > 0
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
