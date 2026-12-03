"""Render the README results tables from eval/results-<writer>.json (no numbers typed by hand).

    python -m eval.report [extractive|gemini|openai]
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

ROWS = [
    ("no_routing", "**No routing** (search all domains) - *shipped default*"),
    ("keyword_hard", "Keyword intent -> hard domain filter"),
    ("embedding_hard", "Embedding intent -> hard domain filter"),
    ("keyword_soft", "Keyword intent -> soft boost (+0.02)"),
    ("embedding_soft", "Embedding intent -> soft boost (+0.02)"),
    ("oracle_hard", "*True domain -> hard filter (upper bound)*"),
]


def table(split: dict) -> str:
    lines = [
        "| Configuration | hit@1 | hit@4 | MRR | Citation correct | Refusal acc. | False refusals | p50 / p95 ms |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for key, label in ROWS:
        c = split["configs"][key]
        lines.append(
            f"| {label} | {c['hit_at_1']}% | {c['hit_at_k']}% | {c['mrr']:.3f} | "
            f"{c['citation_correctness']}% | {c['refusal_accuracy']}% | "
            f"{c['false_refusal_rate']}% | {c['latency_ms_median']} / {c['latency_ms_p95']} |"
        )
    return "\n".join(lines)


def main() -> None:
    name = sys.argv[1] if len(sys.argv) > 1 else "extractive"
    r = json.loads((HERE / f"results-{name}.json").read_text(encoding="utf-8"))
    for name in ("held_out_test", "all"):
        s = r[name]
        ia = s["intent_accuracy"]
        print(
            f"\n### {name} - {s['n_questions']} questions "
            f"({s['n_answerable']} answerable, {s['n_unanswerable']} unanswerable)\n"
        )
        print(f"Intent accuracy: keyword **{ia['keyword']}%**, embedding **{ia['embedding']}%**\n")
        print(table(s))
    print("\nSettings:", r["settings"])


if __name__ == "__main__":
    main()
