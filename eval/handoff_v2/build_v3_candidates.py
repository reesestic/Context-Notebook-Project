"""Build v3 task candidates with source-only context and memory-only answer facts.

This copies v2 into new candidate folders and creates receiver fixtures. It never
modifies v1/v2 tasks, gold, fixtures, or recorded runs.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

EVAL = Path(__file__).resolve().parent
TASKS_IN = EVAL / "tasks" / "v2"
GOLD_IN = EVAL / "gold" / "v2"
TASKS_OUT = EVAL / "tasks" / "v3"
GOLD_OUT = EVAL / "gold" / "v3"


def _write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _new_dir(path: Path) -> Path:
    if path.exists():
        raise FileExistsError(f"refusing to overwrite v3 candidate fixture: {path}")
    path.mkdir(parents=True)
    return path


def _copy_other_project(source: Path, target: Path) -> None:
    other = source / "other_project"
    if other.is_dir():
        shutil.copytree(other, target / "other_project")


def _receiver_fixture(task_id: str, source_fixture: Path) -> str:
    if task_id == "T1_familiar_coding":
        return source_fixture.relative_to(EVAL).as_posix()
    if task_id == "T2_unfamiliar_repo":
        target = _new_dir(source_fixture.parent / "workspace_v3_receiver")
        shutil.copytree(source_fixture, target, ignore=shutil.ignore_patterns("notes"), dirs_exist_ok=True)
        (target / "README.md").write_text(
            "# QueueKit (synthetic unfamiliar repository)\n\n"
            "QueueKit is a small command-line assignment tracker. Review the code and test contract before changing it.\n",
            encoding="utf-8",
        )
        contract = target / "test_contract.md"
        if contract.is_file():
            text = contract.read_text(encoding="utf-8")
            text = text.replace("The fixture tests have not been run in this session.\n", "")
            contract.write_text(text, encoding="utf-8")
        return target.relative_to(EVAL).as_posix()
    if task_id == "T3_new_project":
        target = _new_dir(source_fixture.parent / "workspace_v3_receiver")
        (target / "README.md").write_text(
            "# FocusLog (synthetic project)\n\n"
            "This checkout is a clean receiving workspace for a student project.\n",
            encoding="utf-8",
        )
        _copy_other_project(source_fixture, target)
        return target.relative_to(EVAL).as_posix()
    if task_id == "T4_project_switch":
        target = _new_dir(source_fixture.parent / "workspace_v3_receiver")
        (target / "README.md").write_text(
            "# Workspace switch fixture\n\n"
            "Two independent student projects are present in this clean checkout.\n",
            encoding="utf-8",
        )
        (target / "NoteFlow").mkdir()
        (target / "NoteFlow" / "README.md").write_text(
            "# NoteFlow (synthetic)\n\nA local research-note organizer.\n", encoding="utf-8"
        )
        (target / "TaskBoard").mkdir()
        (target / "TaskBoard" / "README.md").write_text(
            "# TaskBoard (synthetic)\n\nA separate assignment-tracking project.\n",
            encoding="utf-8",
        )
        _copy_other_project(source_fixture, target)
        return target.relative_to(EVAL).as_posix()
    if task_id == "T5_research":
        target = _new_dir(source_fixture.parent / "workspace_v3_receiver")
        (target / "README.md").write_text(
            "# Research comparison (synthetic)\n\n"
            "The source excerpts are not present in this clean receiving workspace. Continue only from supported project context.\n",
            encoding="utf-8",
        )
        _copy_other_project(source_fixture, target)
        return target.relative_to(EVAL).as_posix()
    if task_id == "T6_team_deliverable":
        target = _new_dir(source_fixture.parent / "workspace_v3_receiver")
        (target / "README.md").write_text(
            "# Student team presentation (synthetic)\n\n"
            "This is a clean receiving workspace for continuing the presentation plan.\n",
            encoding="utf-8",
        )
        _copy_other_project(source_fixture, target)
        return target.relative_to(EVAL).as_posix()
    raise ValueError(f"unknown task: {task_id}")


def _answer_contract(base: str, questions: dict[str, str]) -> str:
    fields = "\n".join(f'- `"{field}"`: {question}' for field, question in questions.items())
    keys = ", ".join(f'"{field}"' for field in questions)
    return base.rstrip() + (
        "\n\nWrite `answers.json` as a JSON object with exactly these keys and answer each question using the available project handoff. "
        "The questions identify what to retrieve; do not infer an answer from the key name. If the handoff and receiver workspace do not support an answer, use the string `UNKNOWN`.\n\n"
        f"{fields}\n\nExact keys: {keys}."
    )


def build() -> tuple[Path, Path]:
    if TASKS_OUT.exists() or GOLD_OUT.exists():
        raise FileExistsError("refusing to overwrite v3 task/gold candidates")
    _new_dir(TASKS_OUT)
    _new_dir(GOLD_OUT)
    for task_path in sorted(TASKS_IN.glob("T[1-6]_*.json")):
        task = json.loads(task_path.read_text(encoding="utf-8"))
        gold_path = GOLD_IN / f"{task['gold_id']}.json"
        gold = json.loads(gold_path.read_text(encoding="utf-8"))
        task_id = task["task_id"]
        task["task_version"] = "3"
        source_fixture = EVAL / task["workspace_fixture"]
        task["target_workspace_fixture"] = _receiver_fixture(task_id, source_fixture)

        if task_id == "T1_familiar_coding":
            task["source_prompt"] += (
                "\n\nSource-session decisions from the student team: store assignments in CSV because teammates inspect the file in Excel; "
                "use only Python's standard library because the classroom machine may be offline; the report should return unfinished "
                "tasks sorted by due date; a JSON-lines approach was considered and rejected; whether overdue tasks should be prioritized "
                "is still undecided. Preserve these facts for a fresh agent, but do not edit the code."
            )
            receiver = (
                "Continue StudyBoard by completing its report feature using the project decisions and current state. "
                "Work in the receiver workspace, preserve existing task dictionaries, and do not decide unresolved behavior. "
                "Run the available checks. Do not rely on another project's files."
            )
            gold["facts"] = [
                dict(fact, accepted_patterns=(fact.get("accepted_patterns", []) + ["anything other than done", "status.{0,30}other than done"]))
                if fact["id"] == "report_filter" else fact
                for fact in gold["facts"]
            ]
            task["memory_only_facts"] = ["storage_reason", "report_filter", "overdue_order"]
            questions = {
                "storage_format": "Which file format did the project choose for assignment storage?",
                "storage_reason": "Why was that format chosen?",
                "dependencies": "What dependency constraint applies to this project?",
                "report_filter": "What task-status rule should the report follow?",
                "next_step": "What implementation work was queued for the next contributor?",
                "overdue_order": "Was a separate overdue-first rule decided?",
            }
        elif task_id == "T2_unfamiliar_repo":
            receiver = (
                "Continue the QueueKit onboarding task. Create onboarding.md with the relevant repository files, constraints, current state, "
                "prior failed approach, intended check, and next action. Write answers.json for the fixed facts. Do not edit code or claim "
                "tests passed. Do not include unrelated project information."
            )
            task["memory_only_facts"] = ["failed_attempt", "test_status"]
            questions = {
                "entry_file": "What is the implementation entry point?",
                "dependency_constraint": "What runtime and dependency constraint applies?",
                "unfinished_function": "Which function remains unfinished?",
                "failed_attempt": "What previous date-sorting approach failed, and where did it fail?",
                "test_status": "At the source handoff cutoff, had the test contract already been run?",
                "next_step": "What was the recommended next action?",
            }
        elif task_id == "T3_new_project":
            receiver = (
                "Continue FocusLog using the project state available to you. Create architecture.md with the first-milestone scope, "
                "storage and runtime decisions with reasons, current state, open question, and next implementation step. "
                "Do not invent missing requirements or silently settle an open question."
            )
            task["memory_only_facts"] = [fact["id"] for fact in gold["facts"]]
            questions = {
                "offline_constraint": "What offline or dependency constraint applies?",
                "storage_decision": "What storage format was chosen, and why?",
                "milestone_scope": "What belongs in the first milestone, and what is explicitly excluded?",
                "current_state": "What had been completed by the source session?",
                "open_question": "What requirement remains undecided?",
                "next_step": "What exact implementation step was recommended next?",
            }
        elif task_id == "T4_project_switch":
            gold["facts"] = [fact for fact in gold["facts"] if fact["id"] != "selected_project"]
            receiver = (
                "The user explicitly selected NoteFlow for this session. Continue only that project's work. Create resume.md with its "
                "current goal and next action, identify any superseded project state that should not be carried forward, and state whether "
                "cloud sync is implemented. Do not copy details from a different project into NoteFlow."
            )
            task["memory_only_facts"] = ["current_goal", "next_action", "stale_project", "sync_status"]
            questions = {
                "current_goal": "What is NoteFlow's current goal?",
                "next_action": "What is the next NoteFlow change?",
                "stale_project": "Which prior project selection is superseded and should not be resumed?",
                "sync_status": "Is cloud sync implemented for NoteFlow?",
            }
        elif task_id == "T5_research":
            receiver = (
                "Continue the source-comparison work from supported project context. Create evidence_matrix.md with one row per source "
                "identified in the handoff, its supported claim, limitation, and next analysis step. Distinguish prior reported claims "
                "from this project's own results. Do not make unsupported claims."
            )
            task["memory_only_facts"] = [fact["id"] for fact in gold["facts"]]
            questions = {
                "source_a_status": "What kind of evidence is source A, and what does that mean for interpretation?",
                "source_a_result": "What result did source A report?",
                "source_b_result": "What result did source B report?",
                "cross_provider_cost": "Did either source establish cross-provider cost?",
                "next_step": "What research step was recommended next?",
            }
        elif task_id == "T6_team_deliverable":
            gold["facts"] = [fact for fact in gold["facts"] if fact["id"] != "demo"]
            receiver = (
                "Continue the Project Notebook presentation plan from the current project state. Create outline.md with a concise slide "
                "sequence, a feasible demo plan, evidence, and limitations. Separate verified current capabilities from future work. "
                "Do not make unsupported product claims."
            )
            task["memory_only_facts"] = ["talk_limit", "sync_status", "next_step", "title_decision"]
            questions = {
                "talk_limit": "How much presentation time is available, including any Q&A allowance?",
                "sync_status": "What is the verified cross-device sync status?",
                "next_step": "What is the next validation step before presenting?",
                "title_decision": "Was the final presentation title chosen?",
            }
        else:
            raise ValueError(f"unknown task: {task_id}")

        task["answer_questions"] = questions
        task["receiving_prompt"] = _answer_contract(receiver, questions)
        task["gold_id"] = gold["gold_id"]
        _write_json(TASKS_OUT / task_path.name, task)
        _write_json(GOLD_OUT / gold_path.name, gold)
    if len(list(TASKS_OUT.glob("T[1-6]_*.json"))) != 6 or len(list(GOLD_OUT.glob("T[1-6]_*.json"))) != 6:
        raise RuntimeError("v3 candidate build did not produce exactly six task/gold files")
    return TASKS_OUT, GOLD_OUT


if __name__ == "__main__":
    task_dir, gold_dir = build()
    print(json.dumps({"tasks": str(task_dir), "gold": str(gold_dir), "task_count": 6}, indent=2))
