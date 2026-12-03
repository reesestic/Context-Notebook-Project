"""Aggregate run records to CSV/JSON/Markdown and dependency-free SVG charts."""

from __future__ import annotations

import argparse
import csv
import html
import json
import math
import statistics
from collections import defaultdict
from pathlib import Path
from typing import Any

from metrics import known_sum, strict_total, token_totals


CONDITIONS = ("none", "agents_md", "notebook", "pasted_summary")
COLORS = ("#64748b", "#2563eb", "#7c3aed", "#0f766e")
CONDITION_LABELS = {
    "none": "No memory",
    "agents_md": "Repo note",
    "notebook": "Notebook",
    "pasted_summary": "Manual handoff",
}
IMPLEMENTATION_VERSIONS = ("V0", "V1", "V2", "V3", "V4")


def _run_records(path: Path) -> list[dict[str, Any]]:
    records = []
    for candidate in sorted(path.rglob("record-*.json")):
        try:
            data = json.loads(candidate.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(data, dict) and "run_id" in data and "condition" in data:
            records.append(data)
    return records


def _is_empirical(record: dict[str, Any]) -> bool:
    return (record.get("run_stage") == "frozen_final"
            and record.get("status") != "dry_run"
            and record.get("protocol_mode") != "dry_fixture")


def _is_completed_measurement(record: dict[str, Any]) -> bool:
    """Only completed task sessions enter effect-size/resource averages.

    Keep timeout and infrastructure records in the raw export and attempt counts,
    but do not turn an unavailable run into zero task quality or zero tokens.
    """
    return (_is_empirical(record) and record.get("status") == "completed"
            and not record.get("protocol_violations"))


def _phase_names(record: dict[str, Any]) -> tuple[str, ...]:
    if record.get("protocol_mode") == "controlled_retrieval":
        return ("target", "followup")
    return ("source", "target", "followup")


def _phase_total(record: dict[str, Any], metric: str) -> float | None:
    phases = _phase_names(record)
    return strict_total([record.get(metric, {}).get(phase) for phase in phases])


def _input_total(record: dict[str, Any]) -> float | None:
    phases = _phase_names(record)
    values = []
    for phase in phases:
        key = {"source": "source_input", "target": "target_input", "followup": "followup_input_delta"}[phase]
        values.append(record.get("tokens", {}).get(key))
    return strict_total(values)


def _cached_total(record: dict[str, Any]) -> float | None:
    phases = _phase_names(record)
    values = []
    for phase in phases:
        key = {"source": "source_cached_input", "target": "target_cached_input", "followup": "followup_cached_input_delta"}[phase]
        values.append(record.get("tokens", {}).get(key))
    return strict_total(values)


def _output_total(record: dict[str, Any]) -> float | None:
    phases = _phase_names(record)
    values = []
    for phase in phases:
        key = {"source": "source_output", "target": "target_output", "followup": "followup_output_delta"}[phase]
        values.append(record.get("tokens", {}).get(key))
    return strict_total(values)


def _word_total(record: dict[str, Any]) -> float | None:
    words = record.get("user_words", {})
    keys = ("initial_handoff", "followup", "correction")
    if record.get("protocol_mode") == "end_to_end_creation":
        keys = ("source_instructions",) + keys
    return strict_total([words.get(key) for key in keys])


def _cost_total(record: dict[str, Any], basis: str) -> float | None:
    keys = {
        "provider": {"source": "source_provider_reported_usd", "target": "target_provider_reported_usd", "followup": "followup_provider_reported_usd"},
        "estimate": {"source": "source_estimated_usd", "target": "target_estimated_usd", "followup": "followup_estimated_usd"},
    }[basis]
    return strict_total([record.get("cost", {}).get(keys[phase]) for phase in _phase_names(record)])


def _metrics(record: dict[str, Any]) -> dict[str, Any]:
    input_total, cached_total, output_total = _input_total(record), _cached_total(record), _output_total(record)
    all_tokens = token_totals(record)
    phases = _phase_names(record)
    memory_only = record.get("quality", {}).get("memory_only", {})
    memory_only_total = memory_only.get("facts_total")
    memory_only_correct = memory_only.get("facts_correct")
    time_seconds = record.get("time_seconds", {})
    verified_complete = record.get("quality", {}).get("verified_complete") is True
    total_attempt_wall = time_seconds.get("total_attempt_wall")
    if total_attempt_wall is None:
        # V0 records predate this correctly named field. Their old
        # total_until_verified value actually measured elapsed attempt time.
        total_attempt_wall = time_seconds.get("total_until_verified")
    return {
        "input_tokens_total": input_total,
        "cached_input_tokens_total": cached_total,
        "output_tokens_total": output_total,
        "known_input_tokens_partial": all_tokens["input"]["sum"],
        "input_token_phases_observed": all_tokens["input"]["observed"],
        "input_token_phases_missing": all_tokens["input"]["missing"],
        "model_wall_seconds_total": _phase_total(record, "time_seconds"),
        "setup_seconds": record.get("time_seconds", {}).get("setup"),
        "human_active_seconds": record.get("time_seconds", {}).get("human_active"),
        "human_authoring_seconds": record.get("time_seconds", {}).get("human_authoring"),
        "human_review_seconds": record.get("time_seconds", {}).get("human_review"),
        "human_transfer_seconds": record.get("time_seconds", {}).get("human_transfer"),
        "human_correction_seconds": record.get("time_seconds", {}).get("human_correction"),
        "total_attempt_wall_seconds": total_attempt_wall,
        "total_until_verified_seconds": time_seconds.get("total_until_verified") if verified_complete else None,
        "user_words_total": _word_total(record),
        "manual_transfer_words": record.get("user_words", {}).get("manual_memory_transfer"),
        "manual_transfer_steps": record.get("user_words", {}).get("manual_transfer_steps"),
        "prompt_words_total": strict_total([_word_total(record), record.get("user_words", {}).get("manual_memory_transfer")]),
        "model_handoff_words": record.get("handoff_artifact", {}).get("model_authored_words"),
        "copied_handoff_words": record.get("handoff_artifact", {}).get("copied_payload_words"),
        "memory_entries_created": record.get("memory_operations", {}).get("entries_created"),
        "memory_entries_updated": record.get("memory_operations", {}).get("entries_updated"),
        "memory_artifacts_reviewed": record.get("memory_operations", {}).get("artifacts_reviewed"),
        "provider_reported_usd_total": _cost_total(record, "provider"),
        "estimated_usd_total": _cost_total(record, "estimate"),
        "memory_only_facts_correct": memory_only_correct,
        "memory_only_facts_wrong": memory_only.get("facts_wrong"),
        "memory_only_facts_unknown": memory_only.get("facts_unknown"),
        "memory_only_facts_total": memory_only_total,
        "memory_only_fact_recall_rate": (memory_only_correct / memory_only_total
                                         if isinstance(memory_only_correct, (int, float))
                                         and isinstance(memory_only_total, (int, float))
                                         and memory_only_total > 0 else None),
        "cost_basis": record.get("cost", {}).get("basis"),
        "measured_phases": ",".join(phases),
    }


def _aggregate(records: list[dict[str, Any]]) -> dict[str, Any]:
    empirical = [record for record in records if _is_empirical(record)]
    completed = [record for record in empirical if _is_completed_measurement(record)]
    groups: dict[tuple[str, str, str], list[dict[str, Any]]] = defaultdict(list)
    for record in empirical:
        groups[(record["protocol_mode"], record.get("implementation_version", "unversioned"), record["condition"])].append(record)
    summaries = []
    for (mode, implementation_version, condition), group in sorted(groups.items()):
        measured = [record for record in group if _is_completed_measurement(record)]
        metrics = [_metrics(record) for record in measured]
        def avg(key: str) -> float | None:
            values = [item[key] for item in metrics if item.get(key) is not None]
            return statistics.mean(values) if values else None
        summaries.append({
            "protocol_mode": mode,
            "implementation_version": implementation_version,
            "condition": condition,
            "attempts": len(group),
            "completed": sum(_is_completed_measurement(record) for record in group),
            "timeouts": sum(record.get("status") == "timeout" for record in group),
            "infrastructure_failures": sum(record.get("status") == "infrastructure_failure" for record in group),
            "protocol_violation_attempts": sum(bool(record.get("protocol_violations")) for record in group),
            "verified_complete_rate": statistics.mean(bool(record.get("quality", {}).get("verified_complete")) for record in measured) if measured else None,
            "mean_memory_only_fact_recall_rate": avg("memory_only_fact_recall_rate"),
            "mean_memory_only_facts_wrong": avg("memory_only_facts_wrong"),
            "mean_input_tokens_total": avg("input_tokens_total"),
            "mean_cached_input_tokens_total": avg("cached_input_tokens_total"),
            "mean_output_tokens_total": avg("output_tokens_total"),
            "mean_model_wall_seconds_total": avg("model_wall_seconds_total"),
            "mean_total_attempt_wall_seconds": avg("total_attempt_wall_seconds"),
            "mean_setup_seconds": avg("setup_seconds"),
            "mean_human_active_seconds": avg("human_active_seconds"),
            "mean_total_until_verified_seconds": avg("total_until_verified_seconds"),
            "mean_user_words_total": avg("user_words_total"),
            "mean_prompt_words_total": avg("prompt_words_total"),
            "mean_manual_transfer_words": avg("manual_transfer_words"),
            "mean_manual_transfer_steps": avg("manual_transfer_steps"),
            "mean_model_handoff_words": avg("model_handoff_words"),
            "mean_copied_handoff_words": avg("copied_handoff_words"),
            "mean_human_authoring_seconds": avg("human_authoring_seconds"),
            "mean_human_review_seconds": avg("human_review_seconds"),
            "mean_human_transfer_seconds": avg("human_transfer_seconds"),
            "mean_human_correction_seconds": avg("human_correction_seconds"),
            "user_words_observed_attempts": sum(item["user_words_total"] is not None for item in metrics),
            "input_tokens_observed_attempts": sum(item["input_tokens_total"] is not None for item in metrics),
            "model_time_observed_attempts": sum(item["model_wall_seconds_total"] is not None for item in metrics),
            "provider_cost_observed_attempts": sum(item["provider_reported_usd_total"] is not None for item in metrics),
            "estimated_cost_observed_attempts": sum(item["estimated_usd_total"] is not None for item in metrics),
            "mean_provider_reported_usd_total": avg("provider_reported_usd_total"),
            "mean_estimated_usd_total": avg("estimated_usd_total"),
            "verified_checks": sum(record.get("quality", {}).get("final", {}).get("checks_passed", 0) for record in group),
            "total_checks": sum(record.get("quality", {}).get("final", {}).get("checks_total", 0) for record in group),
        })

    by_pair: dict[tuple[str, str, str, str, int, str], dict[str, list[dict[str, Any]]]] = defaultdict(lambda: defaultdict(list))
    for record in empirical:
        key = (record.get("batch_id", "unknown"), record.get("implementation_version", "unversioned"), record["protocol_mode"], record["task_id"], record.get("replicate", 1), record.get("pair_id") or "")
        by_pair[key][record["condition"]].append(record)
    paired = []
    break_even = []
    for (batch_id, implementation_version, mode, task_id, replicate, pair_id), condition_lists in sorted(by_pair.items()):
        duplicate_counts = {condition: len(items) for condition, items in condition_lists.items() if len(items) > 1}
        if duplicate_counts:
            paired.append({"batch_id": batch_id, "implementation_version": implementation_version, "protocol_mode": mode, "task_id": task_id, "replicate": replicate, "pair_id": pair_id or None, "status": "ambiguous_duplicate_condition_records", "duplicate_counts": json.dumps(duplicate_counts, sort_keys=True)})
            continue
        conditions = {condition: items[0] for condition, items in condition_lists.items()}
        notebook = conditions.get("notebook")
        if not notebook:
            continue
        for baseline_name in ("none", "agents_md", "pasted_summary"):
            baseline = conditions.get(baseline_name)
            if not baseline:
                continue
            if not (_is_completed_measurement(notebook) and _is_completed_measurement(baseline)):
                paired.append({"batch_id": batch_id, "implementation_version": implementation_version,
                               "protocol_mode": mode, "task_id": task_id, "replicate": replicate,
                               "pair_id": pair_id or None, "status": "incomplete_condition_run",
                               "contrast": f"notebook_vs_{baseline_name}",
                               "notebook_status": notebook.get("status"),
                               "baseline_status": baseline.get("status")})
                continue
            notebook_metrics, baseline_metrics = _metrics(notebook), _metrics(baseline)
            paired.append({
                "batch_id": batch_id, "implementation_version": implementation_version, "protocol_mode": mode, "task_id": task_id, "replicate": replicate, "pair_id": pair_id or None, "status": "paired",
                "contrast": f"notebook_vs_{baseline_name}",
                "verified_complete_delta": int(bool(notebook.get("quality", {}).get("verified_complete"))) - int(bool(baseline.get("quality", {}).get("verified_complete"))),
                "memory_only_fact_recall_delta": _subtract(notebook_metrics["memory_only_fact_recall_rate"], baseline_metrics["memory_only_fact_recall_rate"]),
                "input_tokens_delta": _subtract(notebook_metrics["input_tokens_total"], baseline_metrics["input_tokens_total"]),
                "output_tokens_delta": _subtract(notebook_metrics["output_tokens_total"], baseline_metrics["output_tokens_total"]),
                "model_wall_seconds_delta": _subtract(notebook_metrics["model_wall_seconds_total"], baseline_metrics["model_wall_seconds_total"]),
                "attempt_wall_seconds_delta": _subtract(notebook_metrics["total_attempt_wall_seconds"], baseline_metrics["total_attempt_wall_seconds"]),
                "time_until_verified_seconds_delta": _subtract(notebook_metrics["total_until_verified_seconds"], baseline_metrics["total_until_verified_seconds"]),
                "user_words_delta": _subtract(notebook_metrics["user_words_total"], baseline_metrics["user_words_total"]),
                "prompt_words_delta": _subtract(notebook_metrics["prompt_words_total"], baseline_metrics["prompt_words_total"]),
                "provider_reported_usd_delta": _subtract(notebook_metrics["provider_reported_usd_total"], baseline_metrics["provider_reported_usd_total"]),
                "estimated_usd_delta": _subtract(notebook_metrics["estimated_usd_total"], baseline_metrics["estimated_usd_total"]),
            })
            if mode == "end_to_end_creation":
                for cost_basis in ("provider", "estimate"):
                    n_source = _phase_cost(notebook, cost_basis, "source")
                    b_source = _phase_cost(baseline, cost_basis, "source")
                    n_target = _phase_target_cost(notebook, cost_basis)
                    b_target = _phase_target_cost(baseline, cost_basis)
                    if None in (n_source, b_source, n_target, b_target):
                        break_even.append({"batch_id": batch_id, "implementation_version": implementation_version, "protocol_mode": mode, "task_id": task_id, "replicate": replicate, "pair_id": pair_id or None, "contrast": f"notebook_vs_{baseline_name}", "basis": cost_basis, "status": "not_computable_missing_phase_cost", "target_handoffs_to_recoup": None})
                        continue
                    source_premium = n_source - b_source
                    per_handoff_saving = b_target - n_target
                    if per_handoff_saving <= 0:
                        recoup = None
                        status = "no_positive_receiving_session_saving"
                    elif source_premium <= 0:
                        recoup = 1
                        status = "no_extra_creation_cost; saving_on_first_handoff"
                    else:
                        recoup = math.ceil(source_premium / per_handoff_saving)
                        status = "computed_from_observed_phase_costs"
                    break_even.append({"batch_id": batch_id, "implementation_version": implementation_version, "protocol_mode": mode, "task_id": task_id, "replicate": replicate, "pair_id": pair_id or None, "contrast": f"notebook_vs_{baseline_name}", "basis": cost_basis, "status": status, "source_creation_premium_usd": source_premium, "receiving_saving_per_handoff_usd": per_handoff_saving, "target_handoffs_to_recoup": recoup})
    version_groups: dict[tuple[str, str, str, str, str], list[dict[str, Any]]] = defaultdict(list)
    for record in empirical:
        version_groups[(record.get("protocol_mode", "unknown"), record.get("implementation_version", "unversioned"), record.get("code_sha", "unknown"), record.get("task_id", "unknown"), record.get("condition", "unknown"))].append(record)
    versions = []
    for (mode, implementation_version, sha, task_id, condition), group in sorted(version_groups.items()):
        measured_group = [record for record in group if _is_completed_measurement(record)]
        group_metrics = [_metrics(record) for record in measured_group]
        versions.append({
            "protocol_mode": mode, "implementation_version": implementation_version, "code_sha": sha, "task_id": task_id, "condition": condition, "attempts": len(group),
            "completed": len(measured_group),
            "verified_complete_rate": statistics.mean(bool(record.get("quality", {}).get("verified_complete")) for record in measured_group) if measured_group else None,
            "mean_memory_only_fact_recall_rate": _mean([item["memory_only_fact_recall_rate"] for item in group_metrics]),
            "mean_input_tokens_total": _mean([item["input_tokens_total"] for item in group_metrics]),
            "mean_cached_input_tokens_total": _mean([item["cached_input_tokens_total"] for item in group_metrics]),
            "mean_output_tokens_total": _mean([item["output_tokens_total"] for item in group_metrics]),
            "mean_model_wall_seconds_total": _mean([item["model_wall_seconds_total"] for item in group_metrics]),
            "mean_total_attempt_wall_seconds": _mean([item["total_attempt_wall_seconds"] for item in group_metrics]),
            "mean_setup_seconds": _mean([item["setup_seconds"] for item in group_metrics]),
            "mean_human_active_seconds": _mean([item["human_active_seconds"] for item in group_metrics]),
            "mean_human_authoring_seconds": _mean([item["human_authoring_seconds"] for item in group_metrics]),
            "mean_human_review_seconds": _mean([item["human_review_seconds"] for item in group_metrics]),
            "mean_human_transfer_seconds": _mean([item["human_transfer_seconds"] for item in group_metrics]),
            "mean_human_correction_seconds": _mean([item["human_correction_seconds"] for item in group_metrics]),
            "mean_total_until_verified_seconds": _mean([item["total_until_verified_seconds"] for item in group_metrics]),
            "mean_user_words_total": _mean([item["user_words_total"] for item in group_metrics]),
            "mean_prompt_words_total": _mean([item["prompt_words_total"] for item in group_metrics]),
            "mean_manual_transfer_words": _mean([item["manual_transfer_words"] for item in group_metrics]),
            "mean_manual_transfer_steps": _mean([item["manual_transfer_steps"] for item in group_metrics]),
            "mean_model_handoff_words": _mean([item["model_handoff_words"] for item in group_metrics]),
            "mean_copied_handoff_words": _mean([item["copied_handoff_words"] for item in group_metrics]),
            "mean_provider_reported_usd_total": _mean([item["provider_reported_usd_total"] for item in group_metrics]),
            "mean_estimated_usd_total": _mean([item["estimated_usd_total"] for item in group_metrics]),
        })
    return {"total_records": len(records), "empirical_records": len(completed),
            "live_attempt_records": len(empirical),
            "excluded_dry_records": sum(record.get("status") == "dry_run" or record.get("protocol_mode") == "dry_fixture" for record in records),
            "excluded_development_records": sum(not _is_empirical(record) and record.get("status") != "dry_run" and record.get("protocol_mode") != "dry_fixture" for record in records),
            "excluded_infrastructure_records": sum(_is_empirical(record) and not _is_completed_measurement(record) for record in records),
            "protocol_violation_records": sum(bool(record.get("protocol_violations")) for record in empirical),
            "condition_summary": summaries, "paired_comparisons": paired,
            "break_even": break_even, "version_comparisons": versions}


def _mean(values: list[Any]) -> float | None:
    present = [value for value in values if value is not None]
    return statistics.mean(present) if present else None


def _subtract(left: float | None, right: float | None) -> float | None:
    return left - right if left is not None and right is not None else None


def _phase_cost(record: dict[str, Any], basis: str, phase: str) -> float | None:
    key = f"{phase}_{'provider_reported' if basis == 'provider' else 'estimated'}_usd"
    return record.get("cost", {}).get(key)


def _phase_target_cost(record: dict[str, Any], basis: str) -> float | None:
    target = _phase_cost(record, basis, "target")
    followup = _phase_cost(record, basis, "followup")
    if target is None or followup is None:
        return None
    return target + followup


def _write_csv(path: Path, records: list[dict[str, Any]]) -> None:
    rows = []
    for record in records:
        row = {
            "run_id": record.get("run_id"), "batch_id": record.get("batch_id"), "task_id": record.get("task_id"),
            "task_version": record.get("task_version"), "task_sha256": record.get("task_sha256"),
            "gold_sha256": record.get("gold_sha256"), "prompt_sha256": record.get("prompt_sha256"),
            "pair_id": record.get("pair_id"), "condition": record.get("condition"), "protocol_mode": record.get("protocol_mode"),
            "run_stage": record.get("run_stage"),
            "replicate": record.get("replicate"), "status": record.get("status"), "implementation_version": record.get("implementation_version"), "code_sha": record.get("code_sha"), "evaluation_sha": record.get("evaluation_sha"),
            "product_tree_sha256": record.get("product_tree_sha256"), "evaluation_tree_sha256": record.get("evaluation_tree_sha256"),
            "memory_snapshot_sha256": record.get("memory_snapshot_sha256"),
            "memory_before_target_sha256": record.get("memory_before_target_sha256"),
            "memory_after_sha256": record.get("memory_after_sha256"),
            "protocol_violations": ";".join(record.get("protocol_violations", [])),
            "empirical_eligible": _is_completed_measurement(record), "verified_complete": record.get("quality", {}).get("verified_complete"),
            "facts_correct": record.get("quality", {}).get("final", {}).get("facts_correct"),
            "facts_wrong": record.get("quality", {}).get("final", {}).get("facts_wrong"),
            "facts_unknown": record.get("quality", {}).get("final", {}).get("facts_unknown"),
            "checks_passed": record.get("quality", {}).get("final", {}).get("checks_passed"),
            "checks_total": record.get("quality", {}).get("final", {}).get("checks_total"),
            "initial_facts_correct": record.get("quality", {}).get("initial", {}).get("facts_correct"),
            "initial_facts_wrong": record.get("quality", {}).get("initial", {}).get("facts_wrong"),
            "initial_facts_unknown": record.get("quality", {}).get("initial", {}).get("facts_unknown"),
            "initial_checks_passed": record.get("quality", {}).get("initial", {}).get("checks_passed"),
            "initial_checks_total": record.get("quality", {}).get("initial", {}).get("checks_total"),
            "source_provider": record.get("source", {}).get("provider"), "source_model": record.get("source", {}).get("model"),
            "source_version": record.get("source", {}).get("version"), "source_cli_version": record.get("source", {}).get("cli_version"), "target_provider": record.get("target", {}).get("provider"),
            "target_model": record.get("target", {}).get("model"), "target_version": record.get("target", {}).get("version"), "target_cli_version": record.get("target", {}).get("cli_version"),
            "source_turns": record.get("turns", {}).get("source"), "target_turns_before_followup": record.get("turns", {}).get("target_before_followup"),
            "followup_turns": record.get("turns", {}).get("followup"),
            "source_input_tokens": record.get("tokens", {}).get("source_input"), "source_cached_input_tokens": record.get("tokens", {}).get("source_cached_input"),
            "source_output_tokens": record.get("tokens", {}).get("source_output"), "target_input_tokens": record.get("tokens", {}).get("target_input"),
            "target_cached_input_tokens": record.get("tokens", {}).get("target_cached_input"), "target_output_tokens": record.get("tokens", {}).get("target_output"),
            "followup_input_token_delta": record.get("tokens", {}).get("followup_input_delta"), "followup_cached_input_token_delta": record.get("tokens", {}).get("followup_cached_input_delta"),
            "followup_output_token_delta": record.get("tokens", {}).get("followup_output_delta"), "token_usage_scope": record.get("tokens", {}).get("usage_scope"),
            "source_seconds": record.get("time_seconds", {}).get("source"), "target_seconds": record.get("time_seconds", {}).get("target"),
            "followup_seconds": record.get("time_seconds", {}).get("followup"), "setup_seconds": record.get("time_seconds", {}).get("setup"),
            "human_active_seconds": record.get("time_seconds", {}).get("human_active"),
            "human_authoring_seconds": record.get("time_seconds", {}).get("human_authoring"),
            "human_review_seconds": record.get("time_seconds", {}).get("human_review"),
            "human_transfer_seconds": record.get("time_seconds", {}).get("human_transfer"),
            "human_correction_seconds": record.get("time_seconds", {}).get("human_correction"),
            "source_instructions_words": record.get("user_words", {}).get("source_instructions"), "initial_handoff_words": record.get("user_words", {}).get("initial_handoff"),
            "followup_words": record.get("user_words", {}).get("followup"), "correction_words": record.get("user_words", {}).get("correction"),
            "manual_memory_transfer_words": record.get("user_words", {}).get("manual_memory_transfer"), "manual_transfer_steps": record.get("user_words", {}).get("manual_transfer_steps"),
            "handoff_model_authored_words": record.get("handoff_artifact", {}).get("model_authored_words"),
            "handoff_copied_payload_words": record.get("handoff_artifact", {}).get("copied_payload_words"),
            "handoff_artifact_bytes": record.get("handoff_artifact", {}).get("artifact_bytes"),
            "handoff_payload_tokens": record.get("handoff_artifact", {}).get("payload_tokens"),
            "memory_entries_created": record.get("memory_operations", {}).get("entries_created"), "memory_entries_updated": record.get("memory_operations", {}).get("entries_updated"),
            "memory_artifacts_reviewed": record.get("memory_operations", {}).get("artifacts_reviewed"),
            "source_provider_usd": record.get("cost", {}).get("source_provider_reported_usd"), "target_provider_usd": record.get("cost", {}).get("target_provider_reported_usd"),
            "followup_provider_usd": record.get("cost", {}).get("followup_provider_reported_usd"), "source_estimated_usd": record.get("cost", {}).get("source_estimated_usd"),
            "target_estimated_usd": record.get("cost", {}).get("target_estimated_usd"), "followup_estimated_usd": record.get("cost", {}).get("followup_estimated_usd"),
            "workspace_file_count": record.get("experimental_factors", {}).get("repository_file_count"),
            "workspace_text_bytes": record.get("experimental_factors", {}).get("repository_text_bytes"),
            "available_text_tokens": record.get("experimental_factors", {}).get("available_text_tokens"),
            "available_text_tokenizer": record.get("experimental_factors", {}).get("available_text_tokenizer"),
            "context_policy": record.get("experimental_factors", {}).get("context_policy"),
            "context_budget_tokens": record.get("experimental_factors", {}).get("context_budget_tokens"),
            "supplied_context_tokens": record.get("experimental_factors", {}).get("supplied_context_tokens"),
            "supplied_context_tokenizer": record.get("experimental_factors", {}).get("supplied_context_tokenizer"),
            "relevant_context_tokens": record.get("experimental_factors", {}).get("relevant_context_tokens"),
            "relevant_context_tokenizer": record.get("experimental_factors", {}).get("relevant_context_tokenizer"),
            "mcp_call_count": sum(call.get("count", 0) for call in record.get("mcp_calls", [])),
            "tool_call_count": sum(call.get("count", 0) for call in record.get("tool_calls", [])),
        }
        row.update(_metrics(record))
        rows.append(row)
    fieldnames = list(dict.fromkeys(key for row in rows for key in row)) or ["run_id"]
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _svg_chart(path: Path, title: str, categories: list[str], series: list[tuple[str, list[float | None]]], *, suffix: str = "", percent: bool = False, empty_message: str = "No eligible empirical data") -> None:
    width, height = 900, 500
    left, right, top, bottom = 86, 30, 72, 112
    plot_w, plot_h = width - left - right, height - top - bottom
    vals = [v for _, arr in series for v in arr if v is not None and math.isfinite(v)]
    max_val = max(vals) if vals else 0
    max_scale = 100.0 if percent else (max_val * 1.15 if max_val > 0 else 1.0)
    chunks = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
              '<rect width="100%" height="100%" fill="#ffffff"/>',
              f'<text x="{left}" y="38" font-family="Arial,sans-serif" font-size="22" font-weight="700" fill="#0f172a">{html.escape(title)}</text>']
    if not categories or not vals:
        chunks.append(f'<text x="{width/2}" y="{height/2}" text-anchor="middle" font-family="Arial,sans-serif" font-size="18" fill="#64748b">{html.escape(empty_message)}</text>')
        chunks.append('<text x="450" y="276" text-anchor="middle" font-family="Arial,sans-serif" font-size="12" fill="#94a3b8">Dry fixtures are excluded from these charts.</text>')
        chunks.append("</svg>")
        path.write_text("\n".join(chunks), encoding="utf-8")
        return
    for tick in range(5):
        y = top + plot_h * tick / 4
        amount = max_scale * (4 - tick) / 4
        label = f"{amount:.0f}{'%' if percent else suffix}"
        chunks.append(f'<line x1="{left}" y1="{y:.1f}" x2="{width-right}" y2="{y:.1f}" stroke="#e2e8f0"/>')
        chunks.append(f'<text x="{left-12}" y="{y+4:.1f}" text-anchor="end" font-family="Arial,sans-serif" font-size="11" fill="#64748b">{label}</text>')
    group_w = plot_w / max(1, len(categories))
    bar_group_w = group_w * 0.7
    count_series = max(1, len(series))
    bar_w = bar_group_w / count_series
    for cat_idx, category in enumerate(categories):
        cx = left + group_w * (cat_idx + 0.5)
        for si, (name, values) in enumerate(series):
            value = values[cat_idx] if cat_idx < len(values) else None
            if value is None:
                continue
            bar_h = max(0, min(plot_h, plot_h * float(value) / max_scale))
            x = cx - bar_group_w / 2 + si * bar_w
            y = top + plot_h - bar_h
            color = COLORS[si % len(COLORS)]
            chunks.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{bar_w-4:.1f}" height="{bar_h:.1f}" rx="3" fill="{color}"/>')
            shown = f"{value:.1f}{'%' if percent else suffix}"
            chunks.append(f'<text x="{x+bar_w/2-2:.1f}" y="{max(top+12,y-5):.1f}" text-anchor="middle" font-family="Arial,sans-serif" font-size="10" fill="#334155">{shown}</text>')
        label = html.escape(category.replace("_", " "))
        chunks.append(f'<text x="{cx:.1f}" y="{height-bottom+24}" text-anchor="middle" font-family="Arial,sans-serif" font-size="12" fill="#334155">{label}</text>')
    legend_x = left
    for i, (name, _) in enumerate(series):
        x = legend_x + i * 180
        chunks.append(f'<rect x="{x}" y="{height-36}" width="12" height="12" fill="{COLORS[i % len(COLORS)]}"/>')
        chunks.append(f'<text x="{x+18}" y="{height-25}" font-family="Arial,sans-serif" font-size="11" fill="#334155">{html.escape(name)}</text>')
    chunks.append("</svg>")
    path.write_text("\n".join(chunks), encoding="utf-8")


def _svg_line_chart(path: Path, title: str, categories: list[str], series: list[tuple[str, list[float | None]]], *, suffix: str = "", percent: bool = False, empty_message: str = "No eligible empirical data") -> None:
    """Write a small-multiple-friendly line chart with gaps for missing data."""
    width, height = 900, 500
    left, right, top, bottom = 86, 32, 72, 112
    plot_w, plot_h = width - left - right, height - top - bottom
    vals = [v for _, arr in series for v in arr if v is not None and math.isfinite(v)]
    max_val = max(vals) if vals else 0
    max_scale = 100.0 if percent else (max_val * 1.15 if max_val > 0 else 1.0)
    chunks = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
              '<rect width="100%" height="100%" fill="#ffffff"/>',
              f'<text x="{left}" y="38" font-family="Arial,sans-serif" font-size="22" font-weight="700" fill="#0f172a">{html.escape(title)}</text>']
    if not categories or not vals:
        chunks.append(f'<text x="{width/2}" y="{height/2}" text-anchor="middle" font-family="Arial,sans-serif" font-size="18" fill="#64748b">{html.escape(empty_message)}</text>')
        chunks.append('<text x="450" y="276" text-anchor="middle" font-family="Arial,sans-serif" font-size="12" fill="#94a3b8">Dry fixtures are excluded from these charts.</text>')
        chunks.append("</svg>")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n".join(chunks), encoding="utf-8")
        return
    for tick in range(5):
        y = top + plot_h * tick / 4
        amount = max_scale * (4 - tick) / 4
        label = f"{amount:.0f}{'%' if percent else suffix}"
        chunks.append(f'<line x1="{left}" y1="{y:.1f}" x2="{width-right}" y2="{y:.1f}" stroke="#e2e8f0"/>')
        chunks.append(f'<text x="{left-12}" y="{y+4:.1f}" text-anchor="end" font-family="Arial,sans-serif" font-size="11" fill="#64748b">{label}</text>')
    step = plot_w / max(1, len(categories) - 1) if len(categories) > 1 else 0
    x_positions = [left + step * i if len(categories) > 1 else left + plot_w / 2 for i in range(len(categories))]
    for i, category in enumerate(categories):
        chunks.append(f'<text x="{x_positions[i]:.1f}" y="{height-bottom+24}" text-anchor="middle" font-family="Arial,sans-serif" font-size="12" fill="#334155">{html.escape(category)}</text>')
    for si, (name, values) in enumerate(series):
        color = COLORS[si % len(COLORS)]
        points = []
        for i, value in enumerate(values[:len(categories)]):
            if value is None or not math.isfinite(value):
                points.append(None)
                continue
            y = top + plot_h - plot_h * max(0, min(max_scale, float(value))) / max_scale
            points.append((x_positions[i], y, float(value)))
        for i in range(len(points) - 1):
            if points[i] is not None and points[i + 1] is not None:
                x1, y1, _ = points[i]
                x2, y2, _ = points[i + 1]
                chunks.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{color}" stroke-width="3"/>')
        for point in points:
            if point is None:
                continue
            x, y, value = point
            label = f"{value:.2f}{'%' if percent else suffix}"
            chunks.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" fill="{color}"><title>{html.escape(name)}: {html.escape(label)}</title></circle>')
    legend_y = height - 36
    slot = (width - left - right) / max(1, len(series))
    for i, (name, _) in enumerate(series):
        x = left + i * slot
        chunks.append(f'<line x1="{x}" y1="{legend_y-5}" x2="{x+14}" y2="{legend_y-5}" stroke="{COLORS[i % len(COLORS)]}" stroke-width="3"/>')
        chunks.append(f'<circle cx="{x+7}" cy="{legend_y-5}" r="3" fill="{COLORS[i % len(COLORS)]}"/>')
        chunks.append(f'<text x="{x+20}" y="{legend_y}" font-family="Arial,sans-serif" font-size="11" fill="#334155">{html.escape(name)}</text>')
    chunks.append("</svg>")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(chunks), encoding="utf-8")


def _build_charts(out: Path, summary: dict[str, Any]) -> None:
    """Write method-comparison charts and V0-V4 trend small multiples."""
    out.mkdir(parents=True, exist_ok=True)
    trend_metrics = {
        "quality": ("verified_complete_rate", "Verified completion", "%", True),
        "memory_only_recall": ("mean_memory_only_fact_recall_rate", "Memory-only fact recall", "%", True),
        "input_tokens": ("mean_input_tokens_total", "Input tokens", " tokens", False),
        "cached_input_tokens": ("mean_cached_input_tokens_total", "Cached input tokens (subset of input)", " tokens", False),
        "output_tokens": ("mean_output_tokens_total", "Output tokens", " tokens", False),
        "model_time": ("mean_model_wall_seconds_total", "Model wall time", " s", False),
        "attempt_wall_time": ("mean_total_attempt_wall_seconds", "Total attempt wall time", " s", False),
        "human_time": ("mean_human_active_seconds", "Human active time", " s", False),
        "user_words": ("mean_user_words_total", "User-authored words", " words", False),
        "prompt_words": ("mean_prompt_words_total", "Prompt words including pasted handoff", " words", False),
        "provider_cost": ("mean_provider_reported_usd_total", "Provider-reported cost", " USD", False),
        "estimated_cost": ("mean_estimated_usd_total", "Rate-card cost estimate", " USD", False),
    }
    for mode in ("controlled_retrieval", "end_to_end_creation"):
        (out / mode).mkdir(parents=True, exist_ok=True)
        stage_rows = [r for r in summary["condition_summary"] if r["protocol_mode"] == mode]
        versions = list(IMPLEMENTATION_VERSIONS)
        extras = sorted({r["implementation_version"] for r in stage_rows if r["implementation_version"] not in versions})
        versions.extend(extras)

        # Compare all four handoff methods within each implementation stage.
        for version in versions:
            selected = [r for r in stage_rows if r["implementation_version"] == version]
            categories = [c for c in CONDITIONS if any(r["condition"] == c for r in selected)]
            if not categories:
                continue
            chart_dir = out / mode / version
            chart_dir.mkdir(parents=True, exist_ok=True)
            quality = [next((r["verified_complete_rate"] * 100 for r in selected if r["condition"] == c and r["verified_complete_rate"] is not None), None) for c in categories]
            _svg_chart(chart_dir / "quality.svg", f"Verified completion · {version} · {mode}", [CONDITION_LABELS[c] for c in categories], [("Verified complete", quality)], percent=True)
            memory_recall = [next((r["mean_memory_only_fact_recall_rate"] * 100 for r in selected if r["condition"] == c and r["mean_memory_only_fact_recall_rate"] is not None), None) for c in categories]
            _svg_chart(chart_dir / "memory_only_recall.svg", f"Memory-only fact recall · {version} · {mode}", [CONDITION_LABELS[c] for c in categories], [("Memory-only recall", memory_recall)], percent=True)
            for filename, field, title, suffix in (
                ("input_tokens.svg", "mean_input_tokens_total", "Input tokens", " tokens"),
                ("cached_input_tokens.svg", "mean_cached_input_tokens_total", "Cached input tokens (subset)", " tokens"),
                ("output_tokens.svg", "mean_output_tokens_total", "Output tokens", " tokens"),
                ("model_time.svg", "mean_model_wall_seconds_total", "Model wall time", " s"),
                ("attempt_wall_time.svg", "mean_total_attempt_wall_seconds", "Total attempt wall time", " s"),
                ("human_time.svg", "mean_human_active_seconds", "Human active time", " s"),
                ("user_words.svg", "mean_user_words_total", "User-authored words", " words"),
                ("prompt_words.svg", "mean_prompt_words_total", "Prompt words including pasted handoff", " words"),
                ("provider_cost.svg", "mean_provider_reported_usd_total", "Provider-reported cost", " USD"),
                ("estimated_cost.svg", "mean_estimated_usd_total", "Rate-card estimate", " USD"),
            ):
                values = [next((r.get(field) for r in selected if r["condition"] == c), None) for c in categories]
                _svg_chart(chart_dir / filename, f"{title} · {version} · {mode}", [CONDITION_LABELS[c] for c in categories], [(title, values)], suffix=suffix)
        # Version trend charts: conditions are lines; missing versions stay gaps.
        trend_rows = [r for r in summary["version_comparisons"] if r["protocol_mode"] == mode]
        task_ids = sorted({r["task_id"] for r in trend_rows})
        trend_root = out / "version_trends" / mode
        trend_root.mkdir(parents=True, exist_ok=True)

        def write_trend_set(rows: list[dict[str, Any]], destination: Path, scope_title: str) -> None:
            destination.mkdir(parents=True, exist_ok=True)
            categories = list(IMPLEMENTATION_VERSIONS)
            for filename, (field, title, suffix, percent) in trend_metrics.items():
                series = []
                for condition in CONDITIONS:
                    values = []
                    for version in categories:
                        points = [r.get(field) for r in rows if r["implementation_version"] == version and r["condition"] == condition and r.get(field) is not None]
                        value = _mean(points)
                        values.append(value * 100 if percent and value is not None else value)
                    series.append((CONDITION_LABELS[condition], values))
                _svg_line_chart(destination / f"{filename}.svg", f"{title} by version · {scope_title} · {mode}", categories, series, suffix=suffix, percent=percent)

        write_trend_set(trend_rows, trend_root / "all", "All tasks")
        for task_id in task_ids:
            task_dir = trend_root / task_id
            write_trend_set([r for r in trend_rows if r["task_id"] == task_id], task_dir, task_id)

        be_rows = [r for r in summary["break_even"] if r.get("protocol_mode") == mode and r.get("target_handoffs_to_recoup") is not None]
        _svg_chart(out / mode / "break_even.svg", f"Handoffs to recoup memory creation · {mode}", [f"{r['implementation_version']} · {r['contrast']} · {r['basis']}" for r in be_rows], [("Handoffs", [r["target_handoffs_to_recoup"] for r in be_rows])], suffix=" handoffs")

def report(input_dir: Path, output_dir: Path | None = None) -> Path:
    input_dir = input_dir.resolve()
    out = (output_dir or (input_dir / "report")).resolve()
    out.mkdir(parents=True, exist_ok=True)
    records = _run_records(input_dir)
    summary = _aggregate(records)
    _write_csv(out / "records.csv", records)
    version_trends = [dict(row, version_index=IMPLEMENTATION_VERSIONS.index(row["implementation_version"]) if row["implementation_version"] in IMPLEMENTATION_VERSIONS else None) for row in summary["version_comparisons"]]
    for name, rows in (("condition_summary.csv", summary["condition_summary"]), ("paired_comparisons.csv", summary["paired_comparisons"]), ("break_even.csv", summary["break_even"]), ("version_comparisons.csv", summary["version_comparisons"]), ("version_trends.csv", version_trends)):
        keys = list(dict.fromkeys(key for row in rows for key in row)) or ["status"]
        with (out / name).open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=keys)
            writer.writeheader()
            writer.writerows(rows)
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    _build_charts(out / "charts", summary)
    lines = ["# Handoff v2 run report", "", f"- Raw records found: {summary['total_records']}", f"- Completed empirical measurements: {summary['empirical_records']}", f"- Live attempts retained: {summary['live_attempt_records']}", f"- Dry records excluded: {summary['excluded_dry_records']}", f"- Timeout/infrastructure records excluded from effect averages: {summary['excluded_infrastructure_records']}", "", "Dry records and fixture counters are never included in empirical estimates. Failed provider or infrastructure runs remain in raw exports and attempt counts, but do not count as zero quality or zero resource use.", "", "Attempt wall time includes setup and model phases through the final response. Time to verified completion is null unless the frozen acceptance checks pass.", "", "## Condition summaries", "", "| Version | Protocol | Method | Attempts | Completed | Verified complete | Mean input tokens | Mean output tokens | Model seconds | Attempt wall seconds | Human seconds | User-authored words | Prompt words | Provider USD | Estimated USD |", "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for row in summary["condition_summary"]:
        fmt = lambda value: "—" if value is None else f"{value:.2f}"
        rate = "—" if row["verified_complete_rate"] is None else f"{row['verified_complete_rate']:.1%}"
        lines.append(f"| {row['implementation_version']} | {row['protocol_mode']} | {CONDITION_LABELS.get(row['condition'], row['condition'])} | {row['attempts']} | {row['completed']} | {rate} | {fmt(row['mean_input_tokens_total'])} | {fmt(row['mean_output_tokens_total'])} | {fmt(row['mean_model_wall_seconds_total'])} | {fmt(row['mean_total_attempt_wall_seconds'])} | {fmt(row['mean_human_active_seconds'])} | {fmt(row['mean_user_words_total'])} | {fmt(row['mean_prompt_words_total'])} | {fmt(row['mean_provider_reported_usd_total'])} | {fmt(row['mean_estimated_usd_total'])} |")
    if not summary["condition_summary"]:
        lines.extend(["| — | — | — | 0 | — | — | — | — | — | — | — | — | — | — | — |", "", "No empirical records are present. This is expected for fixture-only dry validation."])
    lines.extend(["", "## Paired contrasts", "", "| Version | Batch | Protocol | Task | Contrast | Quality Δ | Input tokens Δ | Output tokens Δ | Model seconds Δ | User-authored words Δ | Prompt words Δ | Provider USD Δ | Estimate USD Δ | Status |", "|---|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|"])
    for row in summary["paired_comparisons"]:
        if row.get("status") != "paired":
            lines.append(f"| {row.get('implementation_version', '—')} | {row.get('batch_id', '—')} | {row.get('protocol_mode', '—')} | {row.get('task_id', '—')} | — | — | — | — | — | — | — | — | — | {row.get('status')} |")
            continue
        fmt = lambda value: "—" if value is None else f"{value:.2f}"
        lines.append(f"| {row['implementation_version']} | {row['batch_id']} | {row['protocol_mode']} | {row['task_id']} | {row['contrast']} | {row['verified_complete_delta']} | {fmt(row['input_tokens_delta'])} | {fmt(row['output_tokens_delta'])} | {fmt(row['model_wall_seconds_delta'])} | {fmt(row['user_words_delta'])} | {fmt(row['prompt_words_delta'])} | {fmt(row['provider_reported_usd_delta'])} | {fmt(row['estimated_usd_delta'])} | paired |")
    if not summary["paired_comparisons"]:
        lines.append("| — | — | — | — | — | — | — | — | — | — | — | — | — | No complete empirical pairs |")
    lines.extend(["", "## Interpretation limits", "", "- Review raw `records.csv` and per-task `version_comparisons.csv`; null means unmeasured, never zero.", "- Controlled retrieval and end-to-end memory creation are separate.", "- Input and cached-input tokens are separate views; cached input is a subset of input.", "- Provider-reported dollars and dated rate-card estimates are separate measures and charts.", "- Break-even uses paired end-to-end source and receiving phase costs only.", "- Version trend lines use V0–V4 as the x-axis and the four handoff methods as series; missing versions remain gaps.", "- Efficiency wins require maintained verified quality and lower predeclared resource totals; there is no composite score.", "", "## Version trends", "", "Controlled retrieval — completion:", "", "![Controlled retrieval completion by version](charts/version_trends/controlled_retrieval/all/quality.svg)", "", "Controlled retrieval — input tokens:", "", "![Controlled retrieval tokens by version](charts/version_trends/controlled_retrieval/all/input_tokens.svg)", "", "End-to-end creation — completion:", "", "![End-to-end completion by version](charts/version_trends/end_to_end_creation/all/quality.svg)", "", "End-to-end creation — input tokens:", "", "![End-to-end tokens by version](charts/version_trends/end_to_end_creation/all/input_tokens.svg)", "", "The `charts/version_trends/<protocol>/<task_id>/` folders contain the same metric set per task. Each implementation version also has a method-comparison chart set under `charts/<protocol>/<version>/`.", ""])
    lines.extend(["", "## Evaluation stage and validity", "",
                  f"- Development or task-design records retained but excluded from primary summaries: {summary['excluded_development_records']}.",
                  f"- Frozen-final attempts with protocol violations: {summary['protocol_violation_records']}.",
                  "- Only records tagged `run_stage=frozen_final`, completed, and free of protocol violations enter effect and resource averages.",
                  "- All sessions in this run set are Codex-to-Codex. These data do not establish cross-provider handoff performance.",
                  "- The pasted-summary condition is an automated copy proxy. Human review, typing, transfer time, and active time are not measured.",
                  "- Notebook retrieved-context tokens use the Project Notebook estimator; provider input/cached/output tokens remain separate measurements.",
                  "", "## Memory-only fact recall", "",
                  "This measures answer-key facts explicitly unavailable from the receiver prompt/workspace before handoff. UNKNOWN is not recall.",
                  "", "| Version | Protocol | Method | Attempts | Completed | Memory-only recall | Protocol violations |",
                  "|---|---|---|---:|---:|---:|---:|"])
    for row in summary["condition_summary"]:
        recall = "—" if row["mean_memory_only_fact_recall_rate"] is None else f"{row['mean_memory_only_fact_recall_rate']:.1%}"
        lines.append(f"| {row['implementation_version']} | {row['protocol_mode']} | {CONDITION_LABELS.get(row['condition'], row['condition'])} | {row['attempts']} | {row['completed']} | {recall} | {row['protocol_violation_attempts']} |")
    lines.extend(["", "## Memory-only recall trend", "",
                  "![Controlled retrieval memory-only fact recall](charts/version_trends/controlled_retrieval/all/memory_only_recall.svg)", "",
                  "![End-to-end memory-only fact recall](charts/version_trends/end_to_end_creation/all/memory_only_recall.svg)", ""])
    (out / "report.md").write_text("\n".join(lines), encoding="utf-8")
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="runs directory or batch directory containing record-*.json files")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = report(args.input, args.output)
    print(result)


if __name__ == "__main__":
    main()
