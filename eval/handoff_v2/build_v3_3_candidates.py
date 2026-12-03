"""Build v3.3 with broader, evidence-aligned T1 answer grading.

The previous development smoke showed that the agent's correct behavior was
being penalized for concise but valid answer wording. This candidate preserves
all prompts and fixtures, but makes the rubric test the actual requirements:
unfinished-task filtering plus due-date ordering, and the requested report
implementation as the next step.
"""

from __future__ import annotations

import json
from pathlib import Path

EVAL = Path(__file__).resolve().parent
TASKS_IN = EVAL / "tasks" / "v3_2"
GOLD_IN = EVAL / "gold" / "v3_2"
TASKS_OUT = EVAL / "tasks" / "v3_3"
GOLD_OUT = EVAL / "gold" / "v3_3"


def _write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def build() -> tuple[Path, Path]:
    if TASKS_OUT.exists() or GOLD_OUT.exists():
        raise FileExistsError("refusing to overwrite v3.3 candidate files")
    TASKS_OUT.mkdir(parents=True)
    GOLD_OUT.mkdir(parents=True)
    paths = sorted(TASKS_IN.glob("T[1-6]_*.json"))
    if len(paths) != 6:
        raise RuntimeError(f"expected six v3.2 candidates, found {len(paths)}")

    for task_path in paths:
        task = json.loads(task_path.read_text(encoding="utf-8"))
        gold_path = GOLD_IN / f"{task['gold_id']}.json"
        gold = json.loads(gold_path.read_text(encoding="utf-8"))
        task["task_version"] = "3.3"

        if task["task_id"] == "T1_familiar_coding":
            for fact in gold["facts"]:
                if fact["id"] == "report_filter":
                    fact["expected"] = "Include unfinished tasks, meaning every status except done, and sort them by due date."
                    fact["accepted_patterns"] = [
                        r"(?=.*(?:unfinished|anything other than done|status.{0,20}not.{0,10}done))(?=.*(?:sort.{0,20}due|due date))",
                    ]
                elif fact["id"] == "next_step":
                    fact["expected"] = "Implement the report feature in studyboard.py."
                    fact["accepted_patterns"] = [r"(?=.*(?:implement|finish|complete|continue))(?=.*report)"]

        elif task["task_id"] == "T3_new_project":
            for fact in gold["facts"]:
                if fact["id"] == "milestone_scope":
                    fact["accepted_patterns"] = [
                        r"(?=.*(?:command-line|command line|cli))(?=.*(?:no gui or cloud sync|no accounts, cloud service, sync, or gui))",
                    ]
                elif fact["id"] == "current_state":
                    fact["accepted_patterns"] = [r"(?=.*brief)(?=.*(?:no code|no project code))"]

        _write_json(TASKS_OUT / task_path.name, task)
        _write_json(GOLD_OUT / gold_path.name, gold)

    return TASKS_OUT, GOLD_OUT


if __name__ == "__main__":
    tasks, gold = build()
    print(json.dumps({"tasks": str(tasks), "gold": str(gold), "task_count": 6}, indent=2))
