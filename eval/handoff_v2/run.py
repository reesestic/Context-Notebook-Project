"""Create isolated handoff-v2 fixture workspaces and validate accounting locally.

This first runner phase is intentionally dry-only. It never starts a client, reads
credentials, or writes into the user's normal Project Notebook data directory.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from metrics import resumed_usage_delta, token_totals
from report import report as build_report


ROOT = Path(__file__).resolve().parents[2]
EVAL = Path(__file__).resolve().parent
CONDITIONS = ("none", "agents_md", "notebook")
MODES = ("controlled_retrieval", "end_to_end_creation")
TOKENIZER_ID = "project-notebook-context-estimate/v1"


def _json_write(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _hash_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(65536), b""):
            digest.update(block)
    return digest.hexdigest()


def _copy_workspace(source: Path, destination: Path) -> dict[str, Any]:
    shutil.copytree(source, destination)
    files = []
    text_bytes = 0
    estimated_tokens = 0
    sys.path.insert(0, str(ROOT / "src"))
    from notebook.context import estimate_tokens

    for path in sorted(destination.rglob("*")):
        if not path.is_file() or path.is_symlink():
            continue
        rel = path.relative_to(destination).as_posix()
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            text = None
        entry = {"path": rel, "sha256": _hash_file(path), "bytes": path.stat().st_size}
        if text is not None:
            entry["estimated_text_tokens"] = estimate_tokens(text)
            text_bytes += len(text.encode("utf-8"))
            estimated_tokens += entry["estimated_text_tokens"]
        else:
            entry["estimated_text_tokens"] = None
        files.append(entry)
    return {
        "file_count": len(files), "text_bytes": text_bytes,
        "available_text_tokens": estimated_tokens,
        "tokenizer": TOKENIZER_ID, "files": files,
    }


def _seed_notebook(db_dir: Path, task: dict[str, Any], seed_path: Path) -> str:
    """Initialize a real, per-run Notebook DB using only the public store API."""
    sys.path.insert(0, str(ROOT / "src"))
    from notebook.store import Notebook

    memory_text = seed_path.read_text(encoding="utf-8")
    nb = Notebook(db_dir, mirror=False)
    project = nb.create_project(f"Dry fixture {task['task_id']}", summary=memory_text, source="user", via="seed")
    other_project = EVAL / task["workspace_fixture"] / "other_project" / "README.md"
    if other_project.is_file():
        nb.create_project(f"Unrelated {task['task_id']}", summary=other_project.read_text(encoding="utf-8"), source="user", via="seed")
    return project["id"]


def _empty_notebook(db_dir: Path, task: dict[str, Any]) -> None:
    """Prepare an isolated empty DB for a future end-to-end source session."""
    sys.path.insert(0, str(ROOT / "src"))
    from notebook.store import Notebook

    nb = Notebook(db_dir, mirror=False)
    other_project = EVAL / task["workspace_fixture"] / "other_project" / "README.md"
    if other_project.is_file():
        nb.create_project(f"Unrelated {task['task_id']}", summary=other_project.read_text(encoding="utf-8"), source="user", via="seed")


def _scaffold_one(batch_dir: Path, task_path: Path, task: dict[str, Any], condition: str, mode: str) -> dict[str, Any]:
    task_code = {"college_coding": "code", "research_sources": "research", "team_presentation": "present"}[task["domain"]]
    condition_code = {"none": "n", "agents_md": "a", "notebook": "b"}[condition]
    mode_code = {"controlled_retrieval": "c", "end_to_end_creation": "e"}[mode]
    run_id = f"{task_code}-{hashlib.sha256(task['task_id'].encode('utf-8')).hexdigest()[:4]}-{condition_code}-{mode_code}"
    run_root = batch_dir / "scaffolds" / run_id
    if run_root.exists():
        raise FileExistsError(f"refusing to overwrite existing run scaffold: {run_root}")
    source_workspace = run_root / "source_workspace"
    target_workspace = run_root / "target_workspace"
    fixture_workspace = EVAL / task["workspace_fixture"]
    source_manifest = _copy_workspace(fixture_workspace, source_workspace)
    target_manifest = _copy_workspace(fixture_workspace, target_workspace)
    seed_path = EVAL / task["memory_fixture"] if task.get("memory_fixture") else None
    controlled = mode == "controlled_retrieval"
    repo_note = None
    notebook_db = None
    memory_hash = None

    if condition == "agents_md":
        repo_note_path = target_workspace / "AGENTS.md"
        repo_note = repo_note_path.relative_to(run_root).as_posix()
        if controlled:
            if seed_path is None:
                raise ValueError(f"task has no memory_fixture: {task['task_id']}")
            shutil.copyfile(seed_path, repo_note_path)
            memory_hash = _hash_file(repo_note_path)
    elif condition == "notebook":
        notebook_dir = run_root / "notebook_db"
        notebook_db = (notebook_dir / "notebook.db").relative_to(run_root).as_posix()
        if controlled:
            if seed_path is None:
                raise ValueError(f"task has no memory_fixture: {task['task_id']}")
            _seed_notebook(notebook_dir, task, seed_path)
        else:
            _empty_notebook(notebook_dir, task)
        memory_hash = _hash_file(run_root / notebook_db)

    # Ensure the receiver cannot reach evaluator answer keys or another scaffold.
    forbidden = ["gold", "tasks", "runs", "scaffolds"]
    visible_paths = [p.relative_to(run_root).as_posix() for p in target_workspace.rglob("*")]
    if any(Path(path).parts[0] in forbidden for path in visible_paths if Path(path).parts):
        raise RuntimeError("target workspace contains an evaluator-only path")
    if source_workspace.resolve() == target_workspace.resolve():
        raise RuntimeError("source and receiving workspaces must be separate")

    isolation = {
        "run_root": run_root.relative_to(batch_dir).as_posix(),
        "source_workspace": source_workspace.relative_to(run_root).as_posix(),
        "target_workspace": target_workspace.relative_to(run_root).as_posix(),
        "notebook_db": notebook_db,
        "repo_note": repo_note,
        "fresh_client_sessions": False,
        "exclusive_paths_verified": True,
    }
    manifest = {
        "record_type": "dry_fixture_scaffold",
        "run_id": run_id,
        "task_id": task["task_id"],
        "condition": condition,
        "protocol_mode": mode,
        "status": "dry_run_not_executed",
        "code_sha": "389adc46c105bf683c821ecda7deae7a7eadd01d",
        "task_definition_sha256": _hash_file(task_path),
        "memory_snapshot_sha256": memory_hash,
        "isolation": isolation,
        "source_fixture_manifest": source_manifest,
        "target_fixture_manifest": target_manifest,
        "live_model_calls": 0,
        "note": "Fixture scaffold only. No agent session or performance measurement occurred.",
    }
    _json_write(run_root / "scaffold_manifest.json", manifest)
    return manifest


def _accounting_fixture(batch_dir: Path) -> dict[str, Any]:
    """Exercise cumulative target-session and resumed-turn accounting with dummy counters."""
    before = {"input": 4000, "cached_input": 1200, "output": 250}
    after = {"input": 4400, "cached_input": 1300, "output": 300}
    deltas = {key: resumed_usage_delta(before[key], after[key], "cumulative_session") for key in before}
    fixture_record = {
        "record_version": "0.1",
        "run_id": "dry_accounting_fixture",
        "batch_id": batch_dir.name,
        "task_id": "dry_fixture_validation",
        "condition": "notebook",
        "protocol_mode": "dry_fixture",
        "replicate": 1,
        "status": "dry_run",
        "started_at": datetime.now(timezone.utc).isoformat(),
        "code_sha": "389adc46c105bf683c821ecda7deae7a7eadd01d",
        "memory_snapshot_sha256": None,
        "isolation": {"run_root": "fixture_only", "source_workspace": "fixture_only/source", "target_workspace": "fixture_only/target", "notebook_db": None, "repo_note": None, "fresh_client_sessions": False, "exclusive_paths_verified": True},
        "experimental_factors": {"task_domain": "fixture_validation", "repository_scale": "not_applicable", "repository_file_count": None, "repository_text_bytes": None, "available_text_tokens": None, "available_text_tokenizer": "not_measured", "context_policy": "dry_fixture", "context_budget_tokens": None, "supplied_context_tokens": None, "supplied_context_tokenizer": "not_measured", "retrieved_item_ids": [], "relevant_context_tokens": None, "relevant_context_tokenizer": "not_measured"},
        "source": {"session_id": "fixture-source-1", "provider": "fixture", "model": "fixture-counter", "version": "n/a", "cli_version": "n/a"},
        "target": {"session_id": "fixture-target-1", "provider": "fixture", "model": "fixture-counter", "version": "n/a", "cli_version": "n/a"},
        "turns": {"source": 2, "target_before_followup": 3, "followup": 1},
        "tokens": {"source_input": 2500, "source_cached_input": 0, "source_output": 180, "target_input": before["input"], "target_cached_input": before["cached_input"], "target_output": before["output"], "followup_input_delta": deltas["input"], "followup_cached_input_delta": deltas["cached_input"], "followup_output_delta": deltas["output"], "usage_scope": "cumulative_session"},
        "time_seconds": {"setup": None, "source": None, "target": None, "followup": None, "human_active": None, "total_until_verified": None},
        "user_words": {"source_instructions": None, "initial_handoff": None, "followup": None, "correction": None, "manual_memory_transfer": None, "manual_transfer_steps": 0},
        "memory_operations": {"entries_created": None, "entries_updated": None, "artifacts_reviewed": None},
        "quality": {"initial": {"facts_correct": 0, "facts_wrong": 0, "facts_unknown": 0, "facts_total": 0, "checks_passed": 0, "checks_total": 0}, "final": {"facts_correct": 0, "facts_wrong": 0, "facts_unknown": 0, "facts_total": 0, "checks_passed": 0, "checks_total": 0}, "false_claims_committed": 0, "cross_project_leaks": 0, "verified_complete": False},
        "cost": {"basis": "dry_run", "source_provider_reported_usd": None, "target_provider_reported_usd": None, "followup_provider_reported_usd": None, "source_estimated_usd": None, "target_estimated_usd": None, "followup_estimated_usd": None, "price_date": None, "rate_card_id": None},
        "tool_calls": [], "mcp_calls": [], "artifacts": {"raw_log": "dry_accounting_events.json", "grader_output": None, "workspace_manifest": None, "notes": "Dummy counters validate accounting only; exclude from empirical results."},
    }
    totals = token_totals(fixture_record)
    validation = {
        "record_type": "dry_accounting_validation",
        "status": "passed" if deltas == {"input": 400, "cached_input": 100, "output": 50} else "failed",
        "live_model_calls": 0,
        "fixture_session_counts": {"source_sessions": 1, "receiving_sessions": 1, "followup_resumes_same_receiving_session": 1},
        "counters_before_resume": before,
        "counters_after_resume": after,
        "computed_followup_deltas": deltas,
        "computed_full_handoff_token_totals": {key: value["sum"] for key, value in totals.items()},
        "expected_followup_deltas": {"input": 400, "cached_input": 100, "output": 50},
        "expected_full_handoff_token_totals": {"input": 6900, "cached_input": 1300, "output": 480},
        "note": "All counters are artificial fixtures. They verify formulas and must not be reported as model measurements.",
    }
    _json_write(batch_dir / "dry_accounting_events.json", {"record": fixture_record, "fixture_only": True})
    _json_write(batch_dir / "record-dry_accounting.json", fixture_record)
    _json_write(batch_dir / "dry_validation.json", validation)
    if validation["computed_full_handoff_token_totals"] != validation["expected_full_handoff_token_totals"]:
        raise AssertionError("source, target, or resumed-session token total did not match expected fixture value")
    return validation


def run_dry(output_dir: Path | None = None, *, record_iteration: bool = True) -> Path:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    batch_dir = output_dir or (EVAL / "runs" / f"dry-validation-{stamp}")
    batch_dir = batch_dir.resolve()
    if batch_dir.exists():
        raise FileExistsError(f"refusing to overwrite existing output directory: {batch_dir}")
    batch_dir.mkdir(parents=True)
    task_files = sorted((EVAL / "tasks" / "dev").glob("*.json"))
    manifests = []
    for task_path in task_files:
        task = json.loads(task_path.read_text(encoding="utf-8"))
        for mode in MODES:
            for condition in CONDITIONS:
                manifests.append(_scaffold_one(batch_dir, task_path, task, condition, mode))
    source_paths = [str((batch_dir / "scaffolds" / item["run_id"] / item["isolation"]["source_workspace"]).resolve()) for item in manifests]
    target_paths = [str((batch_dir / "scaffolds" / item["run_id"] / item["isolation"]["target_workspace"]).resolve()) for item in manifests]
    notebook_paths = [str((batch_dir / "scaffolds" / item["run_id"] / item["isolation"]["notebook_db"]).resolve()) for item in manifests if item["isolation"]["notebook_db"]]
    scaffold_check = {
        "expected_scaffolds": len(task_files) * len(MODES) * len(CONDITIONS),
        "created_scaffolds": len(manifests),
        "unique_run_roots": len({item["isolation"]["run_root"] for item in manifests}),
        "unique_source_workspaces": len(set(source_paths)),
        "unique_target_workspaces": len(set(target_paths)),
        "unique_notebook_databases": len(set(notebook_paths)),
        "no_gold_in_receiver_workspaces": all(not (batch_dir / "scaffolds" / item["run_id"] / "target_workspace" / "gold").exists() for item in manifests),
        "all_paths_exclusive": all(item["isolation"]["exclusive_paths_verified"] for item in manifests),
    }
    _json_write(batch_dir / "scaffold_index.json", {"batch_id": batch_dir.name, "scaffolds": manifests, "checks": scaffold_check})
    validation = _accounting_fixture(batch_dir)
    report_dir = build_report(batch_dir, batch_dir / "report")
    report_summary = json.loads((report_dir / "summary.json").read_text(encoding="utf-8"))
    report_check = {"total_records": report_summary["total_records"], "empirical_records": report_summary["empirical_records"], "excluded_dry_records": report_summary["excluded_dry_records"], "reports_and_charts_written": all(((report_dir / "records.csv").exists(), (report_dir / "summary.json").exists(), (report_dir / "report.md").exists(), (report_dir / "charts" / "controlled_retrieval" / "quality.svg").exists(), (report_dir / "charts" / "end_to_end_creation" / "break_even.svg").exists()))}
    validation["report_validation"] = report_check
    _json_write(batch_dir / "dry_validation.json", validation)
    if not all((scaffold_check["expected_scaffolds"] == scaffold_check["created_scaffolds"], scaffold_check["unique_run_roots"] == len(manifests), scaffold_check["unique_source_workspaces"] == len(manifests), scaffold_check["unique_target_workspaces"] == len(manifests), scaffold_check["unique_notebook_databases"] == len(task_files) * len(MODES), scaffold_check["no_gold_in_receiver_workspaces"], scaffold_check["all_paths_exclusive"], validation["status"] == "passed", report_check["total_records"] == 1, report_check["empirical_records"] == 0, report_check["excluded_dry_records"] == 1, report_check["reports_and_charts_written"])):
        raise AssertionError("dry scaffold or accounting validation failed")
    iteration_event = {
        "event": "dry_harness_run", "protocol_version": "0.1", "base_sha": "389adc46c105bf683c821ecda7deae7a7eadd01d",
        "batch_id": batch_dir.name, "live_model_calls": 0, "scaffolds_created": len(manifests),
        "isolation_checks": scaffold_check, "accounting_status": validation["status"],
        "report_validation": report_check, "status": "passed", "empirical_claims": False,
    }
    _json_write(batch_dir / "iteration_event.json", iteration_event)
    if record_iteration:
        with (EVAL / "ITERATION_LOG.jsonl").open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(iteration_event, ensure_ascii=False) + "\n")
    return batch_dir


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="create isolated fixture scaffolds; required and does not call a model")
    parser.add_argument("--output", type=Path, help="new output directory; must not already exist")
    args = parser.parse_args()
    if not args.dry_run:
        parser.error("only --dry-run is implemented; live client execution is intentionally unavailable")
    try:
        batch = run_dry(args.output)
    except Exception as exc:
        event = {"event": "dry_harness_failure", "protocol_version": "0.1", "live_model_calls": 0, "status": "failed", "error_type": type(exc).__name__, "error": str(exc)[:1000]}
        with (EVAL / "ITERATION_LOG.jsonl").open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(event, ensure_ascii=False) + "\n")
        raise
    print(json.dumps({"batch_dir": str(batch), "status": "dry_validation_passed", "live_model_calls": 0}, indent=2))


if __name__ == "__main__":
    main()
