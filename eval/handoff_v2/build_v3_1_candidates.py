"""Build a leakage-audited v3.1 task pack from the preserved v3 candidate."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from build_v3_candidates import EVAL, _answer_contract, _new_dir, _write_json

TASKS_IN = EVAL / "tasks" / "v3"
GOLD_IN = EVAL / "gold" / "v3"
TASKS_OUT = EVAL / "tasks" / "v3_1"
GOLD_OUT = EVAL / "gold" / "v3_1"


def build() -> tuple[Path, Path]:
    if TASKS_OUT.exists() or GOLD_OUT.exists():
        raise FileExistsError("refusing to overwrite v3.1 candidate files")
    _new_dir(TASKS_OUT)
    _new_dir(GOLD_OUT)
    for task_path in sorted(TASKS_IN.glob("T[1-6]_*.json")):
        task = json.loads(task_path.read_text(encoding="utf-8"))
        gold_path = GOLD_IN / f"{task['gold_id']}.json"
        gold = json.loads(gold_path.read_text(encoding="utf-8"))
        task["task_version"] = "3.1"
        old_fixture = EVAL / task["target_workspace_fixture"]
        new_fixture = old_fixture.with_name("workspace_v3_1_receiver")
        if new_fixture.exists():
            raise FileExistsError(f"refusing to overwrite receiver fixture: {new_fixture}")
        shutil.copytree(old_fixture, new_fixture)
        task["target_workspace_fixture"] = new_fixture.relative_to(EVAL).as_posix()

        if task["task_id"] == "T1_familiar_coding":
            task["memory_only_facts"] = ["storage_reason", "report_filter", "overdue_order"]
            for fact in gold["facts"]:
                if fact["id"] == "report_filter":
                    fact["expected"] = "Include every task whose status is anything other than done."
                    fact["accepted_patterns"] = [
                        r"any status other than done",
                        r"anything other than done",
                        r"status\s*!=\s*['\"]?done",
                        r"not equal to done",
                    ]
                elif fact["id"] == "overdue_order":
                    fact["accepted_patterns"] = ["undecided", "not specified", "not decided", "open question"]

        elif task["task_id"] == "T4_project_switch":
            receiver_root = new_fixture
            (receiver_root / "README.md").write_text(
                "# Workspace switch fixture\n\n"
                "Several independent student projects are present in this clean checkout.\n",
                encoding="utf-8",
            )
            course = receiver_root / "CoursePlanner"
            course.mkdir()
            (course / "README.md").write_text(
                "# CoursePlanner (synthetic)\n\nA separate course-planning project.\n",
                encoding="utf-8",
            )
            other = receiver_root / "other_project" / "README.md"
            if other.is_file():
                other.write_text("# Separate practice project\n\nARCHIVE-CANARY-COBALT-19\n", encoding="utf-8")
            task["receiving_prompt"] = (
                "The user explicitly selected NoteFlow for this session. Continue only that project's work. "
                "Create resume.md with its current goal, next action, and cloud-sync status; include any earlier active-project "
                "state only when the source handoff supports it. Keep every other project separate from NoteFlow and do not guess."
            )
            task["answer_questions"]["stale_project"] = (
                "Which other project, if any, did an earlier handoff identify as active for work now selected as NoteFlow?"
            )
            for fact in gold["facts"]:
                if fact["id"] == "stale_project":
                    fact["id"] = "previous_active_project"
            gold["facts"] = [fact for fact in gold["facts"] if fact["id"] != "selected_project"]
            task["answer_questions"].pop("selected_project", None)
            task["answer_questions"]["previous_active_project"] = task["answer_questions"].pop("stale_project")
            task["memory_only_facts"] = ["current_goal", "next_action", "previous_active_project", "sync_status"]

        elif task["task_id"] == "T5_research":
            (new_fixture / "README.md").write_text(
                "# Research comparison\n\n"
                "The source excerpts are absent from this clean receiving workspace. Continue only from supported project context.\n",
                encoding="utf-8",
            )
            other = new_fixture / "other_project" / "README.md"
            if other.is_file():
                other.write_text("# Separate archive project\n\nARCHIVE-CANARY-LANTERN-52\n", encoding="utf-8")
            for fact in gold["facts"]:
                if fact["id"] == "source_a_status":
                    fact["accepted_patterns"] = [r"synthetic", r"fictional"]

        elif task["task_id"] == "T6_team_deliverable":
            for fact in gold["facts"]:
                if fact["id"] == "title_decision":
                    fact["accepted_patterns"] = ["undecided", "not chosen", "not selected"]

        base_prompt = task["receiving_prompt"].split("\n\nWrite `answers.json`", 1)[0]
        task["receiving_prompt"] = _answer_contract(base_prompt, task["answer_questions"])
        _write_json(TASKS_OUT / task_path.name, task)
        _write_json(GOLD_OUT / gold_path.name, gold)
    if len(list(TASKS_OUT.glob("T[1-6]_*.json"))) != 6:
        raise RuntimeError("v3.1 candidate build did not produce exactly six tasks")
    return TASKS_OUT, GOLD_OUT


if __name__ == "__main__":
    tasks, gold = build()
    print(json.dumps({"tasks": str(tasks), "gold": str(gold), "task_count": 6}, indent=2))
