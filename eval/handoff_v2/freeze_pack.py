"""Freeze the corrected editable v2 task/gold candidates into new immutable folders."""

from __future__ import annotations

import hashlib
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

EVAL = Path(__file__).resolve().parent
TASKS_SOURCE = EVAL / "tasks" / "v2"
GOLD_SOURCE = EVAL / "gold" / "v2"
TASKS_FROZEN = EVAL / "tasks" / "frozen_v2"
GOLD_FROZEN = EVAL / "gold" / "frozen_v2"
CONDITIONS = ["none", "agents_md", "notebook", "pasted_summary"]
PROTOCOL_MODES = ["controlled_retrieval", "end_to_end_creation"]


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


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
        raise ValueError(f"fixture escapes eval directory: {relative}")
    return candidate


def _workspace_manifest(fixture: str) -> list[dict[str, object]]:
    workspace = _safe_path(fixture)
    if not workspace.is_dir():
        raise ValueError(f"workspace fixture is not a directory: {fixture}")
    result = []
    for path in sorted(workspace.rglob("*")):
        if path.is_symlink():
            raise ValueError(f"workspace fixture contains a symlink: {path}")
        if path.is_file():
            result.append({
                "path": path.relative_to(EVAL).as_posix(),
                "sha256": _sha256(path),
                "bytes": path.stat().st_size,
            })
    if not result:
        raise ValueError(f"workspace fixture is empty: {fixture}")
    return result


def _validate_candidates() -> list[tuple[Path, Path, dict, dict, list[dict[str, object]]]]:
    task_paths = sorted(TASKS_SOURCE.glob("T[1-6]_*.json"))
    if len(task_paths) != 6:
        raise RuntimeError(f"expected six v2 candidate tasks; found {len(task_paths)}")
    pairs = []
    seen_ids: set[str] = set()
    for task_path in task_paths:
        task = json.loads(task_path.read_text(encoding="utf-8"))
        if task.get("task_version") != "2":
            raise ValueError(f"{task_path.name} is not task version 2")
        task_id = task.get("task_id")
        if not task_id or task_id in seen_ids:
            raise ValueError(f"missing or duplicate task id: {task_id}")
        seen_ids.add(task_id)
        gold_path = GOLD_SOURCE / f"{task.get('gold_id')}.json"
        if not gold_path.is_file():
            raise FileNotFoundError(f"gold missing for {task_id}: {gold_path}")
        gold = json.loads(gold_path.read_text(encoding="utf-8"))
        if gold.get("task_id") != task_id:
            raise ValueError(f"task/gold id mismatch for {task_id}")
        ids = [fact.get("id") for fact in gold.get("facts", [])]
        if not ids or any(not isinstance(item, str) or not item for item in ids):
            raise ValueError(f"gold fact ids missing for {task_id}")
        if any(f'"{item}"' not in task["receiving_prompt"] for item in ids):
            raise ValueError(f"receiver prompt does not expose every output field id for {task_id}")
        memory_path = _safe_path(task["memory_fixture"])
        if not memory_path.is_file():
            raise ValueError(f"memory fixture is not a file for {task_id}")
        workspace_files = _workspace_manifest(task["workspace_fixture"])
        if task_id == "T1_familiar_coding":
            prompt = task["receiving_prompt"].casefold()
            if "unfinished tasks only" not in prompt or "due date ascending" not in prompt:
                raise ValueError("T1 receiver prompt lacks the report filter/sort contract")
            if not any(check.get("kind") == "python_function_output" and check.get("function") == "report" for check in gold.get("checks", [])):
                raise ValueError("T1 gold lacks the behavioral report check")
        pairs.append((task_path, gold_path, task, gold, workspace_files))
    return pairs


def freeze_v2() -> Path:
    """Validate candidates and create a new frozen copy; never overwrite prior packs."""
    if TASKS_FROZEN.exists() or GOLD_FROZEN.exists():
        raise FileExistsError("refusing to overwrite an existing frozen v2 task/gold folder")
    pairs = _validate_candidates()
    TASKS_FROZEN.mkdir(parents=True)
    GOLD_FROZEN.mkdir(parents=True)
    tasks_out: list[dict[str, object]] = []
    for task_path, gold_path, task, _gold, workspace_files in pairs:
        task_out = TASKS_FROZEN / task_path.name
        gold_out = GOLD_FROZEN / gold_path.name
        shutil.copyfile(task_path, task_out)
        shutil.copyfile(gold_path, gold_out)
        prompt_sha = hashlib.sha256(
            (task["source_prompt"] + "\n" + task["receiving_prompt"]).encode("utf-8")
        ).hexdigest()
        tasks_out.append({
            "task_id": task["task_id"],
            "task_version": task["task_version"],
            "domain": task["domain"],
            "title": task["title"],
            "task_file": task_out.relative_to(EVAL).as_posix(),
            "task_sha256": _sha256(task_out),
            "gold_id": task["gold_id"],
            "gold_file": gold_out.relative_to(EVAL).as_posix(),
            "gold_sha256": _sha256(gold_out),
            "prompt_sha256": prompt_sha,
            "workspace_fixture": task["workspace_fixture"],
            "workspace_files": workspace_files,
            "memory_fixture": task["memory_fixture"],
            "memory_sha256": _sha256(_safe_path(task["memory_fixture"])),
        })
    manifest = {
        "freeze_id": "college_handoff_tasks_v2",
        "task_pack_version": "v2",
        "protocol_version": "0.1",
        "status": "frozen",
        "frozen_at": datetime.now(timezone.utc).isoformat(),
        "task_count": len(tasks_out),
        "task_ids": [task["task_id"] for task in tasks_out],
        "conditions": CONDITIONS,
        "protocol_modes": PROTOCOL_MODES,
        "task_matrix_cells_per_version": len(tasks_out) * len(CONDITIONS) * len(PROTOCOL_MODES),
        "change_rule": "Any prompt, workspace, seed, or gold change requires a new task-pack version and bridge plan. Preserve v1 and v2 runs.",
        "gold_isolation": "Gold files are evaluator-only and never copied into source or receiver workspaces.",
        "v1_to_v2_change": "Expose output field names and specify T1 report behavior with a deterministic behavioral check. Expected facts remain hidden.",
        "tasks": tasks_out,
    }
    manifest_path = TASKS_FROZEN / "TASK_FREEZE.json"
    _write_json(manifest_path, manifest)
    event = {
        "event": "task_pack_frozen",
        "task_pack": "v2",
        "manifest": manifest_path.relative_to(EVAL).as_posix(),
        "manifest_sha256": _sha256(manifest_path),
        "task_count": len(tasks_out),
        "task_ids": [task["task_id"] for task in tasks_out],
        "task_hashes": {task["task_id"]: task["task_sha256"] for task in tasks_out},
        "gold_hashes": {task["task_id"]: task["gold_sha256"] for task in tasks_out},
        "live_model_calls": 0,
        "status": "passed",
        "empirical_claims": False,
    }
    with (EVAL / "ITERATION_LOG.jsonl").open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(event, ensure_ascii=False) + "\n")
    return manifest_path


if __name__ == "__main__":
    print(freeze_v2())
