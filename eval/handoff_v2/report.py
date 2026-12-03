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
    return record.get("status") != "dry_run" and record.get("protocol_mode") != "dry_fixture"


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
    keys = ("initial_handoff", "followup", "correction", "manual_memory_transfer")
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
        "total_until_verified_seconds": record.get("time_seconds", {}).get("total_until_verified"),
        "user_words_total": _word_total(record),
        "manual_transfer_steps": record.get("user_words", {}).get("manual_transfer_steps"),
        "memory_entries_created": record.get("memory_operations", {}).get("entries_created"),
        "memory_entries_updated": record.get("memory_operations", {}).get("entries_updated"),
        "memory_artifacts_reviewed": record.get("memory_operations", {}).get("artifacts_reviewed"),
        "provider_reported_usd_total": _cost_total(record, "provider"),
        "estimated_usd_total": _cost_total(record, "estimate"),
        "cost_basis": record.get("cost", {}).get("basis"),
        "measured_phases": ",".join(phases),
    }


def _aggregate(records: list[dict[str, Any]]) -> dict[str, Any]:
    empirical = [record for record in records if _is_empirical(record)]
    groups: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for record in empirical:
        groups[(record["protocol_mode"], record["condition"])].append(record)
    summaries = []
    for (mode, condition), group in sorted(groups.items()):
        metrics = [_metrics(record) for record in group]
        def avg(key: str) -> float | None:
            values = [item[key] for item in metrics if item.get(key) is not None]
            return statistics.mean(values) if values else None
        summaries.append({
            "protocol_mode": mode,
            "condition": condition,
            "attempts": len(group),
            "completed": sum(record.get("status") == "completed" for record in group),
            "verified_complete_rate": statistics.mean(bool(record.get("quality", {}).get("verified_complete")) for record in group),
            "mean_input_tokens_total": avg("input_tokens_total"),
            "mean_cached_input_tokens_total": avg("cached_input_tokens_total"),
            "mean_output_tokens_total": avg("output_tokens_total"),
            "mean_model_wall_seconds_total": avg("model_wall_seconds_total"),
            "mean_setup_seconds": avg("setup_seconds"),
            "mean_human_active_seconds": avg("human_active_seconds"),
            "mean_total_until_verified_seconds": avg("total_until_verified_seconds"),
            "mean_user_words_total": avg("user_words_total"),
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

    by_pair: dict[tuple[str, str, str, int, str], dict[str, list[dict[str, Any]]]] = defaultdict(lambda: defaultdict(list))
    for record in empirical:
        key = (record.get("batch_id", "unknown"), record["protocol_mode"], record["task_id"], record.get("replicate", 1), record.get("pair_id") or "")
        by_pair[key][record["condition"]].append(record)
    paired = []
    break_even = []
    for (batch_id, mode, task_id, replicate, pair_id), condition_lists in sorted(by_pair.items()):
        duplicate_counts = {condition: len(items) for condition, items in condition_lists.items() if len(items) > 1}
        if duplicate_counts:
            paired.append({"batch_id": batch_id, "protocol_mode": mode, "task_id": task_id, "replicate": replicate, "pair_id": pair_id or None, "status": "ambiguous_duplicate_condition_records", "duplicate_counts": json.dumps(duplicate_counts, sort_keys=True)})
            continue
        conditions = {condition: items[0] for condition, items in condition_lists.items()}
        notebook = conditions.get("notebook")
        if not notebook:
            continue
        for baseline_name in ("none", "agents_md"):
            baseline = conditions.get(baseline_name)
            if not baseline:
                continue
            notebook_metrics, baseline_metrics = _metrics(notebook), _metrics(baseline)
            paired.append({
                "batch_id": batch_id, "protocol_mode": mode, "task_id": task_id, "replicate": replicate, "pair_id": pair_id or None, "status": "paired",
                "contrast": f"notebook_vs_{baseline_name}",
                "verified_complete_delta": int(bool(notebook.get("quality", {}).get("verified_complete"))) - int(bool(baseline.get("quality", {}).get("verified_complete"))),
                "input_tokens_delta": _subtract(notebook_metrics["input_tokens_total"], baseline_metrics["input_tokens_total"]),
                "output_tokens_delta": _subtract(notebook_metrics["output_tokens_total"], baseline_metrics["output_tokens_total"]),
                "model_wall_seconds_delta": _subtract(notebook_metrics["model_wall_seconds_total"], baseline_metrics["model_wall_seconds_total"]),
                "user_words_delta": _subtract(notebook_metrics["user_words_total"], baseline_metrics["user_words_total"]),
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
                        break_even.append({"batch_id": batch_id, "protocol_mode": mode, "task_id": task_id, "replicate": replicate, "pair_id": pair_id or None, "contrast": f"notebook_vs_{baseline_name}", "basis": cost_basis, "status": "not_computable_missing_phase_cost", "target_handoffs_to_recoup": None})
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
                    break_even.append({"batch_id": batch_id, "protocol_mode": mode, "task_id": task_id, "replicate": replicate, "pair_id": pair_id or None, "contrast": f"notebook_vs_{baseline_name}", "basis": cost_basis, "status": status, "source_creation_premium_usd": source_premium, "receiving_saving_per_handoff_usd": per_handoff_saving, "target_handoffs_to_recoup": recoup})
    version_groups: dict[tuple[str, str, str], list[dict[str, Any]]] = defaultdict(list)
    for record in empirical:
        version_groups[(record.get("protocol_mode", "unknown"), record.get("code_sha", "unknown"), record.get("condition", "unknown"))].append(record)
    versions = []
    for (mode, sha, condition), group in sorted(version_groups.items()):
        versions.append({
            "protocol_mode": mode, "code_sha": sha, "condition": condition, "attempts": len(group),
            "verified_complete_rate": statistics.mean(bool(record.get("quality", {}).get("verified_complete")) for record in group),
            "mean_input_tokens_total": _mean([_metrics(record)["input_tokens_total"] for record in group]),
            "mean_model_wall_seconds_total": _mean([_metrics(record)["model_wall_seconds_total"] for record in group]),
        })
    return {"total_records": len(records), "empirical_records": len(empirical), "excluded_dry_records": len(records) - len(empirical), "condition_summary": summaries, "paired_comparisons": paired, "break_even": break_even, "version_comparisons": versions}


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
            "pair_id": record.get("pair_id"), "condition": record.get("condition"), "protocol_mode": record.get("protocol_mode"),
            "replicate": record.get("replicate"), "status": record.get("status"), "code_sha": record.get("code_sha"),
            "empirical_eligible": _is_empirical(record), "verified_complete": record.get("quality", {}).get("verified_complete"),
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
            "source_version": record.get("source", {}).get("version"), "target_provider": record.get("target", {}).get("provider"),
            "target_model": record.get("target", {}).get("model"), "target_version": record.get("target", {}).get("version"),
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
            "source_instructions_words": record.get("user_words", {}).get("source_instructions"), "initial_handoff_words": record.get("user_words", {}).get("initial_handoff"),
            "followup_words": record.get("user_words", {}).get("followup"), "correction_words": record.get("user_words", {}).get("correction"),
            "manual_memory_transfer_words": record.get("user_words", {}).get("manual_memory_transfer"), "manual_transfer_steps": record.get("user_words", {}).get("manual_transfer_steps"),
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


def _build_charts(out: Path, summary: dict[str, Any]) -> None:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for item in summary["condition_summary"]:
        grouped[item["protocol_mode"]].append(item)
    out.mkdir(parents=True, exist_ok=True)
    for mode in ("controlled_retrieval", "end_to_end_creation"):
        selected = grouped.get(mode, [])
        categories = [condition for condition in CONDITIONS if any(item["condition"] == condition for item in selected)]
        def series_for(key: str, name: str) -> list[tuple[str, list[float | None]]]:
            return [(name, [next((r.get(key) for r in selected if r["condition"] == c), None) for c in categories])]
        chart_dir = out / mode
        chart_dir.mkdir(parents=True, exist_ok=True)
        quality_values = [next((r.get("verified_complete_rate") * 100 for r in selected if r["condition"] == c and r.get("verified_complete_rate") is not None), None) for c in categories]
        _svg_chart(chart_dir / "quality.svg", f"Verified completion · {mode}", categories, [("Verified complete", quality_values)], percent=True)
        _svg_chart(chart_dir / "tokens.svg", f"Mean tokens · {mode}", categories, [
            ("Input", [next((r.get("mean_input_tokens_total") for r in selected if r["condition"] == c), None) for c in categories]),
            ("Output", [next((r.get("mean_output_tokens_total") for r in selected if r["condition"] == c), None) for c in categories]),
        ], suffix=" tokens")
        _svg_chart(chart_dir / "time.svg", f"Model wall time · {mode}", categories, series_for("mean_model_wall_seconds_total", "Model seconds"), suffix=" s")
        _svg_chart(chart_dir / "words.svg", f"User-authored words · {mode}", categories, series_for("mean_user_words_total", "User words"), suffix=" words")
        _svg_chart(chart_dir / "cost.svg", f"Cost · {mode}", categories, [
            ("Provider reported USD", [next((r.get("mean_provider_reported_usd_total") for r in selected if r["condition"] == c), None) for c in categories]),
            ("Rate-card estimate USD", [next((r.get("mean_estimated_usd_total") for r in selected if r["condition"] == c), None) for c in categories]),
        ], suffix=" USD")
        break_rows = [item for item in summary["break_even"] if item.get("protocol_mode") == mode and item.get("target_handoffs_to_recoup") is not None]
        be_categories = [f"{item['contrast']} · {item['basis']}" for item in break_rows]
        _svg_chart(chart_dir / "break_even.svg", "Handoffs to recoup creation cost", be_categories, [("Handoffs", [item["target_handoffs_to_recoup"] for item in break_rows])], suffix=" handoffs")
        version_rows = [row for row in summary["version_comparisons"] if row["protocol_mode"] == mode]
        version_labels = [f"{row['code_sha'][:8]} · {row['condition']}" for row in version_rows]
        version_quality = [row["verified_complete_rate"] * 100 for row in version_rows]
        version_tokens = [row["mean_input_tokens_total"] for row in version_rows]
        version_times = [row["mean_model_wall_seconds_total"] for row in version_rows]
        version_count = len({row["code_sha"] for row in version_rows})
        message = "Need empirical runs on 2+ code SHAs" if version_count < 2 else "No eligible empirical data"
        _svg_chart(chart_dir / "versions.svg", f"Version completion · {mode}", version_labels if version_count >= 2 else [], [("Completion", version_quality)] if version_count >= 2 else [], percent=True, empty_message=message)
        _svg_chart(chart_dir / "version_tokens.svg", f"Version input tokens · {mode}", version_labels if version_count >= 2 else [], [("Input tokens", version_tokens)] if version_count >= 2 else [], suffix=" tokens", empty_message=message)
        _svg_chart(chart_dir / "version_time.svg", f"Version model time · {mode}", version_labels if version_count >= 2 else [], [("Model seconds", version_times)] if version_count >= 2 else [], suffix=" s", empty_message=message)


def report(input_dir: Path, output_dir: Path | None = None) -> Path:
    input_dir = input_dir.resolve()
    out = (output_dir or (input_dir / "report")).resolve()
    out.mkdir(parents=True, exist_ok=True)
    records = _run_records(input_dir)
    summary = _aggregate(records)
    _write_csv(out / "records.csv", records)
    for name, rows in (("paired_comparisons.csv", summary["paired_comparisons"]), ("break_even.csv", summary["break_even"]), ("version_comparisons.csv", summary["version_comparisons"])):
        keys = list(dict.fromkeys(key for row in rows for key in row)) or ["status"]
        with (out / name).open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=keys)
            writer.writeheader()
            writer.writerows(rows)
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    _build_charts(out / "charts", summary)
    lines = ["# Handoff v2 run report", "", f"- Raw records found: {summary['total_records']}", f"- Eligible empirical records: {summary['empirical_records']}", f"- Dry records excluded: {summary['excluded_dry_records']}", "", "Dry records and fixture counters are never included in empirical estimates.", "", "## Condition summaries", "", "| Protocol | Condition | Attempts | Verified complete | Mean input tokens | Mean output tokens | Mean model seconds | Mean user words | Provider USD | Estimated USD | Input N | Time N | Words N | Provider cost N |", "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for row in summary["condition_summary"]:
        fmt = lambda value: "—" if value is None else f"{value:.2f}"
        lines.append(f"| {row['protocol_mode']} | {row['condition']} | {row['attempts']} | {row['verified_complete_rate']:.1%} | {fmt(row['mean_input_tokens_total'])} | {fmt(row['mean_output_tokens_total'])} | {fmt(row['mean_model_wall_seconds_total'])} | {fmt(row['mean_user_words_total'])} | {fmt(row['mean_provider_reported_usd_total'])} | {fmt(row['mean_estimated_usd_total'])} | {row['input_tokens_observed_attempts']} | {row['model_time_observed_attempts']} | {row['user_words_observed_attempts']} | {row['provider_cost_observed_attempts']} |")
    if not summary["condition_summary"]:
        lines.extend(["| — | — | 0 | — | — | — | — | — | — | — | 0 | 0 | 0 | 0 |", "", "No empirical records are present. This is expected for fixture-only dry validation."])
    lines.extend(["", "## Paired contrasts", "", "| Batch | Protocol | Task | Contrast | Quality Δ | Input tokens Δ | Output tokens Δ | Model seconds Δ | User words Δ | Provider USD Δ | Estimate USD Δ | Status |", "|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|"])
    for row in summary["paired_comparisons"]:
        if row.get("status") != "paired":
            lines.append(f"| {row.get('batch_id', '—')} | {row.get('protocol_mode', '—')} | {row.get('task_id', '—')} | — | — | — | — | — | — | — | — | {row.get('status')} |")
            continue
        fmt = lambda value: "—" if value is None else f"{value:.2f}"
        lines.append(f"| {row['batch_id']} | {row['protocol_mode']} | {row['task_id']} | {row['contrast']} | {row['verified_complete_delta']} | {fmt(row['input_tokens_delta'])} | {fmt(row['output_tokens_delta'])} | {fmt(row['model_wall_seconds_delta'])} | {fmt(row['user_words_delta'])} | {fmt(row['provider_reported_usd_delta'])} | {fmt(row['estimated_usd_delta'])} | paired |")
    if not summary["paired_comparisons"]:
        lines.append("| — | — | — | — | — | — | — | — | — | — | — | No complete empirical pairs |")
    lines.extend(["", "## Interpretation limits", "", "- Review `records.csv` for per-run values and missing-phase coverage before comparing means.", "- Controlled retrieval and end-to-end memory creation have separate reports and charts.", "- Input and cached-input tokens are separate views; cached input is a subset of input.", "- Provider-reported USD and rate-card estimates are separate columns and charts.", "- Break-even is computed only for paired end-to-end runs with source and receiving cost for both conditions.", "- Version charts require empirical runs on at least two code SHAs; a single SHA is not evidence of improvement.", "- Efficiency wins require maintained verified quality and lower measured resources under the predeclared protocol.", "", "## Controlled retrieval charts", "", "![Verified completion](charts/controlled_retrieval/quality.svg)", "", "![Token use](charts/controlled_retrieval/tokens.svg)", "", "![Time](charts/controlled_retrieval/time.svg)", "", "![User words](charts/controlled_retrieval/words.svg)", "", "![Cost](charts/controlled_retrieval/cost.svg)", "", "![Version completion](charts/controlled_retrieval/versions.svg)", "", "![Version input tokens](charts/controlled_retrieval/version_tokens.svg)", "", "![Version model time](charts/controlled_retrieval/version_time.svg)", "", "## End-to-end creation charts", "", "![Verified completion](charts/end_to_end_creation/quality.svg)", "", "![Token use](charts/end_to_end_creation/tokens.svg)", "", "![Time](charts/end_to_end_creation/time.svg)", "", "![User words](charts/end_to_end_creation/words.svg)", "", "![Cost](charts/end_to_end_creation/cost.svg)", "", "![Break-even](charts/end_to_end_creation/break_even.svg)", "", "![Version completion](charts/end_to_end_creation/versions.svg)", "", "![Version input tokens](charts/end_to_end_creation/version_tokens.svg)", "", "![Version model time](charts/end_to_end_creation/version_time.svg)", ""])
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
