"""Create a new immutable task pack from v1 without overwriting frozen files."""

from __future__ import annotations

import hashlib
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path


EVAL = Path(__file__).resolve().parent
TASKS_V1 = EVAL / "tasks" / "frozen"
GOLD_V1 = EVAL / "gold" / "frozen"
TASKS_V2 = EVAL / "tasks" / "v2"
GOLD_V2 = EVAL / "gold" / "v2"
CONDITIONS = ["none", "agents_md", "notebook", "pasted_summary"]
PROTOCOL_MODES = ["controlled_retrieval", "end_to_end_creation"]


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _workspace_manifest(fixture: str) -> list[dict[str, object]]:
    root = EVAL / fixture
    result = []
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.is_symlink():
            continue
        result.append({
            "path": path.relative_to(EVAL).as_posix(),
            "sha256": _sha256(path),
            "bytes": path.stat().st_size,
        })
    return result


def freeze_v2() -> Path:
    """Copy v1, expose answer-field names, and hash the new immutable pack."""
    if TASKS_V2.exists() or GOLD_V2.exists():
        raise FileExistsError("refusing to overwrite an existing v2 task or gold folder")
    TASKS_V2.mkdir(parents=True)
    GOLD_V2.mkdir(parents=True)
    tasks_out: list[dict[str, object]] = []
    for task_path in sorted(TASKS_V1.glob("T[1-6]_*.json")):
        task = json.loads(task_path.read_text(encoding="utf-8"))
        gold_path = GOLD_V1 / f"{task['gold_id']}.json"
        gold = json.loads(gold_path.read_text(encoding="utf-8"))
        ids = [fact["id"] for fact in gold["facts"]]
        field_list = ", ".join(f'"{fact_id}"' for fact_id in ids)
        task["task_version"] = "2"
        task["receiving_prompt"] += (
            "\n\nWrite `answers.json` as a JSON object with exactly these fact-ID keys: "
            f"{field_list}. Give each key a concise string value based on the available "
            "handoff and task context. Use `UNKNOWN` only when the context does not support "
            "an answer; do not guess or use unrelated-project information. The field names "
            "are an output format, not answers."
        )
        task_out = TASKS_V2 / task_path.name
        gold_out = GOLD_V2 / gold_path.name
        _write_json(task_out, task)
        shutil.copyfile(gold_path, gold_out)

        workspace_files = _workspace_manifest(task["workspace_fixture"])
        prompt_sha = hashlib.sha256(
            (task["source_prompt"] + "\n" + task["receiving_prompt"]).encode("utf-8")
        ).hexdigest()
        tasks_out.append({
            "task_id": task["task_id"],
            "task_version": "2",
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
            "memory_sha256": _sha256(EVAL / task["memory_fixture"]),
        })

    if len(tasks_out) != 6:
        raise RuntimeError(f"expected six v1 tasks; found {len(tasks_out)}")
    manifest = {
        "freeze_id": "college_handoff_tasks_v2",
        "task_pack_version": "2",
        "protocol_version": "0.1",
        "status": "frozen_v2_for_cross_model_evaluation",
        "frozen_at": datetime.now(timezone.utc).isoformat(),
        "task_count": len(tasks_out),
        "task_ids": [task["task_id"] for task in tasks_out],
        "conditions": CONDITIONS,
        "protocol_modes": PROTOCOL_MODES,
        "task_matrix_cells_per_version": len(tasks_out) * len(CONDITIONS) * len(PROTOCOL_MODES),
        "change_rule": "Preserve v1 and every run record. Any edit to v2 prompts, workspace, seed memory, or gold requires task_version 3 and new hashes; use a new pack directory.",
        "gold_isolation": "Gold files are evaluator-only and never copied to source or receiver workspaces.",
        "v1_to_v2_change": "Only receiver output contracts now list the answer-field IDs. Expected answers remain hidden. No prior live task runs exist, so v2 is the first formal comparison pack.",
        "tasks": tasks_out,
    }
    manifest_path = TASKS_V2 / "TASK_FREEZE.json"
    _write_json(manifest_path, manifest)
    return manifest_path


if __name__ == "__main__":
    print(freeze_v2())
