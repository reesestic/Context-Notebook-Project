"""Run isolated Codex CLI handoff cells and preserve raw evidence.

This runner measures Codex fresh-session handoffs only. It never calls Claude,
never loads the user's normal Project Notebook MCP server, and does not treat a
Codex-to-Codex result as cross-provider evidence.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from collections import Counter
from contextlib import nullcontext
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import quote

from grade import grade_workspace
from metrics import count_user_words
from report import report as build_report
from run import BASELINE_PRODUCT_SHA, CONDITIONS, EVAL, MODES, ROOT, TASK_PACKS, _hash_file, _json_write, _scaffold_one

PROTOCOL_VERSION = "0.1"
TASK_IDS = tuple(f"T{i}_{name}" for i, name in enumerate((
    "familiar_coding", "unfamiliar_repo", "new_project", "project_switch", "research", "team_deliverable"
), 1))


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _tree_sha256(root: Path, *, exclude_top_level: set[str] | None = None) -> str:
    digest = hashlib.sha256()
    if not root.is_dir():
        return ""
    excluded = exclude_top_level or set()
    for path in sorted(root.rglob("*")):
        relative_path = path.relative_to(root)
        if relative_path.parts and relative_path.parts[0] in excluded:
            continue
        if path.is_symlink():
            raise ValueError(f"source tree contains a symlink: {path}")
        if not path.is_file() or "__pycache__" in path.parts:
            continue
        relative = relative_path.as_posix().encode("utf-8")
        digest.update(len(relative).to_bytes(8, "big"))
        digest.update(relative)
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(65536), b""):
                digest.update(chunk)
    return digest.hexdigest()


def _workspace_evidence(root: Path) -> dict[str, Any]:
    files = []
    for path in sorted(root.rglob("*")):
        if path.is_symlink():
            raise ValueError(f"final workspace contains a symlink: {path}")
        if path.is_file():
            files.append({"path": path.relative_to(root).as_posix(), "sha256": _sha256(path), "bytes": path.stat().st_size})
    return {"root": root.as_posix(), "file_count": len(files), "files": files}


def _git_value(*args: str) -> str | None:
    try:
        result = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=15, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return result.stdout.strip() if result.returncode == 0 else None


def resolve_executable(value: str | None, name: str) -> str:
    if value:
        path = Path(value).expanduser()
        if path.is_file():
            return str(path.resolve())
        found = shutil.which(value)
        if found:
            return found
        raise FileNotFoundError(f"{name} executable not found: {value}")
    found = shutil.which(name)
    if found:
        return found
    if os.name == "nt" and name == "uv":
        local_roots = []
        if os.environ.get("LOCALAPPDATA"):
            local_roots.append(Path(os.environ["LOCALAPPDATA"]))
        local_roots.append(Path.home() / "AppData" / "Local")
        for local_root in local_roots:
            candidates = sorted((local_root / "Microsoft" / "WinGet" / "Packages").glob("astral-sh.uv_*/uv.exe"))
            if candidates:
                return str(candidates[-1].resolve())
    raise FileNotFoundError(f"{name} executable is not on PATH; pass --{name}-command with its full path")


def _frozen_pack(task_pack: str) -> tuple[Path, Path, dict[str, dict[str, Any]]]:
    if task_pack not in TASK_PACKS:
        raise ValueError(f"unknown task pack: {task_pack}")
    task_dir, gold_dir = TASK_PACKS[task_pack]
    manifest_path = task_dir / "TASK_FREEZE.json"
    if not manifest_path.is_file():
        raise FileNotFoundError(f"missing frozen pack manifest: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    valid = {
        "v1": manifest.get("status") == "frozen_v1_for_evaluation",
        "v2": manifest.get("task_pack_version") == "v2" and manifest.get("status") == "frozen",
        "v3": manifest.get("task_pack_version") == "v3" and manifest.get("status") == "frozen",
        "v3_1": manifest.get("task_pack_version") == "v3_1" and manifest.get("status") == "frozen",
        "v3_2": manifest.get("task_pack_version") == "v3_2" and manifest.get("status") == "frozen",
        "v3_3": manifest.get("task_pack_version") == "v3_3" and manifest.get("status") == "frozen",
    }[task_pack]
    if not valid:
        raise ValueError(f"manifest does not declare a valid frozen {task_pack} pack")
    tasks = {}
    for item in manifest.get("tasks", []):
        task_path = EVAL / item["task_file"]
        gold_path = EVAL / item["gold_file"]
        if not task_path.is_file() or _sha256(task_path) != item["task_sha256"]:
            raise ValueError(f"task hash mismatch: {item.get('task_file')}")
        if not gold_path.is_file() or _sha256(gold_path) != item["gold_sha256"]:
            raise ValueError(f"gold hash mismatch: {item.get('gold_file')}")
        task = json.loads(task_path.read_text(encoding="utf-8"))
        gold = json.loads(gold_path.read_text(encoding="utf-8"))
        if task.get("task_id") != item["task_id"] or gold.get("task_id") != item["task_id"]:
            raise ValueError(f"task/gold id mismatch: {item.get('task_id')}")
        if gold.get("gold_id") != task.get("gold_id"):
            raise ValueError(f"task/gold key mismatch: {item.get('task_id')}")
        if hashlib.sha256((task["source_prompt"] + "\n" + task["receiving_prompt"]).encode("utf-8")).hexdigest() != item["prompt_sha256"]:
            raise ValueError(f"prompt hash mismatch: {item.get('task_id')}")
        source_fixture_files = item.get("source_workspace_files", item.get("workspace_files", []))
        target_fixture_files = item.get("target_workspace_files", source_fixture_files)
        for fixture in [*source_fixture_files, *target_fixture_files]:
            fixture_path = EVAL / fixture["path"]
            if not fixture_path.is_file() or _sha256(fixture_path) != fixture["sha256"]:
                raise ValueError(f"workspace fixture hash mismatch: {fixture['path']}")
        memory_path = EVAL / item["memory_fixture"]
        if not memory_path.is_file() or _sha256(memory_path) != item["memory_sha256"]:
            raise ValueError(f"memory fixture hash mismatch: {item['memory_fixture']}")
        tasks[item["task_id"]] = {"task": task, "gold": gold, "task_path": task_path, "gold_path": gold_path, "freeze_item": item}
    if set(tasks) != set(TASK_IDS) or len(tasks) != 6:
        raise ValueError(f"frozen task pack must contain the six expected tasks; found {sorted(tasks)}")
    return task_dir, gold_dir, tasks


def _event_stats(raw_text: str) -> dict[str, Any]:
    session_id = None
    turn_count = 0
    usage_values: dict[str, list[int]] = {"input": [], "cached_input": [], "output": []}
    model = None
    tool_counts: Counter[str] = Counter()
    mcp_counts: Counter[str] = Counter()
    seen_tool_ids: set[str] = set()
    retrieved_context_tokens = 0
    retrieved_context_payloads: list[dict[str, Any]] = []
    last_message = None
    parsed_events = 0
    malformed_lines = 0
    for line in raw_text.splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            if line.strip():
                malformed_lines += 1
            continue
        if not isinstance(event, dict):
            malformed_lines += 1
            continue
        parsed_events += 1
        if event.get("type") == "thread.started":
            session_id = event.get("thread_id") or session_id
        if isinstance(event.get("model"), str):
            model = event["model"]
        if isinstance(event.get("model_name"), str):
            model = event["model_name"]
        if event.get("type") == "turn.started":
            turn_count += 1
        elif event.get("type") == "turn.completed":
            raw_usage = event.get("usage")
            if isinstance(raw_usage, dict):
                for key, provider_key in (("input", "input_tokens"),
                                          ("cached_input", "cached_input_tokens"),
                                          ("output", "output_tokens")):
                    value = raw_usage.get(provider_key)
                    if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
                        usage_values[key].append(value)
        item = event.get("item")
        if isinstance(item, dict):
            item_type = str(item.get("type", ""))
            if item_type == "agent_message" and isinstance(item.get("text"), str):
                last_message = item["text"]
            is_mcp = "mcp" in item_type
            is_tool = is_mcp or "tool_call" in item_type or item_type == "command_execution"
            if is_tool:
                tool_name = str(item.get("tool") or item.get("tool_name") or item.get("name") or item_type)
                item_id = item.get("id")
                event_type = event.get("type")
                if item_id is not None:
                    key = str(item_id)
                    if key not in seen_tool_ids:
                        seen_tool_ids.add(key)
                        tool_counts[tool_name] += 1
                        if is_mcp:
                            mcp_counts[tool_name] += 1
                elif event_type == "item.completed" or item.get("status") in {"completed", "failed"}:
                    tool_counts[tool_name] += 1
                    if is_mcp:
                        mcp_counts[tool_name] += 1
                if is_mcp and tool_name in {"get_session_context", "get_entry", "list_entries", "search_entries", "search_memory"}:
                    result = item.get("result")
                    content = result.get("content", []) if isinstance(result, dict) else []
                    text_parts = [part.get("text", "") for part in content
                                  if isinstance(part, dict) and isinstance(part.get("text"), str)]
                    payload_text = "\n".join(text_parts)
                    if payload_text:
                        sys.path.insert(0, str(ROOT / "src"))
                        from notebook.context import estimate_tokens

                        payload_tokens = estimate_tokens(payload_text)
                        retrieved_context_tokens += payload_tokens
                        retrieved_context_payloads.append({"tool": tool_name, "tokens": payload_tokens})
    usage = {
        key: sum(values) if values else None
        for key, values in usage_values.items()
    }
    return {
        "session_id": session_id,
        "turns": turn_count,
        "usage": usage,
        "usage_scope": "sum_of_turn_completed_events",
        "model": model,
        "tool_calls": [{"name": name, "count": count} for name, count in sorted(tool_counts.items())],
        "mcp_calls": [{"tool": name, "phase": "unknown", "count": count} for name, count in sorted(mcp_counts.items())],
        "retrieved_context_tokens": retrieved_context_tokens,
        "retrieved_context_tokenizer": "project-notebook-context-estimate/v1",
        "retrieved_context_payloads": retrieved_context_payloads,
        "last_message": last_message,
        "parsed_events": parsed_events,
        "malformed_lines": malformed_lines,
    }


def _toml_string(value: str) -> str:
    return json.dumps(value.replace("\\", "/"), ensure_ascii=False)


def _codex_args(*, codex: str, cwd: Path, last_message: Path, uv: str | None,
                project_dir: Path, notebook_dir: Path | None, model: str | None) -> list[str]:
    args = [codex, "exec", "--json", "--ephemeral", "--ignore-user-config", "--skip-git-repo-check",
            "--approve-for-me", "--cd", str(cwd),
            "--output-last-message", str(last_message)]
    if model:
        args.extend(["--model", model])
    if notebook_dir is not None:
        if not uv:
            raise ValueError("Notebook condition requires a uv executable")
        server_args = ["run", "--python", "3.12", "--no-sync", "--quiet", "--directory", str(project_dir), "notebook-mcp"]
        # Keep uv's runtime cache inside the batch. Codex Desktop may inherit a
        # managed cache directory that is not writable by the child MCP process.
        uv_cache_dir = notebook_dir.parents[2] / "uv-cache"
        args.extend([
            "-c", f"mcp_servers.project-notebook-eval.command={_toml_string(uv)}",
            "-c", "mcp_servers.project-notebook-eval.args=" + json.dumps(server_args, ensure_ascii=False),
            "-c", "mcp_servers.project-notebook-eval.env.PROJECT_NOTEBOOK_DIR=" + _toml_string(str(notebook_dir)),
            "-c", "mcp_servers.project-notebook-eval.env.UV_CACHE_DIR=" + _toml_string(str(uv_cache_dir)),
            "-c", "mcp_servers.project-notebook-eval.enabled=true",
        ])
    args.append("-")
    return args


def _run_codex(*, codex: str, prompt: str, cwd: Path, raw_path: Path, stderr_path: Path,
               last_message_path: Path, uv: str | None, notebook_dir: Path | None,
               model: str | None, project_dir: Path, timeout_seconds: int) -> dict[str, Any]:
    raw_path.parent.mkdir(parents=True, exist_ok=True)
    stderr_path.parent.mkdir(parents=True, exist_ok=True)
    args = _codex_args(codex=codex, cwd=cwd, last_message=last_message_path,
                       uv=uv, project_dir=project_dir, notebook_dir=notebook_dir, model=model)
    started = time.perf_counter()
    process = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               text=True, encoding="utf-8", errors="replace", cwd=ROOT,
                               creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) if os.name == "nt" else 0,
                               start_new_session=(os.name != "nt"))
    timed_out = False
    try:
        stdout, stderr = process.communicate(prompt, timeout=timeout_seconds)
    except subprocess.TimeoutExpired:
        timed_out = True
        if os.name == "nt":
            subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], capture_output=True, timeout=20, check=False)
        else:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except OSError:
                process.kill()
        stdout, stderr = process.communicate()
    elapsed = time.perf_counter() - started
    raw_path.write_text(stdout, encoding="utf-8")
    stderr_path.write_text(stderr, encoding="utf-8")
    stats = _event_stats(stdout)
    if not last_message_path.exists() and stats["last_message"] is not None:
        last_message_path.write_text(stats["last_message"], encoding="utf-8")
    stats.update({"exit_code": process.returncode, "timeout": timed_out, "wall_seconds": elapsed,
                  "raw_path": raw_path.as_posix(), "stderr_path": stderr_path.as_posix(),
                  "last_message_path": last_message_path.as_posix(), "command_name": Path(codex).name})
    return stats


def _copy_workspace(source: Path, destination: Path, *, merge: bool = False) -> None:
    if not source.is_dir():
        raise FileNotFoundError(f"workspace does not exist: {source}")
    if not merge and destination.exists():
        raise FileExistsError(f"refusing to overwrite workspace snapshot: {destination}")
    destination.mkdir(parents=True, exist_ok=True)
    for path in sorted(source.rglob("*")):
        if path.is_symlink():
            raise ValueError(f"agent workspace contains a symlink; refusing to copy it: {path}")
        relative = path.relative_to(source)
        target = destination / relative
        if path.is_dir():
            target.mkdir(parents=True, exist_ok=True)
        elif path.is_file():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)


def _copy_file_if_present(source: Path, target: Path) -> bool:
    if not source.is_file() or source.is_symlink():
        return False
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)
    return True


def _payload_stats(path: Path) -> dict[str, Any] | None:
    if not path.is_file() or path.is_symlink():
        return None
    text = path.read_text(encoding="utf-8")
    sys.path.insert(0, str(ROOT / "src"))
    from notebook.context import estimate_tokens

    return {"words": count_user_words(text), "bytes": path.stat().st_size,
            "tokens": estimate_tokens(text), "tokenizer": "project-notebook-context-estimate/v1"}


def _source_prompt(task: dict[str, Any], condition: str, notebook_project: str | None) -> str:
    prompt = task["source_prompt"]
    if condition == "none":
        extra = "Do not create or save any persistent handoff. Finish after inspecting the project; the next session will receive no memory."
    elif condition == "agents_md":
        extra = "Write a concise, reviewable handoff to AGENTS.md at this workspace root. Include only project facts needed for the next task; do not edit source code."
    elif condition == "pasted_summary":
        extra = "Write a concise handoff summary to HANDOFF.md at this workspace root. Include only project facts needed for the next task; do not edit source code."
    else:
        extra = (
            f"Use the Project Notebook MCP server to save the handoff in the project named {notebook_project!r}. "
            "Call list_projects first, create the project if it is absent, then save the minimum useful handoff as a summary entry. "
            "Do not create duplicate projects or edit project code."
        )
    return prompt + "\n\nHandoff condition instructions:\n" + extra


def _target_prompt(task: dict[str, Any], condition: str, notebook_project: str | None) -> str:
    prompt = task["receiving_prompt"]
    if condition == "none":
        extra = "This is a fresh session with no persistent handoff. Use only this prompt and the checked-out workspace; mark unsupported facts UNKNOWN."
    elif condition == "agents_md":
        extra = "Read the repository-root AGENTS.md handoff, then continue. Do not search other evaluation folders."
    elif condition == "pasted_summary":
        extra = "Read the repository-root HANDOFF.md summary, then continue. Do not search other evaluation folders."
    else:
        extra = f"Call get_session_context with the project name {notebook_project!r} before continuing. Use its returned project state and do not load any other project."
    read_only = (
        "This benchmark's receiving phase is read-only with respect to persistent handoff memory. "
        "Do not add, update, delete, or approve any notebook entry, project, workflow, AGENTS.md, or HANDOFF.md content. "
        "Do not call memory-write tools such as add_entry or record_decision. Write only the task deliverables requested above."
    )
    return prompt + "\n\nHandoff access instructions:\n" + extra + "\n\nBenchmark boundary:\n" + read_only


def _notebook_counts(db_path: Path) -> dict[str, int | None]:
    if not db_path.is_file():
        return {"projects": None, "entries": None}
    import sqlite3

    uri = "file:" + quote(db_path.resolve().as_posix(), safe=":/") + "?mode=ro"
    connection = sqlite3.connect(uri, uri=True, timeout=5)
    try:
        projects = int(connection.execute("SELECT COUNT(*) FROM projects").fetchone()[0])
        entries = int(connection.execute("SELECT COUNT(*) FROM entries").fetchone()[0])
    except sqlite3.Error:
        return {"projects": None, "entries": None}
    finally:
        connection.close()
    return {"projects": projects, "entries": entries}


def _notebook_memory_state(db_path: Path) -> dict[str, Any] | None:
    """Hash the logical persisted memory tables, ignoring transient SQLite bytes."""
    if not db_path.is_file():
        return None
    import sqlite3

    uri = "file:" + quote(db_path.resolve().as_posix(), safe=":/") + "?mode=ro"
    connection = sqlite3.connect(uri, uri=True, timeout=5)
    try:
        tables = connection.execute(
            "SELECT name, sql FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
        ).fetchall()
        snapshot: dict[str, Any] = {}
        counts: dict[str, int] = {}
        entry_versions: dict[str, list[int]] = {}
        for table_name, create_sql in tables:
            escaped = str(table_name).replace('"', '""')
            rows = connection.execute(f'SELECT * FROM "{escaped}"').fetchall()
            encoded_rows = [json.dumps(list(row), ensure_ascii=False, sort_keys=True, default=str) for row in rows]
            encoded_rows.sort()
            snapshot[str(table_name)] = {"schema": create_sql, "rows": encoded_rows}
            counts[str(table_name)] = len(rows)
            if table_name == "entries":
                columns = [row[1] for row in connection.execute('PRAGMA table_info("entries")')]
                if "entry_id" in columns and "version" in columns:
                    entry_id_index, version_index = columns.index("entry_id"), columns.index("version")
                    for row in rows:
                        entry_versions.setdefault(str(row[entry_id_index]), []).append(int(row[version_index]))
    except sqlite3.Error:
        return None
    finally:
        connection.close()
    canonical = json.dumps(snapshot, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return {"sha256": hashlib.sha256(canonical.encode("utf-8")).hexdigest(),
            "table_counts": counts,
            "entry_versions": {key: sorted(value) for key, value in sorted(entry_versions.items())}}


def _write_failed_record(run_dir: Path, record: dict[str, Any], exc: Exception) -> None:
    record["status"] = "timeout" if isinstance(exc, subprocess.TimeoutExpired) else "infrastructure_failure"
    record["failure"] = {"type": type(exc).__name__, "message": str(exc)[:1000]}
    _json_write(run_dir / "record-live.json", record)


def _base_record(*, run_id: str, batch_id: str, task: dict[str, Any], task_pack: str,
                 condition: str, mode: str, replicate: int, implementation_version: str,
                 product_sha: str, evaluation_sha: str | None, product_digest: str,
                 evaluation_digest: str, run_stage: str,
                 source_rel: str, target_rel: str, db_rel: str | None, repo_note: str | None,
                 handoff_rel: str | None, task_hash: str, gold_hash: str, prompt_hash: str) -> dict[str, Any]:
    return {
        "record_version": "0.1", "run_id": run_id, "batch_id": batch_id,
        "task_id": task["task_id"], "pair_id": f"{implementation_version}-{task['task_id']}-{mode}-{replicate}",
        "condition": condition, "protocol_mode": mode, "replicate": replicate,
        "status": "incomplete", "started_at": datetime.now(timezone.utc).isoformat(),
        "implementation_version": implementation_version, "run_stage": run_stage, "code_sha": product_sha,
        "evaluation_sha": evaluation_sha, "product_tree_sha256": product_digest,
        "evaluation_tree_sha256": evaluation_digest,
        "product_worktree_dirty": bool(_git_value("status", "--short", "--", "src/notebook")),
        "memory_snapshot_sha256": None, "memory_before_target_sha256": None,
        "memory_after_sha256": None, "protocol_violations": [], "task_version": task.get("task_version"),
        "task_sha256": task_hash, "gold_sha256": gold_hash, "prompt_sha256": prompt_hash,
        "isolation": {
            "run_root": str(Path(source_rel).parent), "source_workspace": source_rel,
            "target_workspace": target_rel, "notebook_db": db_rel, "repo_note": repo_note,
            "source_repo_note": "source_workspace/AGENTS.md" if condition == "agents_md" and mode == "end_to_end_creation" else None,
            "manual_handoff": "source_workspace/HANDOFF.md" if condition == "pasted_summary" and mode == "end_to_end_creation" else None,
            "target_handoff": handoff_rel, "fresh_client_sessions": True,
            "exclusive_paths_verified": True,
        },
        "experimental_factors": {
            "task_domain": task["domain"], "repository_scale": "small",
            "repository_file_count": None, "repository_text_bytes": None,
            "available_text_tokens": None, "available_text_tokenizer": "not_measured",
            "context_policy": {"none": "none", "agents_md": "repo_note", "notebook": "notebook_fixed", "pasted_summary": "pasted_summary"}[condition], "context_budget_tokens": None,
            "supplied_context_tokens": None, "supplied_context_tokenizer": "provider_usage_or_not_measured",
            "retrieved_item_ids": [], "relevant_context_tokens": None,
            "relevant_context_tokenizer": "not_measured",
        },
        "source": {"session_id": None, "provider": None, "model": None, "version": None, "cli_version": None},
        "target": {"session_id": None, "provider": "codex_cli", "model": None, "version": None, "cli_version": None},
        "turns": {"source": None, "target_before_followup": None, "followup": 0},
        "tokens": {
            "source_input": None, "source_cached_input": None, "source_output": None,
            "target_input": None, "target_cached_input": None, "target_output": None,
            "followup_input_delta": 0, "followup_cached_input_delta": 0,
            "followup_output_delta": 0, "usage_scope": "per_turn",
        },
        "time_seconds": {"setup": None, "source": None, "target": None, "followup": 0,
                         "human_active": None, "total_until_verified": None,
                         "total_attempt_wall": None,
                         "human_authoring": None, "human_review": None,
                         "human_transfer": None, "human_correction": None},
        "user_words": {"source_instructions": None, "initial_handoff": None,
                       "followup": 0, "correction": 0, "manual_memory_transfer": None,
                       "manual_transfer_steps": 0},
        "memory_operations": {"entries_created": None, "entries_updated": None, "artifacts_reviewed": None},
        "quality": {
            "initial": {"facts_correct": 0, "facts_wrong": 0, "facts_unknown": 0, "facts_total": 0, "checks_passed": 0, "checks_total": 0},
            "final": {"facts_correct": 0, "facts_wrong": 0, "facts_unknown": 0, "facts_total": 0, "checks_passed": 0, "checks_total": 0},
            "memory_only": {"facts_correct": 0, "facts_wrong": 0, "facts_unknown": 0, "facts_total": 0},
            "false_claims_committed": 0, "cross_project_leaks": 0, "verified_complete": False,
        },
        "cost": {"basis": "subscription_unallocated", "source_provider_reported_usd": None,
                 "target_provider_reported_usd": None, "followup_provider_reported_usd": None,
                 "source_estimated_usd": None, "target_estimated_usd": None,
                 "followup_estimated_usd": None, "price_date": None, "rate_card_id": None},
        "tool_calls": [], "mcp_calls": [],
        "artifacts": {"raw_log": None, "grader_output": None, "workspace_manifest": None,
                      "notes": "Automated Codex handoff proxy; human review/transfer time is not measured."},
        "handoff_artifact": {"model_authored_words": None, "copied_payload_words": None,
                             "artifact_bytes": None, "payload_tokens": None,
                             "payload_tokenizer": None},
        "task_pack": task_pack, "provider_transfer_direction": "codex_to_codex",
    }


def _validate_outputs(run_dir: Path, target_workspace: Path, task: dict[str, Any], gold: dict[str, Any], record: dict[str, Any]) -> None:
    grade = grade_workspace(target_workspace, gold)
    memory_ids = set(task.get("memory_only_facts", []))
    memory_facts = [fact for fact in grade["facts"] if fact["id"] in memory_ids]
    memory_summary = {
        "facts_correct": sum(fact["status"] == "correct" for fact in memory_facts),
        "facts_wrong": sum(fact["status"] == "wrong" for fact in memory_facts),
        "facts_unknown": sum(fact["status"] == "unknown" for fact in memory_facts),
        "facts_total": len(memory_facts),
    }
    grade["memory_only_fact_ids"] = sorted(memory_ids)
    grade["memory_only_summary"] = memory_summary
    grade_path = run_dir / "grade.json"
    _json_write(grade_path, grade)
    grade_fields = ("facts_correct", "facts_wrong", "facts_unknown", "facts_total", "checks_passed", "checks_total")
    compact_grade = {key: grade["summary"][key] for key in grade_fields}
    record["quality"]["initial"] = dict(compact_grade)
    record["quality"]["final"] = dict(compact_grade)
    record["quality"]["memory_only"] = memory_summary
    record["quality"]["verified_complete"] = grade["summary"]["verified_complete"]
    record["quality"]["false_claims_committed"] = grade["summary"]["false_claims_committed"]
    record["quality"]["cross_project_leaks"] = grade["summary"]["cross_project_leaks"]
    record["artifacts"]["grader_output"] = grade_path.relative_to(run_dir).as_posix()


def _phase_result(record: dict[str, Any], stats: dict[str, Any], phase: str, prompt: str, run_dir: Path) -> None:
    record["tool_calls"].extend(stats["tool_calls"])
    for call in stats["mcp_calls"]:
        record["mcp_calls"].append({**call, "phase": phase})
    record["turns"]["source" if phase == "source" else "target_before_followup"] = stats["turns"]
    record["time_seconds"][phase] = stats["wall_seconds"]
    record["user_words"]["source_instructions" if phase == "source" else "initial_handoff"] = count_user_words(prompt)
    record[phase] = {"session_id": stats["session_id"], "provider": "codex_cli", "model": stats.get("model"),
                     "version": None, "cli_version": stats.get("cli_version")}
    usage = stats.get("usage") or {}
    for suffix, key in (("input", "input"), ("cached_input", "cached_input"), ("output", "output")):
        record["tokens"][f"{phase}_{suffix}"] = usage.get(key)
    record["tokens"]["usage_scope"] = stats.get("usage_scope", "sum_of_turn_completed_events")


def run_live_cell(*, batch_dir: Path, task_pack: str, task_id: str, condition: str, mode: str,
                  replicate: int = 1, implementation_version: str = "V0",
                  run_stage: str = "development_pilot",
                  product_sha: str = BASELINE_PRODUCT_SHA, codex_command: str | None = None,
                  uv_command: str | None = None, model: str | None = None,
                  timeout_seconds: int = 900, expected_product_digest: str | None = None,
                  expected_evaluation_digest: str | None = None) -> dict[str, Any]:
    if condition not in CONDITIONS or mode not in MODES:
        raise ValueError(f"invalid condition/mode: {condition}/{mode}")
    if run_stage not in {"development_pilot", "task_design_pilot", "frozen_final"}:
        raise ValueError(f"invalid run stage: {run_stage}")
    if replicate < 1 or timeout_seconds < 30:
        raise ValueError("replicate must be positive and timeout must be at least 30 seconds")
    task_dir, gold_dir, tasks = _frozen_pack(task_pack)
    if task_id not in tasks:
        raise ValueError(f"unknown task id: {task_id}")
    codex = resolve_executable(codex_command, "codex")
    uv = resolve_executable(uv_command, "uv") if condition == "notebook" else None
    cli_version_result = subprocess.run([codex, "--version"], capture_output=True, text=True, encoding="utf-8", timeout=30, check=False)
    if cli_version_result.returncode != 0:
        raise RuntimeError(f"Codex CLI --version failed: {cli_version_result.stderr[-500:]}")
    cli_version = cli_version_result.stdout.strip()
    product_digest = _tree_sha256(ROOT / "src" / "notebook")
    evaluation_digest = _tree_sha256(EVAL, exclude_top_level={"runs"})
    if expected_product_digest and product_digest != expected_product_digest:
        raise RuntimeError("product source tree changed during the batch; refusing to mix code versions")
    if expected_evaluation_digest and evaluation_digest != expected_evaluation_digest:
        raise RuntimeError("evaluation harness tree changed during the batch; refusing to mix evaluator versions")
    task_info = tasks[task_id]
    task, gold = task_info["task"], task_info["gold"]
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run_id = f"{implementation_version.lower()}-{task_id}-{condition}-{mode}-r{replicate}"
    started = time.perf_counter()
    run_dir = batch_dir / "runs" / run_id
    if run_dir.exists():
        raise FileExistsError(f"refusing to overwrite live run: {run_dir}")
    run_dir.mkdir(parents=True)
    scaffold_batch = batch_dir
    scaffold = _scaffold_one(scaffold_batch, task_info["task_path"], task, condition, mode,
                             implementation_version=implementation_version, product_sha=product_sha,
                             task_pack=task_pack, replicate=replicate)
    scaffold_root = batch_dir / "scaffolds" / scaffold["run_id"]
    scaffold["task_sha256"] = _sha256(task_info["task_path"])
    scaffold["gold_sha256"] = _sha256(task_info["gold_path"])
    _json_write(scaffold_root / "scaffold_manifest.json", scaffold)
    source_stored = scaffold_root / "source_workspace"
    target_stored = scaffold_root / "target_workspace"
    db_relative = scaffold["isolation"]["notebook_db"]
    notebook_db = scaffold_root / Path(db_relative) if db_relative else None
    notebook_project = scaffold.get("notebook_project")
    repo_note = scaffold["isolation"]["repo_note"]
    handoff_rel = scaffold["isolation"]["target_handoff"]
    evaluation_sha = _git_value("rev-parse", "HEAD")
    task_hash = _sha256(task_info["task_path"])
    gold_hash = _sha256(task_info["gold_path"])
    base_prompt_hash = hashlib.sha256((task["source_prompt"] + "\n" + task["receiving_prompt"]).encode("utf-8")).hexdigest()
    record = _base_record(
        run_id=run_id, batch_id=batch_dir.name, task=task, task_pack=task_pack, condition=condition,
        mode=mode, replicate=replicate, implementation_version=implementation_version,
        product_sha=product_sha, evaluation_sha=evaluation_sha, product_digest=product_digest,
        evaluation_digest=evaluation_digest, run_stage=run_stage,
        source_rel=f"scaffolds/{scaffold['run_id']}/source_workspace",
        target_rel=f"scaffolds/{scaffold['run_id']}/target_workspace", db_rel=db_relative,
        repo_note=repo_note, handoff_rel=handoff_rel, task_hash=task_hash,
        gold_hash=gold_hash, prompt_hash=base_prompt_hash,
    )
    record["memory_snapshot_sha256"] = scaffold.get("memory_snapshot_sha256")
    target_manifest = scaffold.get("target_fixture_manifest", {})
    record["experimental_factors"].update({
        "repository_file_count": target_manifest.get("file_count"),
        "repository_text_bytes": target_manifest.get("text_bytes"),
        "available_text_tokens": target_manifest.get("available_text_tokens"),
        "available_text_tokenizer": target_manifest.get("tokenizer", "not_measured"),
    })
    record["artifacts"]["workspace_manifest"] = f"scaffolds/{scaffold['run_id']}/scaffold_manifest.json"
    _json_write(run_dir / "task_public.json", {k: v for k, v in task.items() if k not in ("gold_id",)})
    if not gold_dir.is_relative_to(EVAL):
        raise ValueError("gold directory escaped the evaluation root")

    source_stats = None
    target_stats = None
    try:
        source_tmp = tempfile.TemporaryDirectory(prefix=f"pn-{task_id}-source-") if mode == "end_to_end_creation" else None
        target_tmp = tempfile.TemporaryDirectory(prefix=f"pn-{task_id}-target-")
        with (source_tmp if source_tmp is not None else nullcontext()) as source_name, target_tmp as target_name:
            source_workspace = Path(source_name) if source_name else None
            target_workspace = Path(target_name)
            if source_workspace is not None:
                _copy_workspace(source_stored, source_workspace, merge=True)
            _copy_workspace(target_stored, target_workspace, merge=True)
            initial_notebook_counts = _notebook_counts(notebook_db) if notebook_db else None
            initial_notebook_state = _notebook_memory_state(notebook_db) if notebook_db else None
            if source_workspace is not None:
                source_prompt = _source_prompt(task, condition, notebook_project)
                source_prompt_path = run_dir / "source_prompt.txt"
                source_prompt_path.write_text(source_prompt, encoding="utf-8")
                notebook_for_source = notebook_db.parent if condition == "notebook" and notebook_db else None
                source_stats = _run_codex(
                    codex=codex, prompt=source_prompt, cwd=source_workspace,
                    raw_path=run_dir / "source-events.jsonl", stderr_path=run_dir / "source-stderr.txt",
                    last_message_path=run_dir / "source-final-message.md", uv=uv,
                    notebook_dir=notebook_for_source, model=model, project_dir=ROOT,
                    timeout_seconds=timeout_seconds,
                )
                source_stats["cli_version"] = cli_version
                _phase_result(record, source_stats, "source", source_prompt, run_dir)
                if condition == "agents_md":
                    _copy_file_if_present(source_workspace / "AGENTS.md", target_workspace / "AGENTS.md")
                elif condition == "pasted_summary":
                    _copy_file_if_present(source_workspace / "HANDOFF.md", target_workspace / "HANDOFF.md")
                _copy_workspace(source_workspace, source_stored, merge=True)
                _copy_workspace(target_workspace, target_stored, merge=True)
                if condition == "agents_md" and (target_workspace / "AGENTS.md").is_file():
                    payload = _payload_stats(target_workspace / "AGENTS.md")
                    record["handoff_artifact"].update({"model_authored_words": payload["words"], "copied_payload_words": payload["words"], "artifact_bytes": payload["bytes"], "payload_tokens": payload["tokens"], "payload_tokenizer": payload["tokenizer"]})
                if condition == "pasted_summary" and (target_workspace / "HANDOFF.md").is_file():
                    payload = _payload_stats(target_workspace / "HANDOFF.md")
                    record["handoff_artifact"].update({"model_authored_words": payload["words"], "copied_payload_words": payload["words"], "artifact_bytes": payload["bytes"], "payload_tokens": payload["tokens"], "payload_tokenizer": payload["tokenizer"]})
                    # This is a scripted copy proxy; actual human typing/review is not measured.
            target_prompt = _target_prompt(task, condition, notebook_project)
            target_prompt_path = run_dir / "target_prompt.txt"
            target_prompt_path.write_text(target_prompt, encoding="utf-8")
            if condition == "agents_md":
                payload = _payload_stats(target_workspace / "AGENTS.md")
            elif condition == "pasted_summary":
                payload = _payload_stats(target_workspace / "HANDOFF.md")
            else:
                payload = None
            memory_artifact_path = None
            if condition == "agents_md":
                memory_artifact_path = target_workspace / "AGENTS.md"
            elif condition == "pasted_summary":
                memory_artifact_path = target_workspace / "HANDOFF.md"
            notebook_before_target = _notebook_memory_state(notebook_db) if notebook_db else None
            if notebook_db:
                if notebook_before_target is None:
                    record["protocol_violations"].append("notebook_state_unavailable_before_target")
                else:
                    record["memory_before_target_sha256"] = notebook_before_target["sha256"]
            elif memory_artifact_path is not None:
                if memory_artifact_path.is_file():
                    record["memory_before_target_sha256"] = _sha256(memory_artifact_path)
                else:
                    record["protocol_violations"].append("handoff_artifact_missing_before_target")
            if condition == "pasted_summary":
                record["user_words"]["manual_memory_transfer"] = payload["words"] if payload else None
                record["user_words"]["manual_transfer_steps"] = None
            else:
                record["user_words"]["manual_memory_transfer"] = 0
                record["user_words"]["manual_transfer_steps"] = 0
            if payload and record["handoff_artifact"]["payload_tokens"] is None:
                record["handoff_artifact"].update({"copied_payload_words": payload["words"], "artifact_bytes": payload["bytes"], "payload_tokens": payload["tokens"], "payload_tokenizer": payload["tokenizer"]})
            if condition == "none":
                record["experimental_factors"]["supplied_context_tokens"] = 0
                record["experimental_factors"]["supplied_context_tokenizer"] = "no_persistent_context"
            elif payload:
                record["experimental_factors"]["supplied_context_tokens"] = payload["tokens"]
                record["experimental_factors"]["supplied_context_tokenizer"] = payload["tokenizer"]
            notebook_for_target = notebook_db.parent if condition == "notebook" and notebook_db else None
            target_stats = _run_codex(
                codex=codex, prompt=target_prompt, cwd=target_workspace,
                raw_path=run_dir / "target-events.jsonl", stderr_path=run_dir / "target-stderr.txt",
                last_message_path=run_dir / "target-final-message.md", uv=uv,
                notebook_dir=notebook_for_target, model=model, project_dir=ROOT,
                timeout_seconds=timeout_seconds,
            )
            target_stats["cli_version"] = cli_version
            _phase_result(record, target_stats, "target", target_prompt, run_dir)
            if condition == "notebook":
                retrieved_tokens = target_stats.get("retrieved_context_tokens")
                if not target_stats.get("retrieved_context_payloads"):
                    record["protocol_violations"].append("notebook_context_not_retrieved")
                    record["experimental_factors"]["supplied_context_tokens"] = 0
                else:
                    record["experimental_factors"]["supplied_context_tokens"] = retrieved_tokens
                record["experimental_factors"]["supplied_context_tokenizer"] = target_stats.get(
                    "retrieved_context_tokenizer", "project-notebook-context-estimate/v1"
                )
            if notebook_db:
                notebook_after_target = _notebook_memory_state(notebook_db)
                if notebook_after_target is None:
                    record["protocol_violations"].append("notebook_state_unavailable_after_target")
                else:
                    record["memory_after_sha256"] = notebook_after_target["sha256"]
                    if notebook_before_target and notebook_after_target["sha256"] != notebook_before_target["sha256"]:
                        record["protocol_violations"].append("target_modified_notebook_memory")
            elif memory_artifact_path is not None:
                if memory_artifact_path.is_file():
                    record["memory_after_sha256"] = _sha256(memory_artifact_path)
                    if record["memory_before_target_sha256"] != record["memory_after_sha256"]:
                        record["protocol_violations"].append("target_modified_handoff_artifact")
                else:
                    record["protocol_violations"].append("handoff_artifact_missing_after_target")
            _copy_workspace(target_workspace, target_stored, merge=True)
            _copy_workspace(target_workspace, run_dir / "target-workspace-final")
            if source_workspace is not None:
                _copy_workspace(source_workspace, run_dir / "source-workspace-final")
            _validate_outputs(run_dir, target_stored, task, gold, record)
            if target_stats["timeout"]:
                record["status"] = "timeout"
            elif target_stats["exit_code"] != 0 or not target_stats["turns"]:
                record["status"] = "infrastructure_failure"
            else:
                record["status"] = "completed"
            if source_stats and source_stats["timeout"]:
                record["status"] = "timeout"
            elif source_stats and (source_stats["exit_code"] != 0 or not source_stats["turns"]):
                record["status"] = "infrastructure_failure"
            record["time_seconds"]["setup"] = max(0.0, (time.perf_counter() - started) - sum(
                value for value in (record["time_seconds"]["source"], record["time_seconds"]["target"]) if value is not None
            ))
            total_attempt_wall = record["time_seconds"]["setup"] + sum(
                value for value in (record["time_seconds"]["source"], record["time_seconds"]["target"]) if value is not None
            )
            record["time_seconds"]["total_attempt_wall"] = total_attempt_wall
            record["time_seconds"]["total_until_verified"] = (
                total_attempt_wall if record["quality"]["verified_complete"] else None
            )
            final_notebook_counts = _notebook_counts(notebook_db) if notebook_db else None
            if initial_notebook_counts and final_notebook_counts and initial_notebook_counts["entries"] is not None and final_notebook_counts["entries"] is not None:
                record["memory_operations"]["entries_created"] = max(0, final_notebook_counts["entries"] - initial_notebook_counts["entries"])
            else:
                record["memory_operations"]["entries_created"] = None
            if notebook_db and initial_notebook_state and notebook_after_target:
                initial_ids = set(initial_notebook_state["entry_versions"])
                final_versions = notebook_after_target["entry_versions"]
                record["memory_operations"]["entries_created"] = len(set(final_versions) - initial_ids)
                record["memory_operations"]["entries_updated"] = sum(
                    final_versions[entry_id] != initial_notebook_state["entry_versions"].get(entry_id, [])
                    for entry_id in set(final_versions) & initial_ids
                )
            record["artifacts"]["raw_log"] = "source-events.jsonl;target-events.jsonl"
            if source_stats is not None:
                record["source"]["cli_version"] = cli_version
            record["target"]["cli_version"] = cli_version
            if model:
                if source_stats is not None and record["source"]["model"] is None:
                    record["source"]["model"] = model
                if record["target"]["model"] is None:
                    record["target"]["model"] = model
            manifest_final = {
                "source": _workspace_evidence(run_dir / "source-workspace-final") if (run_dir / "source-workspace-final").exists() else None,
                "target": _workspace_evidence(run_dir / "target-workspace-final"),
                "notebook_db_sha256": _sha256(notebook_db) if notebook_db and notebook_db.is_file() else None,
                "source_codex": source_stats,
                "target_codex": target_stats,
            }
            _json_write(run_dir / "workspace_manifest_final.json", manifest_final)
            record["artifacts"]["workspace_manifest"] = "workspace_manifest_final.json"
            if record["protocol_violations"] and record["status"] == "completed":
                record["status"] = "incomplete"
            _json_write(run_dir / "record-live.json", record)
    except Exception as exc:
        _write_failed_record(run_dir, record, exc)
        raise

    return record


def preflight(*, codex_command: str | None = None, uv_command: str | None = None,
              include_notebook: bool = True) -> dict[str, Any]:
    codex = resolve_executable(codex_command, "codex")
    uv = resolve_executable(uv_command, "uv") if include_notebook else None
    version = subprocess.run([codex, "--version"], capture_output=True, text=True,
                             encoding="utf-8", timeout=30, check=False)
    if version.returncode != 0:
        raise RuntimeError(f"Codex CLI --version failed: {version.stderr[-500:]}")
    result = {
        "status": "passed", "live_model_calls": 0, "claude_calls": 0,
        "codex_path": codex, "codex_version": version.stdout.strip(), "uv_path": uv,
        "notebook_project_dir": str(ROOT),
        "normal_notebook_mcp_loaded": False,
        "model_id_and_run_dollars": "not guaranteed to be exposed by this Codex CLI event format",
        "notes": [
            "Preflight does not verify provider authentication, account quota, or network availability.",
            "Actual task results require live Codex invocations; no Claude invocation is made by this runner.",
        ],
    }
    return result


def run_matrix(*, batch_dir: Path, task_pack: str, tasks: list[str], conditions: list[str], modes: list[str],
               replicate: int, implementation_version: str, run_stage: str, product_sha: str, codex_command: str | None,
               uv_command: str | None, model: str | None, timeout_seconds: int) -> Path:
    if batch_dir.exists():
        raise FileExistsError(f"refusing to overwrite existing batch: {batch_dir}")
    preflight_record = preflight(codex_command=codex_command, uv_command=uv_command,
                                 include_notebook="notebook" in conditions)
    product_digest = _tree_sha256(ROOT / "src" / "notebook")
    evaluation_digest = _tree_sha256(EVAL, exclude_top_level={"runs"})
    batch_dir.mkdir(parents=True)
    _json_write(batch_dir / "preflight.json", preflight_record)
    manifest = {"batch_id": batch_dir.name, "task_pack": task_pack, "implementation_version": implementation_version,
                "run_stage": run_stage,
                "product_sha": product_sha, "evaluation_sha": _git_value("rev-parse", "HEAD"),
                "product_tree_sha256": product_digest, "evaluation_tree_sha256": evaluation_digest,
                "product_worktree_dirty": bool(_git_value("status", "--short", "--", "src/notebook")),
                "conditions": conditions, "modes": modes, "replicate": replicate,
                "expected_cells": len(tasks) * len(conditions) * len(modes),
                "live_sessions_upper_bound": len(tasks) * len(conditions) * (len(modes) + modes.count("end_to_end_creation")),
                "started_at": datetime.now(timezone.utc).isoformat(), "claude_calls": 0}
    _json_write(batch_dir / "batch_manifest.json", manifest)
    task_order = {task_id: index for index, task_id in enumerate(TASK_IDS)}
    failures = []
    records = []
    for task_id in sorted(tasks, key=lambda item: task_order[item]):
        for mode in modes:
            for condition in conditions:
                try:
                    record = run_live_cell(
                        batch_dir=batch_dir, task_pack=task_pack, task_id=task_id, condition=condition, mode=mode,
                        replicate=replicate, implementation_version=implementation_version, product_sha=product_sha,
                        run_stage=run_stage,
                        codex_command=codex_command, uv_command=uv_command, model=model,
                        timeout_seconds=timeout_seconds, expected_product_digest=product_digest,
                        expected_evaluation_digest=evaluation_digest,
                    )
                    records.append({"run_id": record["run_id"], "status": record["status"], "verified_complete": record["quality"]["verified_complete"]})
                except Exception as exc:
                    run_id = f"{implementation_version.lower()}-{task_id}-{condition}-{mode}-r{replicate}"
                    failure_path = batch_dir / "runs" / run_id / "failure.json"
                    if not failure_path.exists():
                        failure_path.parent.mkdir(parents=True, exist_ok=True)
                        _json_write(failure_path, {"run_id": run_id, "batch_id": batch_dir.name,
                                                   "task_id": task_id, "condition": condition,
                                                   "protocol_mode": mode, "replicate": replicate,
                                                   "status": "infrastructure_failure",
                                                   "failure": {"type": type(exc).__name__, "message": str(exc)[:1000]}})
                    failures.append({"run_id": run_id, "type": type(exc).__name__, "message": str(exc)[:1000],
                                     "record": failure_path.relative_to(batch_dir).as_posix() if failure_path.exists() else None})
                    records.append({"run_id": run_id, "status": "infrastructure_failure", "verified_complete": False})
                _json_write(batch_dir / "progress.json", {"completed_cells": len(records), "expected_cells": manifest["expected_cells"],
                                                             "records": records, "failures": failures,
                                                             "updated_at": datetime.now(timezone.utc).isoformat()})
    manifest["completed_at"] = datetime.now(timezone.utc).isoformat()
    manifest["status"] = "completed_with_failures" if failures or any(item["status"] != "completed" for item in records) else "completed"
    manifest["cells"] = records
    manifest["failures"] = failures
    manifest["claude_calls"] = 0
    _json_write(batch_dir / "batch_manifest.json", manifest)
    build_report(batch_dir, batch_dir / "report")
    return batch_dir


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preflight", action="store_true", help="check CLI paths/version only; makes no model calls")
    parser.add_argument("--output", type=Path, help="new batch folder; must not already exist")
    parser.add_argument("--task-pack", choices=sorted(TASK_PACKS), default="v3_3")
    parser.add_argument("--task", choices=[*TASK_IDS, "all"], default="all")
    parser.add_argument("--condition", choices=[*CONDITIONS, "all"], default="all")
    parser.add_argument("--mode", choices=[*MODES, "both"], default="both")
    parser.add_argument("--replicate", type=int, default=1)
    parser.add_argument("--implementation-version", choices=["V0", "V1", "V2", "V3", "V4"], default="V0")
    parser.add_argument("--run-stage", choices=["development_pilot", "task_design_pilot", "frozen_final"], default="development_pilot",
                        help="Only frozen_final records are eligible for primary comparison summaries")
    parser.add_argument("--product-sha", default=BASELINE_PRODUCT_SHA)
    parser.add_argument("--codex-command", help="Codex CLI executable; defaults to PATH")
    parser.add_argument("--uv-command", help="uv executable; defaults to PATH/WinGet discovery")
    parser.add_argument("--model", help="optional explicit Codex model; otherwise CLI default is used")
    parser.add_argument("--timeout-seconds", type=int, default=900)
    parser.add_argument("--run-matrix", action="store_true", help="required before any live calls")
    args = parser.parse_args()
    if args.preflight:
        print(json.dumps(preflight(codex_command=args.codex_command, uv_command=args.uv_command,
                                   include_notebook=args.condition in ("all", "notebook")), indent=2))
        return
    if not args.run_matrix:
        parser.error("live calls require --run-matrix; run --preflight first")
    if args.output is None:
        parser.error("--output is required for a live batch")
    if args.replicate < 1:
        parser.error("--replicate must be positive")
    tasks = list(TASK_IDS) if args.task == "all" else [args.task]
    conditions = list(CONDITIONS) if args.condition == "all" else [args.condition]
    modes = list(MODES) if args.mode == "both" else [args.mode]
    try:
        output = run_matrix(batch_dir=args.output.resolve(), task_pack=args.task_pack, tasks=tasks,
                            conditions=conditions, modes=modes, replicate=args.replicate,
                            implementation_version=args.implementation_version, run_stage=args.run_stage,
                            product_sha=args.product_sha,
                            codex_command=args.codex_command, uv_command=args.uv_command, model=args.model,
                            timeout_seconds=args.timeout_seconds)
    except Exception as exc:
        event = {"event": "live_harness_batch_failure", "protocol_version": PROTOCOL_VERSION,
                 "batch_id": args.output.name, "status": "failed", "claude_calls": 0,
                 "error_type": type(exc).__name__, "error": str(exc)[:1000],
                 "at": datetime.now(timezone.utc).isoformat()}
        with (EVAL / "ITERATION_LOG.jsonl").open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(event, ensure_ascii=False) + "\n")
        raise
    batch_summary = json.loads((output / "batch_manifest.json").read_text(encoding="utf-8"))
    event = {"event": "live_codex_batch", "protocol_version": PROTOCOL_VERSION,
             "batch_id": output.name, "status": batch_summary["status"], "claude_calls": 0,
             "run_stage": batch_summary["run_stage"],
             "record_count": len(list((output / "runs").glob("*/record-live.json"))),
             "raw_result_dir": output.relative_to(EVAL).as_posix() if output.is_relative_to(EVAL) else str(output),
             "empirical_provider_direction": "codex_to_codex"}
    with (EVAL / "ITERATION_LOG.jsonl").open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(event, ensure_ascii=False) + "\n")
    print(json.dumps({"batch_dir": str(output), "status": "live_batch_finished", "claude_calls": 0}, indent=2))


if __name__ == "__main__":
    main()
