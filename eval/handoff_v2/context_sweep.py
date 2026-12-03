"""No-model development sweep of context size and deterministic fact coverage.

This measures what frozen fact patterns remain in context text. It does not grade
agent behavior, task completion, time, actual provider tokens, or cost.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from report import _svg_chart


ROOT = Path(__file__).resolve().parents[2]
EVAL = Path(__file__).resolve().parent
TOKENIZER_ID = "project-notebook-context-estimate/v1"
POLICIES = (
    ("no_persistent_memory", None),
    ("repo_note_full", None),
    ("paste_workspace_all_files", None),
    ("notebook_budget_50", 50),
    ("notebook_budget_100", 100),
    ("notebook_budget_300", 300),
    ("notebook_budget_700", 700),
    ("notebook_fixed_1400", 1400),
)


def _json_write(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _workspace_manifest(workspace: Path, estimate_tokens) -> dict[str, Any]:
    files = []
    text_bytes = 0
    available_tokens = 0
    for path in sorted(workspace.rglob("*")):
        if not path.is_file() or path.is_symlink():
            continue
        entry = {"path": path.relative_to(workspace).as_posix(), "sha256": _sha(path), "bytes": path.stat().st_size}
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            entry["estimated_text_tokens"] = None
        else:
            entry["estimated_text_tokens"] = estimate_tokens(text)
            text_bytes += len(text.encode("utf-8"))
            available_tokens += entry["estimated_text_tokens"]
        files.append(entry)
    payload = {"tokenizer_id": TOKENIZER_ID, "file_count": len(files), "text_bytes": text_bytes, "available_text_tokens": available_tokens, "files": files}
    payload["manifest_sha256"] = hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()
    return payload


def _context_for(task: dict[str, Any], workspace: Path, policy: str, budget: int | None, run_root: Path) -> tuple[str, dict[str, Any]]:
    seed = EVAL / task["memory_fixture"]
    if policy == "no_persistent_memory":
        return "", {"database": None, "memory_sha256": None}
    if policy == "repo_note_full":
        return seed.read_text(encoding="utf-8"), {"database": None, "memory_sha256": _sha(seed)}
    if policy == "paste_workspace_all_files":
        sections = []
        manifest = []
        for path in sorted(workspace.rglob("*")):
            if not path.is_file() or path.is_symlink():
                continue
            try:
                content = path.read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError):
                continue
            manifest.append({"path": path.relative_to(workspace).as_posix(), "sha256": _sha(path)})
            sections.append(f"--- {path.relative_to(workspace).as_posix()} ---\n{content}")
        return "\n\n".join(sections), {"database": None, "memory_sha256": None, "file_manifest": manifest}

    if budget is None:
        raise ValueError(f"policy requires a budget: {policy}")
    sys.path.insert(0, str(ROOT / "src"))
    from notebook.context import build, estimate_tokens
    from notebook.store import Notebook

    db_dir = run_root / "notebook_db"
    nb = Notebook(db_dir, mirror=False)
    project = nb.create_project(f"Context sweep {task['task_id']}", summary=seed.read_text(encoding="utf-8"), source="user", via="seed")
    decoy = workspace / "other_project" / "README.md"
    if decoy.is_file():
        nb.create_project(f"Unrelated {task['task_id']}", summary=decoy.read_text(encoding="utf-8"), source="user", via="seed")
    context = build(nb, project["id"], budget=budget)
    return context["text"], {"database": "notebook_db/notebook.db", "memory_sha256": _sha(seed), "context_builder_estimated_tokens": context["estimated_tokens"], "omitted_sections": context["omitted"], "why_omitted": context["why_omitted"]}


def _grade_context(text: str, gold: dict[str, Any], estimate_tokens) -> dict[str, Any]:
    facts = []
    for fact in gold.get("facts", []):
        patterns = fact.get("accepted_patterns", [])
        covered = any(re.search(pattern, text, flags=re.IGNORECASE | re.DOTALL) for pattern in patterns)
        facts.append({"id": fact["id"], "critical": fact.get("critical", False), "covered_in_context": covered})
    text_chunks = []
    for line in text.splitlines():
        text_chunks.extend(chunk.strip() for chunk in re.split(r"\s+-\s+", line) if chunk.strip())
    fact_bearing = [chunk for chunk in text_chunks if any(re.search(pattern, chunk, flags=re.IGNORECASE | re.DOTALL) for fact in gold.get("facts", []) for pattern in fact.get("accepted_patterns", []))]
    total_tokens = estimate_tokens(text) if text else 0
    fact_bearing_tokens = sum(estimate_tokens(line) for line in fact_bearing)
    total_facts = len(facts)
    critical = [fact for fact in facts if fact["critical"]]
    covered_count = sum(fact["covered_in_context"] for fact in facts)
    covered_critical = sum(fact["covered_in_context"] for fact in critical)
    return {
        "facts": facts,
        "facts_covered": covered_count,
        "facts_total": total_facts,
        "critical_facts_covered": covered_critical,
        "critical_facts_total": len(critical),
        "fact_coverage_rate": covered_count / total_facts if total_facts else None,
        "critical_fact_coverage_rate": covered_critical / len(critical) if critical else None,
        "context_tokens_estimated": total_tokens,
        "fact_bearing_text_tokens_estimated": fact_bearing_tokens,
        "unmapped_context_tokens_estimated": max(0, total_tokens - fact_bearing_tokens),
        "uncovered_fact_ids": [fact["id"] for fact in facts if not fact["covered_in_context"]],
        "measurement_kind": "direct_pattern_coverage_proxy_not_agent_task_quality",
    }


def run_sweep(output_dir: Path | None = None, *, record_iteration: bool = True) -> Path:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    batch = (output_dir or (EVAL / "runs" / f"context-sweep-{stamp}")).resolve()
    if batch.exists():
        raise FileExistsError(f"refusing to overwrite existing context sweep: {batch}")
    batch.mkdir(parents=True)
    sys.path.insert(0, str(ROOT / "src"))
    from notebook.context import estimate_tokens

    rows = []
    raw_results = []
    for task_path in sorted((EVAL / "tasks" / "dev").glob("*.json")):
        task = json.loads(task_path.read_text(encoding="utf-8"))
        gold_path = EVAL / "gold" / "dev" / f"{task['gold_id']}.json"
        gold = json.loads(gold_path.read_text(encoding="utf-8"))
        workspace = EVAL / task["workspace_fixture"]
        workspace_manifest = _workspace_manifest(workspace, estimate_tokens)
        short_task = {"college_coding": "code", "research_sources": "research", "team_presentation": "present"}[task["domain"]]
        manifest_path = batch / "workspace_manifests" / f"{short_task}.json"
        _json_write(manifest_path, workspace_manifest)
        for policy, budget in POLICIES:
            short_policy = {"no_persistent_memory": "none", "repo_note_full": "note", "paste_workspace_all_files": "bundle"}.get(policy, f"nb{budget}")
            run_id = f"{short_task}-{short_policy}"
            run_root = batch / "runs" / run_id
            run_root.mkdir(parents=True)
            context, provenance = _context_for(task, workspace, policy, budget, run_root)
            score = _grade_context(context, gold, estimate_tokens)
            budget_overrun = max(0, score["context_tokens_estimated"] - budget) if budget is not None else None
            context_path = run_root / "context.txt"
            context_path.write_text(context, encoding="utf-8")
            result = {
                "record_type": "deterministic_context_sweep",
                "batch_id": batch.name,
                "run_id": run_id,
                "task_id": task["task_id"],
                "task_domain": task["domain"],
                "task_definition_sha256": _sha(task_path),
                "answer_key_sha256": _sha(gold_path),
                "protocol_mode": "development_context_coverage_only",
                "policy": policy,
                "context_budget_tokens": budget,
                "budget_overrun_tokens": budget_overrun,
                "requested_budget_honored": score["context_tokens_estimated"] <= budget if budget is not None else None,
                "tokenizer_id": TOKENIZER_ID,
                "workspace_file_count": workspace_manifest["file_count"],
                "workspace_text_bytes": workspace_manifest["text_bytes"],
                "workspace_available_text_tokens": workspace_manifest["available_text_tokens"],
                "workspace_manifest_sha256": workspace_manifest["manifest_sha256"],
                "workspace_manifest": f"workspace_manifests/{short_task}.json",
                "context_sha256": hashlib.sha256(context.encode("utf-8")).hexdigest(),
                "context_artifact": f"runs/{run_id}/context.txt",
                "provenance": provenance,
                **score,
                "live_model_calls": 0,
                "empirical_task_quality": None,
                "provider_cost": None,
            }
            _json_write(run_root / "context_result.json", result)
            rows.append({key: result.get(key) for key in ("run_id", "task_id", "task_domain", "policy", "context_budget_tokens", "context_tokens_estimated", "budget_overrun_tokens", "requested_budget_honored", "workspace_file_count", "workspace_text_bytes", "workspace_available_text_tokens", "workspace_manifest_sha256", "facts_covered", "facts_total", "fact_coverage_rate", "critical_facts_covered", "critical_facts_total", "critical_fact_coverage_rate", "fact_bearing_text_tokens_estimated", "unmapped_context_tokens_estimated", "uncovered_fact_ids")})
            raw_results.append(result)

    csv_path = batch / "context_sweep.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        for row in rows:
            writer.writerow({key: json.dumps(value) if isinstance(value, list) else value for key, value in row.items()})
    _json_write(batch / "context_sweep.json", {"record_type": "context_sweep_batch", "batch_id": batch.name, "live_model_calls": 0, "empirical_task_quality": None, "results": raw_results})

    policies = [policy for policy, _ in POLICIES]
    coverage_by_policy = []
    tokens_by_policy = []
    for policy in policies:
        items = [row for row in rows if row["policy"] == policy]
        coverage_by_policy.append(sum(row["critical_fact_coverage_rate"] or 0 for row in items) / len(items) * 100 if items else None)
        tokens_by_policy.append(sum(row["context_tokens_estimated"] for row in items) / len(items) if items else None)
    charts = batch / "charts"
    charts.mkdir()
    _svg_chart(charts / "critical_fact_coverage.svg", "Critical facts present in context · heuristic only", policies, [("Mean coverage", coverage_by_policy)], percent=True)
    _svg_chart(charts / "context_tokens.svg", "Estimated supplied context size · no model calls", policies, [("Mean tokens", tokens_by_policy)], suffix=" tokens")

    lines = ["# Deterministic context sweep", "", "**Development proxy only:** no model sessions were run. These scores count frozen answer-key patterns visible in context text; they do not show that an agent can recall, reason from, or complete a task using that context.", "", f"- Tasks: {len(list((EVAL / 'tasks' / 'dev').glob('*.json')))}", f"- Policies: {len(POLICIES)}", f"- Context records: {len(rows)}", "- Live model calls: 0", f"- Token estimator: `{TOKENIZER_ID}`", "", "## Results", "", "| Task | Policy | Budget | Estimated context tokens | Budget overrun | Critical fact coverage | All fact coverage | Unmapped context tokens |", "|---|---|---:|---:|---:|---:|---:|---:|"]
    for row in rows:
        budget_text = "—" if row["context_budget_tokens"] is None else str(row["context_budget_tokens"])
        overrun_text = "—" if row["budget_overrun_tokens"] is None else str(row["budget_overrun_tokens"])
        lines.append(f"| {row['task_id']} | {row['policy']} | {budget_text} | {row['context_tokens_estimated']} | {overrun_text} | {row['critical_fact_coverage_rate']:.1%} | {row['fact_coverage_rate']:.1%} | {row['unmapped_context_tokens_estimated']} |")
    lines.extend(["", "## Interpretation limits", "", "- The full-file bundle includes every UTF-8 text file in each synthetic workspace, including the unrelated-project decoy. It is a local proxy for pasting all files, not a human-timed workflow.", "- `repo_note_full` and Notebook policies contain the same seed facts in different presentation formats. The Notebook also applies its actual deterministic context builder at each configured budget.", "- Fact-bearing text-token counts use exact output patterns on memory text chunks. Unmapped tokens include formatting and content that the frozen answer key does not classify as a required fact; they are not automatically irrelevant to an agent.", "- The direct-pattern grader estimates fact visibility, not answer quality; a frozen live receiving task is still required.", "- Token counts use Project Notebook's estimator. Provider usage, cached tokens, latency, and dollars are not measured here.", "- Budgets below the mandatory context header/summary floor may be exceeded; the table reports the observed overrun rather than hiding it.", "- These three workspaces are small. Size effects need separately generated medium and large fixtures before drawing conclusions.", "", "## Charts", "", "![Critical fact context coverage](charts/critical_fact_coverage.svg)", "", "![Context token estimates](charts/context_tokens.svg)", ""])
    (batch / "report.md").write_text("\n".join(lines), encoding="utf-8")
    event = {"event": "deterministic_context_sweep", "protocol_version": "0.1", "base_sha": "389adc46c105bf683c821ecda7deae7a7eadd01d", "batch_id": batch.name, "tasks": len(list((EVAL / "tasks" / "dev").glob("*.json"))), "policies": len(POLICIES), "records": len(rows), "live_model_calls": 0, "empirical_task_quality": None, "status": "completed_development_proxy_only"}
    _json_write(batch / "iteration_event.json", event)
    if record_iteration:
        with (EVAL / "ITERATION_LOG.jsonl").open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(event, ensure_ascii=False) + "\n")
    return batch


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="new output directory; must not already exist")
    args = parser.parse_args()
    try:
        batch = run_sweep(args.output)
    except Exception as exc:
        event = {"event": "context_sweep_failure", "protocol_version": "0.1", "live_model_calls": 0, "status": "failed", "error_type": type(exc).__name__, "error": str(exc)[:1000]}
        with (EVAL / "ITERATION_LOG.jsonl").open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(event, ensure_ascii=False) + "\n")
        raise
    print(json.dumps({"batch_dir": str(batch), "records": len(POLICIES) * len(list((EVAL / "tasks" / "dev").glob("*.json"))), "status": "development_proxy_complete", "live_model_calls": 0}, indent=2))


if __name__ == "__main__":
    main()
