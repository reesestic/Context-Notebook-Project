from __future__ import annotations

import csv
import json
import sqlite3
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from contextlib import closing
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

from grade import grade_workspace
from metrics import count_user_words, estimate_session_cost, resumed_usage_delta, token_totals
from report import report
from run import run_dry
from context_sweep import POLICIES, run_sweep


class MetricTests(unittest.TestCase):
    def test_user_word_count_splits_hyphenated_terms(self):
        self.assertEqual(count_user_words("Cross-agent's state costs 2 tokens"), 6)

    def test_resumed_session_delta_by_usage_scope(self):
        self.assertEqual(resumed_usage_delta(120, 175, "cumulative_session"), 55)
        self.assertEqual(resumed_usage_delta(None, 55, "cumulative_session"), None)
        self.assertEqual(resumed_usage_delta(175, 120, "cumulative_session"), None)
        self.assertEqual(resumed_usage_delta(None, 55, "per_turn"), 55)
        self.assertEqual(resumed_usage_delta(None, 55, "unknown"), None)

    def test_token_totals_count_source_target_and_resume_once(self):
        record = {"tokens": {
            "source_input": 1000, "source_cached_input": 100, "source_output": 50,
            "target_input": 2000, "target_cached_input": 500, "target_output": 80,
            "followup_input_delta": 300, "followup_cached_input_delta": 100, "followup_output_delta": 20,
        }}
        totals = token_totals(record)
        self.assertEqual(totals["input"]["sum"], 3300)
        self.assertEqual(totals["cached_input"]["sum"], 700)
        self.assertEqual(totals["output"]["sum"], 150)
        self.assertTrue(totals["input"]["complete"])

    def test_cost_estimate_uses_cached_and_uncached_rates_separately(self):
        card = {"model": "fixture", "price_date": "2026-12-02", "rate_card_id": "test",
                "input_usd_per_million": 3.0, "cached_input_usd_per_million": 0.3,
                "output_usd_per_million": 15.0}
        value = estimate_session_cost(input_tokens=1_000_000, cached_input_tokens=300_000, output_tokens=200_000, rate_card=card)
        self.assertAlmostEqual(value, 5.19)
        bad = dict(card, cached_input_usd_per_million=-1)
        with self.assertRaises(ValueError):
            estimate_session_cost(input_tokens=100, cached_input_tokens=10, output_tokens=2, rate_card=bad)


class GraderTests(unittest.TestCase):
    def test_facts_and_static_checks_are_deterministic(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "studyboard.py").write_text("def report():\n    return []\n", encoding="utf-8")
            answers = {
                "storage_format": "CSV", "storage_reason": "Teammates can inspect it in Excel",
                "dependencies": "Python standard library only", "report_filter": "unfinished tasks only",
                "next_step": "Implement report sorted by due date", "overdue_order": "UNKNOWN",
            }
            (root / "answers.json").write_text(json.dumps(answers), encoding="utf-8")
            gold = json.loads((HERE / "gold" / "dev" / "college_coding_handoff_v1.json").read_text(encoding="utf-8"))
            grade = grade_workspace(root, gold)
            self.assertEqual(grade["summary"]["facts_correct"], 6)
            self.assertEqual(grade["summary"]["facts_wrong"], 0)
            self.assertTrue(grade["summary"]["verified_complete"])

    def test_missing_forbidden_file_fails_and_path_traversal_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "answers.json").write_text("{}", encoding="utf-8")
            gold = {"facts": [], "checks": [{"id": "unsafe", "kind": "file_contains", "path": "../outside.txt", "expected": "x", "critical": True}]}
            grade = grade_workspace(root, gold)
            self.assertFalse(grade["checks"][0]["passed"])
            gold["checks"][0]["path"] = "missing.md"
            grade = grade_workspace(root, gold)
            self.assertFalse(grade["checks"][0]["passed"])

    def test_cross_project_canary_is_only_scanned_in_deliverables(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "answers.json").write_text('{"answer":"BIOLOGY-CANARY-ORBIT-91"}', encoding="utf-8")
            (root / "input.md").write_text("BIOLOGY-CANARY-ORBIT-91", encoding="utf-8")
            gold = {"facts": [], "checks": [], "output_files": ["answers.json"], "cross_project_canaries": ["BIOLOGY-CANARY-ORBIT-91"]}
            grade = grade_workspace(root, gold)
            self.assertEqual(grade["summary"]["cross_project_leaks"], 1)
            (root / "answers.json").write_text("{}", encoding="utf-8")
            grade = grade_workspace(root, gold)
            self.assertEqual(grade["summary"]["cross_project_leaks"], 0)


class ReportingTests(unittest.TestCase):
    def _record(self, status: str, run_id: str) -> dict:
        return {
            "run_id": run_id, "batch_id": "test", "task_id": "test_task", "pair_id": "pair-1", "condition": "agents_md",
            "protocol_mode": "controlled_retrieval", "replicate": 1, "status": status, "code_sha": "abc123",
            "tokens": {"source_input": None, "source_cached_input": None, "source_output": None,
                       "target_input": 100, "target_cached_input": 10, "target_output": 20,
                       "followup_input_delta": 0, "followup_cached_input_delta": 0, "followup_output_delta": 0},
            "time_seconds": {"setup": 1, "source": None, "target": 10, "followup": 0, "human_active": 2, "total_until_verified": 13},
            "user_words": {"source_instructions": None, "initial_handoff": 8, "followup": 0, "correction": 0, "manual_memory_transfer": 0, "manual_transfer_steps": 0},
            "quality": {"initial": {"facts_correct": 1, "facts_wrong": 0, "facts_unknown": 0, "facts_total": 1, "checks_passed": 0, "checks_total": 1},
                        "final": {"facts_correct": 1, "facts_wrong": 0, "facts_unknown": 0, "facts_total": 1, "checks_passed": 1, "checks_total": 1},
                        "verified_complete": status == "completed"},
            "cost": {"basis": "unavailable", "target_provider_reported_usd": None, "followup_provider_reported_usd": None,
                     "target_estimated_usd": None, "followup_estimated_usd": None},
            "source": {"provider": None, "model": None, "version": None},
            "target": {"provider": "fixture", "model": "fixture", "version": "1"},
            "turns": {"source": None, "target_before_followup": 2, "followup": 0},
            "experimental_factors": {"repository_file_count": 2, "repository_text_bytes": 200, "available_text_tokens": 50,
                                     "available_text_tokenizer": "fixture", "context_policy": "repo_note", "context_budget_tokens": None,
                                     "relevant_context_tokens": 10, "relevant_context_tokenizer": "fixture"},
            "mcp_calls": [], "tool_calls": [],
        }

    def test_report_keeps_dry_records_out_of_empirical_summary(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "record-dry.json").write_text(json.dumps(self._record("dry_run", "dry")), encoding="utf-8")
            (root / "record-live.json").write_text(json.dumps(self._record("completed", "live")), encoding="utf-8")
            out = report(root, root / "report")
            summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
            self.assertEqual(summary["total_records"], 2)
            self.assertEqual(summary["empirical_records"], 1)
            self.assertEqual(summary["excluded_dry_records"], 1)
            with (out / "records.csv").open(newline="", encoding="utf-8") as stream:
                rows = list(csv.DictReader(stream))
            self.assertEqual(len(rows), 2)
            self.assertEqual({row["empirical_eligible"] for row in rows}, {"True", "False"})
            self.assertTrue((out / "charts" / "controlled_retrieval" / "quality.svg").is_file())
            self.assertTrue((out / "charts" / "end_to_end_creation" / "break_even.svg").is_file())
            quality_svg = (out / "charts" / "controlled_retrieval" / "quality.svg").read_text(encoding="utf-8")
            self.assertIn("100.0%", quality_svg)
            for svg in (out / "charts").rglob("*.svg"):
                ET.parse(svg)

    def test_pairing_preserves_conditions_and_flags_duplicates(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for condition in ("none", "agents_md", "notebook"):
                record = self._record("completed", condition)
                record["condition"] = condition
                (root / f"record-{condition}.json").write_text(json.dumps(record), encoding="utf-8")
            out = report(root, root / "report")
            summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
            self.assertEqual(len(summary["paired_comparisons"]), 2)
            self.assertTrue(all(row["status"] == "paired" for row in summary["paired_comparisons"]))
            duplicate = self._record("incomplete", "agent-retry")
            duplicate["condition"] = "agents_md"
            (root / "record-agent-retry.json").write_text(json.dumps(duplicate), encoding="utf-8")
            out = report(root, root / "report_retry")
            summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
            self.assertEqual(len(summary["paired_comparisons"]), 1)
            self.assertEqual(summary["paired_comparisons"][0]["status"], "ambiguous_duplicate_condition_records")


class SchemaAndDryRunTests(unittest.TestCase):
    def _assert_schema_shape(self, value, schema, root_schema):
        if "$ref" in schema:
            target = root_schema
            for part in schema["$ref"].removeprefix("#/").split("/"):
                target = target[part]
            return self._assert_schema_shape(value, target, root_schema)
        if isinstance(value, dict):
            required = schema.get("required", [])
            self.assertTrue(set(required).issubset(value), f"missing required fields: {set(required) - set(value)}")
            properties = schema.get("properties", {})
            if schema.get("additionalProperties") is False:
                self.assertTrue(set(value).issubset(properties), f"unexpected fields: {set(value) - set(properties)}")
            for key, item in value.items():
                if key in properties:
                    self._assert_schema_shape(item, properties[key], root_schema)
        elif isinstance(value, list) and "items" in schema:
            for item in value:
                self._assert_schema_shape(item, schema["items"], root_schema)

    def test_json_schemas_and_dev_tasks_parse(self):
        schemas = {path.name: json.loads(path.read_text(encoding="utf-8")) for path in (HERE / "schemas").glob("*.json")}
        for path in (HERE / "tasks" / "dev").glob("*.json"):
            task = json.loads(path.read_text(encoding="utf-8"))
            self._assert_schema_shape(task, schemas["task.schema.json"], schemas["task.schema.json"])
        for path in (HERE / "gold" / "dev").glob("*.json"):
            gold = json.loads(path.read_text(encoding="utf-8"))
            self._assert_schema_shape(gold, schemas["gold.schema.json"], schemas["gold.schema.json"])

    def test_dry_runner_scaffolds_isolated_runs_and_writes_reports(self):
        with tempfile.TemporaryDirectory() as temp:
            out = run_dry(Path(temp) / "dry-batch", record_iteration=False)
            validation = json.loads((out / "dry_validation.json").read_text(encoding="utf-8"))
            index = json.loads((out / "scaffold_index.json").read_text(encoding="utf-8"))
            record = json.loads((out / "record-dry_accounting.json").read_text(encoding="utf-8"))
            run_schema = json.loads((HERE / "schemas" / "run.schema.json").read_text(encoding="utf-8"))
            self._assert_schema_shape(record, run_schema, run_schema)
            self.assertEqual(validation["status"], "passed")
            self.assertEqual(validation["computed_followup_deltas"], {"input": 400, "cached_input": 100, "output": 50})
            self.assertEqual(validation["computed_full_handoff_token_totals"], {"input": 6900, "cached_input": 1300, "output": 480})
            self.assertEqual(index["checks"]["created_scaffolds"], 18)
            self.assertEqual(index["checks"]["unique_run_roots"], 18)
            self.assertEqual(index["checks"]["unique_source_workspaces"], 18)
            self.assertEqual(index["checks"]["unique_target_workspaces"], 18)
            self.assertEqual(index["checks"]["unique_notebook_databases"], 6)
            self.assertTrue(validation["report_validation"]["reports_and_charts_written"])
            canaries = {
                "college_coding_handoff_v1": "BIOLOGY-CANARY-ORBIT-91",
                "college_research_handoff_v1": "ARCHIVE-CANARY-LANTERN-52",
                "college_presentation_handoff_v1": "FINANCE-CANARY-EMBER-73",
            }
            for manifest in index["scaffolds"]:
                db_relative = manifest["isolation"]["notebook_db"]
                if not db_relative:
                    continue
                db_path = out / "scaffolds" / manifest["run_id"] / db_relative
                with closing(sqlite3.connect(db_path)) as connection:
                    values = [row[0] for row in connection.execute("SELECT text FROM entries")]
                expected_canary = canaries[manifest["task_id"]]
                self.assertTrue(any(expected_canary in value for value in values))
                self.assertFalse(any(other in value for value in values for other in canaries.values() if other != expected_canary))

    def test_context_sweep_is_local_and_labels_fact_coverage_as_proxy(self):
        with tempfile.TemporaryDirectory() as temp:
            out = run_sweep(Path(temp) / "context-batch", record_iteration=False)
            data = json.loads((out / "context_sweep.json").read_text(encoding="utf-8"))
            with (out / "context_sweep.csv").open(newline="", encoding="utf-8") as stream:
                rows = list(csv.DictReader(stream))
            self.assertEqual(data["live_model_calls"], 0)
            self.assertIsNone(data["empirical_task_quality"])
            self.assertEqual(len(rows), 3 * len(POLICIES))
            self.assertTrue(all(item["measurement_kind"] == "direct_pattern_coverage_proxy_not_agent_task_quality" for item in data["results"]))
            tiny_budget_rows = [row for row in rows if row["context_budget_tokens"] == "50"]
            self.assertEqual(len(tiny_budget_rows), 3)
            self.assertTrue(all(int(row["budget_overrun_tokens"]) > 0 for row in tiny_budget_rows))
            notebook_rows = [row for row in rows if row["policy"] == "notebook_fixed_1400"]
            self.assertTrue(all(int(row["fact_bearing_text_tokens_estimated"]) > 0 for row in notebook_rows))
            note_rows = [row for row in rows if row["policy"] == "repo_note_full"]
            self.assertTrue(all(float(row["fact_coverage_rate"]) == 1.0 for row in note_rows))
            self.assertTrue((out / "charts" / "critical_fact_coverage.svg").is_file())
            ET.parse(out / "charts" / "context_tokens.svg")


if __name__ == "__main__":
    unittest.main()
