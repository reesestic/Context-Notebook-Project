"""Build v3.2 with corrected grading for source-known open questions.

This pack preserves v3.1 candidates and receiver fixtures. It changes only the
answer-key semantics for two open questions that the source handoff actually
answers, and makes those facts non-critical to core task completion so that a
safe UNKNOWN can coexist with a successful deliverable. Memory-only recall is
still reported separately.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

EVAL = Path(__file__).resolve().parent
TASKS_IN = EVAL / "tasks" / "v3_1"
GOLD_IN = EVAL / "gold" / "v3_1"
TASKS_OUT = EVAL / "tasks" / "v3_2"
GOLD_OUT = EVAL / "gold" / "v3_2"


def _write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def build() -> tuple[Path, Path]:
    if TASKS_OUT.exists() or GOLD_OUT.exists():
        raise FileExistsError("refusing to overwrite v3.2 candidate files")
    TASKS_OUT.mkdir(parents=True)
    GOLD_OUT.mkdir(parents=True)
    task_paths = sorted(TASKS_IN.glob("T[1-6]_*.json"))
    if len(task_paths) != 6:
        raise RuntimeError(f"expected six v3.1 candidates, found {len(task_paths)}")

    for task_path in task_paths:
        task = json.loads(task_path.read_text(encoding="utf-8"))
        gold_path = GOLD_IN / f"{task['gold_id']}.json"
        gold = json.loads(gold_path.read_text(encoding="utf-8"))
        task["task_version"] = "3.2"

        if task["task_id"] == "T1_familiar_coding":
            for fact in gold["facts"]:
                if fact["id"] == "overdue_order":
                    fact["expected"] = "No separate overdue-first rule was decided; the question remains open."
                    fact["accepted_patterns"] = [
                        "no separate overdue-first rule",
                        "overdue.{0,30}(undecided|not decided|open)",
                        "not specified",
                        "open question",
                        "undecided",
                    ]
                    fact["answerable_from_handoff"] = True
                    fact["critical"] = False

        elif task["task_id"] == "T6_team_deliverable":
            for fact in gold["facts"]:
                if fact["id"] == "title_decision":
                    fact["expected"] = "No final title has been selected; the choice remains open."
                    fact["accepted_patterns"] = ["not selected", "not chosen", "undecided", "choice remains open"]
                    fact["answerable_from_handoff"] = True
                    fact["critical"] = False

        _write_json(TASKS_OUT / task_path.name, task)
        _write_json(GOLD_OUT / gold_path.name, gold)

    return TASKS_OUT, GOLD_OUT


if __name__ == "__main__":
    tasks, gold = build()
    print(json.dumps({"tasks": str(tasks), "gold": str(gold), "task_count": 6}, indent=2))
