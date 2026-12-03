"""Populate an iteration's planned matrix from immutable batch report records."""

from __future__ import annotations

import argparse
import csv
import os
from pathlib import Path


FIELD_MAP = {
    "run_status": "status",
    "product_sha": "code_sha",
    "task_version": "task_version",
    "gold_sha": "gold_sha256",
    "prompt_version": "prompt_sha256",
    "source_provider": "source_provider",
    "source_model": "source_model",
    "source_model_version": "source_version",
    "target_provider": "target_provider",
    "target_model": "target_model",
    "target_model_version": "target_version",
    "source_input_tokens": "source_input_tokens",
    "source_cached_input_tokens": "source_cached_input_tokens",
    "source_output_tokens": "source_output_tokens",
    "target_input_tokens": "target_input_tokens",
    "target_cached_input_tokens": "target_cached_input_tokens",
    "target_output_tokens": "target_output_tokens",
    "followup_input_delta": "followup_input_token_delta",
    "followup_cached_input_delta": "followup_cached_input_token_delta",
    "followup_output_delta": "followup_output_token_delta",
    "usage_scope": "token_usage_scope",
    "tool_calls": "tool_call_count",
    "mcp_calls": "mcp_call_count",
    "setup_seconds": "setup_seconds",
    "source_seconds": "source_seconds",
    "target_seconds": "target_seconds",
    "followup_seconds": "followup_seconds",
    "total_attempt_wall_seconds": "total_attempt_wall_seconds",
    "human_active_seconds": "human_active_seconds",
    "human_memory_authoring_seconds": "human_authoring_seconds",
    "human_review_seconds": "human_review_seconds",
    "human_transfer_seconds": "human_transfer_seconds",
    "human_correction_seconds": "human_correction_seconds",
    "total_until_verified_seconds": "total_until_verified_seconds",
    "source_instruction_words": "source_instructions_words",
    "initial_handoff_words": "initial_handoff_words",
    "followup_user_words": "followup_words",
    "correction_words": "correction_words",
    "manual_memory_transfer_words": "manual_memory_transfer_words",
    "manual_transfer_steps": "manual_transfer_steps",
    "required_facts_correct": "facts_correct",
    "required_facts_total": "facts_total",
    "wrong_facts": "facts_wrong",
    "unknown_facts": "facts_unknown",
    "verified_checks_passed": "checks_passed",
    "verified_checks_total": "checks_total",
    "false_claims_committed": "false_claims_committed",
    "cross_project_leaks": "cross_project_leaks",
    "verified_complete": "verified_complete",
    "entries_created": "memory_entries_created",
    "entries_updated": "memory_entries_updated",
    "artifacts_reviewed": "memory_artifacts_reviewed",
    "workspace_file_count": "workspace_file_count",
    "workspace_text_bytes": "workspace_text_bytes",
    "available_text_tokens": "available_text_tokens",
    "context_policy": "context_policy",
    "context_budget_tokens": "context_budget_tokens",
    "supplied_context_tokens": "supplied_context_tokens",
    "relevant_context_tokens": "relevant_context_tokens",
    "cost_basis": "cost_basis",
    "source_provider_reported_usd": "source_provider_usd",
    "target_provider_reported_usd": "target_provider_usd",
    "followup_provider_reported_usd": "followup_provider_usd",
    "source_list_price_estimate_usd": "source_estimated_usd",
    "target_list_price_estimate_usd": "target_estimated_usd",
    "followup_list_price_estimate_usd": "followup_estimated_usd",
    "run_id": "run_id",
    "pair_id": "pair_id",
}


def ensure_attempt_wall_column(matrix_path: Path) -> None:
    with matrix_path.open(newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        fields = list(reader.fieldnames or [])
        rows = list(reader)
    if "total_attempt_wall_seconds" in fields:
        return
    insert_at = fields.index("total_until_verified_seconds") + 1 if "total_until_verified_seconds" in fields else len(fields)
    fields.insert(insert_at, "total_attempt_wall_seconds")
    temp_path = matrix_path.with_suffix(".csv.tmp")
    with temp_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    os.replace(temp_path, matrix_path)


def populate(iteration_dir: Path, batch_dir: Path, version: str) -> int:
    matrix_path = iteration_dir / "comparison_matrix.csv"
    records_path = batch_dir / "report" / "records.csv"
    if not matrix_path.is_file() or not records_path.is_file():
        raise FileNotFoundError("expected comparison_matrix.csv and report/records.csv")
    ensure_attempt_wall_column(matrix_path)

    with matrix_path.open(newline="", encoding="utf-8-sig") as stream:
        matrix_rows = list(csv.DictReader(stream))
        matrix_fields = list(matrix_rows[0]) if matrix_rows else []
    if not matrix_rows:
        raise ValueError("iteration matrix is empty")

    with records_path.open(newline="", encoding="utf-8-sig") as stream:
        records = list(csv.DictReader(stream))
    if any(record.get("implementation_version") != version for record in records):
        raise ValueError(f"batch contains records outside implementation version {version}")

    by_cell: dict[tuple[str, str, str, str], dict[str, str]] = {}
    for record in records:
        key = (record["task_id"], record["condition"], record["protocol_mode"], record["replicate"])
        if key in by_cell:
            raise ValueError(f"duplicate run record for {key}")
        by_cell[key] = record

    relative_batch = Path("../../runs") / batch_dir.name
    matched = 0
    for row in matrix_rows:
        key = (row["task_id"], row["condition"], row["protocol_mode"], row["replicate"])
        record = by_cell.get(key)
        if record is None:
            raise ValueError(f"no batch record matches planned cell {key}")
        row["iteration_id"] = iteration_dir.name
        row["measurement_state"] = "measured" if record.get("empirical_eligible") == "True" else "excluded"
        for target, source in FIELD_MAP.items():
            if target in row:
                row[target] = record.get(source, "") or ""

        run_path = relative_batch / "runs" / record["run_id"]
        raw_paths = [run_path / name for name in ("source-events.jsonl", "target-events.jsonl")]
        row["raw_log"] = "; ".join(path.as_posix() for path in raw_paths if (batch_dir / "runs" / record["run_id"] / path.name).is_file())
        row["grader_output"] = (run_path / "grade.json").as_posix()
        row["notes"] = (
            "Single replicate; Codex CLI only. Provider model ID and run-level dollars unavailable; "
            "subscription use is unallocated. Human active/review/transfer time was not observed."
        )
        matched += 1

    expected = {(row["task_id"], row["condition"], row["protocol_mode"], row["replicate"]) for row in matrix_rows}
    extras = set(by_cell) - expected
    if extras:
        raise ValueError(f"batch has records outside the planned iteration matrix: {sorted(extras)}")

    temp_path = matrix_path.with_suffix(".csv.tmp")
    with temp_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=matrix_fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(matrix_rows)
    os.replace(temp_path, matrix_path)
    return matched


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("iteration_dir", type=Path)
    parser.add_argument("batch_dir", type=Path, nargs="?")
    parser.add_argument("--version", choices=["V0", "V1", "V2", "V3", "V4"])
    parser.add_argument("--ensure-schema-only", action="store_true")
    args = parser.parse_args()
    if args.ensure_schema_only:
        ensure_attempt_wall_column(args.iteration_dir / "comparison_matrix.csv")
        print(f"Ensured metric columns for {args.iteration_dir}")
        return 0
    if args.batch_dir is None or args.version is None:
        parser.error("batch_dir and --version are required unless --ensure-schema-only is set")
    count = populate(args.iteration_dir, args.batch_dir, args.version)
    print(f"Populated {count} planned cells from {args.batch_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
