"""Validate and freeze v3 handoff tasks without changing earlier packs."""

from __future__ import annotations

import hashlib
import json
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path

EVAL = Path(__file__).resolve().parent
PACK_NAME = "v3"
PACK_VERSION = "3"
TASKS_SOURCE = EVAL / "tasks" / "v3"
GOLD_SOURCE = EVAL / "gold" / "v3"
TASKS_FROZEN = EVAL / "tasks" / "frozen_v3"
GOLD_FROZEN = EVAL / "gold" / "frozen_v3"
CONDITIONS = ["none", "agents_md", "notebook", "pasted_summary"]
PROTOCOL_MODES = ["controlled_retrieval", "end_to_end_creation"]
EXPECTED_IDS = {
    "T1_familiar_coding", "T2_unfamiliar_repo", "T3_new_project",
    "T4_project_switch", "T5_research", "T6_team_deliverable",
}


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(65536), b""):
            digest.update(block)
    return digest.hexdigest()


def _write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _safe_path(relative: str) -> Path:
    root = EVAL.resolve()
    rel = Path(relative)
    if rel.is_absolute() or ".." in rel.parts:
        raise ValueError(f"fixture path must stay below eval directory: {relative}")
    candidate = root / rel
    if not candidate.exists():
        raise FileNotFoundError(f"fixture missing: {relative}")
    current = candidate
    while current != root:
        if current.is_symlink():
            raise ValueError(f"fixture path contains a symlink: {relative}")
        current = current.parent
    candidate = candidate.resolve(strict=True)
    if not candidate.is_relative_to(root):
        raise ValueError(f"fixture escapes the evaluation directory: {relative}")
    return candidate


def _workspace_files(relative: str) -> list[dict[str, object]]:
    workspace = _safe_path(relative)
    if not workspace.is_dir():
        raise ValueError(f"fixture is not a directory: {relative}")
    files = []
    for path in sorted(workspace.rglob("*")):
        if path.is_symlink():
            raise ValueError(f"workspace fixture contains a symlink: {path}")
        if path.is_file():
            files.append({
                "path": path.relative_to(EVAL).as_posix(),
                "sha256": _sha256(path),
                "bytes": path.stat().st_size,
            })
    if not files:
        raise ValueError(f"workspace fixture is empty: {relative}")
    return files


def _validate_candidates() -> list[dict[str, object]]:
    task_paths = sorted(TASKS_SOURCE.glob("T[1-6]_*.json"))
    if len(task_paths) != 6:
        raise RuntimeError(f"expected six v3 task candidates, found {len(task_paths)}")
    candidates = []
    for task_path in task_paths:
        task = json.loads(task_path.read_text(encoding="utf-8"))
        if task.get("task_version") != PACK_VERSION:
            raise ValueError(f"{task_path.name} is not task pack version {PACK_VERSION}")
        task_id = task.get("task_id")
        gold_path = GOLD_SOURCE / f"{task.get('gold_id')}.json"
        if not gold_path.is_file():
            raise FileNotFoundError(f"gold file is missing for {task_id}")
        gold = json.loads(gold_path.read_text(encoding="utf-8"))
        if gold.get("task_id") != task_id:
            raise ValueError(f"task/gold ID mismatch for {task_id}")
        fact_ids = [fact.get("id") for fact in gold.get("facts", [])]
        if not fact_ids or len(fact_ids) != len(set(fact_ids)):
            raise ValueError(f"gold fact IDs are empty or duplicated for {task_id}")
        questions = task.get("answer_questions")
        if not isinstance(questions, dict) or set(questions) != set(fact_ids):
            raise ValueError(f"answer questions must match gold fact IDs for {task_id}")
        if not set(task.get("memory_only_facts", [])) <= set(fact_ids):
            raise ValueError(f"memory-only fact IDs are not present in gold for {task_id}")
        receiving_prompt = task.get("receiving_prompt", "")
        if any(f'"{fact_id}"' not in receiving_prompt for fact_id in fact_ids):
            raise ValueError(f"receiver prompt omits an answer key for {task_id}")
        if any(not isinstance(question, str) or not question.strip() for question in questions.values()):
            raise ValueError(f"empty answer question for {task_id}")
        source_fixture = task.get("workspace_fixture")
        target_fixture = task.get("target_workspace_fixture")
        if not target_fixture:
            raise ValueError(f"receiver fixture is required in v3 for {task_id}")
        source_files = _workspace_files(source_fixture)
        target_files = _workspace_files(target_fixture)
        memory_path = _safe_path(task["memory_fixture"])
        if not memory_path.is_file():
            raise ValueError(f"memory fixture is not a file for {task_id}")
        for fact in gold["facts"]:
            if not any(re.search(pattern, str(fact.get("expected", "")), re.IGNORECASE)
                       for pattern in fact.get("accepted_patterns", [])):
                raise ValueError(f"canonical expected answer is not accepted by the rubric: {task_id}:{fact.get('id')}")
            for pattern in fact.get("accepted_patterns", []):
                re.compile(pattern, re.IGNORECASE)
        visible_text = receiving_prompt + "\n" + "\n".join(
            path.read_text(encoding="utf-8", errors="ignore")
            for path in sorted((_safe_path(target_fixture)).rglob("*"))
            if path.is_file() and not path.is_symlink()
        )
        facts_by_id = {fact["id"]: fact for fact in gold["facts"]}
        memory_text = memory_path.read_text(encoding="utf-8", errors="ignore")
        for fact_id in task["memory_only_facts"]:
            if not any(re.search(pattern, memory_text, re.IGNORECASE | re.DOTALL)
                       for pattern in facts_by_id[fact_id].get("accepted_patterns", [])):
                raise ValueError(f"memory-only fact is not supported by its seed memory: {task_id}:{fact_id}")
            for pattern in facts_by_id[fact_id].get("accepted_patterns", []):
                if re.search(pattern, visible_text, re.IGNORECASE | re.DOTALL):
                    raise ValueError(f"receiver-visible task/workspace leaks memory-only fact {fact_id} in {task_id}: {pattern}")
        candidates.append({
            "task_path": task_path,
            "gold_path": gold_path,
            "task": task,
            "gold": gold,
            "source_files": source_files,
            "target_files": target_files,
            "memory_path": memory_path,
        })
    if {item["task"]["task_id"] for item in candidates} != EXPECTED_IDS:
        raise ValueError("candidate pack must contain exactly the six specified task IDs")
    return candidates


def freeze_pack() -> Path:
    if TASKS_FROZEN.exists() or GOLD_FROZEN.exists():
        raise FileExistsError(f"refusing to overwrite an existing frozen {PACK_NAME} task pack")
    candidates = _validate_candidates()
    TASKS_FROZEN.mkdir(parents=True)
    GOLD_FROZEN.mkdir(parents=True)
    manifest_tasks = []
    for item in candidates:
        task_path, gold_path = item["task_path"], item["gold_path"]
        task_out = TASKS_FROZEN / task_path.name
        gold_out = GOLD_FROZEN / gold_path.name
        shutil.copyfile(task_path, task_out)
        shutil.copyfile(gold_path, gold_out)
        task = item["task"]
        prompt_sha = hashlib.sha256((task["source_prompt"] + "\n" + task["receiving_prompt"]).encode("utf-8")).hexdigest()
        source_files = item["source_files"]
        target_files = item["target_files"]
        manifest_tasks.append({
            "task_id": task["task_id"], "task_version": task["task_version"],
            "domain": task["domain"], "title": task["title"],
            "task_file": task_out.relative_to(EVAL).as_posix(), "task_sha256": _sha256(task_out),
            "gold_id": task["gold_id"], "gold_file": gold_out.relative_to(EVAL).as_posix(),
            "gold_sha256": _sha256(gold_out), "prompt_sha256": prompt_sha,
            "workspace_fixture": task["workspace_fixture"],
            "workspace_files": source_files, "source_workspace_files": source_files,
            "target_workspace_fixture": task["target_workspace_fixture"],
            "target_workspace_files": target_files,
            "memory_fixture": task["memory_fixture"],
            "memory_sha256": _sha256(item["memory_path"]),
            "memory_only_facts": task["memory_only_facts"],
        })
    manifest = {
        "freeze_id": f"college_handoff_tasks_{PACK_NAME}",
        "task_pack_version": PACK_NAME, "protocol_version": "0.1", "status": "frozen",
        "frozen_at": datetime.now(timezone.utc).isoformat(),
        "task_count": len(manifest_tasks), "task_ids": [item["task_id"] for item in manifest_tasks],
        "conditions": CONDITIONS, "protocol_modes": PROTOCOL_MODES,
        "task_matrix_cells_per_version": len(manifest_tasks) * len(CONDITIONS) * len(PROTOCOL_MODES),
        "change_rule": "Any change to prompts, source or target fixtures, seed memory, or gold requires a new task pack; preserve every prior pack and run.",
        "gold_isolation": "Gold is evaluator-only and is never copied into source or target workspaces.",
        "change_from_v2": "Receiver fixtures are isolated from source-only briefs/notes; answer keys have neutral questions; memory-only facts are separately identified and checked for answer-pattern leakage.",
        "tasks": manifest_tasks,
    }
    manifest_path = TASKS_FROZEN / "TASK_FREEZE.json"
    _write_json(manifest_path, manifest)
    event = {
        "event": "task_pack_frozen", "task_pack": PACK_NAME,
        "manifest": manifest_path.relative_to(EVAL).as_posix(),
        "manifest_sha256": _sha256(manifest_path), "task_count": len(manifest_tasks),
        "task_ids": manifest["task_ids"],
        "task_hashes": {item["task_id"]: item["task_sha256"] for item in manifest_tasks},
        "gold_hashes": {item["task_id"]: item["gold_sha256"] for item in manifest_tasks},
        "source_fixture_file_counts": {item["task_id"]: len(item["source_workspace_files"]) for item in manifest_tasks},
        "target_fixture_file_counts": {item["task_id"]: len(item["target_workspace_files"]) for item in manifest_tasks},
        "live_model_calls": 0, "status": "passed", "empirical_claims": False,
    }
    with (EVAL / "ITERATION_LOG.jsonl").open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(event, ensure_ascii=False) + "\n")
    return manifest_path


def freeze_v3() -> Path:
    return freeze_pack()


if __name__ == "__main__":
    print(freeze_v3())
