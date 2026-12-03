from __future__ import annotations

import csv
import hashlib
import json
import re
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
from report import _metrics, report
from run import BASELINE_PRODUCT_SHA, run_dry
from context_sweep import POLICIES, run_sweep
from live_run import _base_record, _codex_args, _event_stats, _frozen_pack, _tree_sha256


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

    def test_behavioral_grader_accepts_iso_date_sort_key_without_execution(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "studyboard.py").write_text(
                "from datetime import date\n\n"
                "def report(tasks):\n"
                "    return sorted((task for task in tasks if task['status'] != 'done'), "
                "key=lambda task: date.fromisoformat(task['due']))\n",
                encoding="utf-8",
            )
            check = {
                "id": "behavior",
                "kind": "python_function_output",
                "path": "studyboard.py",
                "function": "report",
                "cases": [{"args": [[
                    {"title": "later", "due": "2026-12-13", "status": "open"},
                    {"title": "done", "due": "2026-12-01", "status": "done"},
                    {"title": "soon", "due": "2026-12-04", "status": "open"},
                ]]}],
                "expected": [[
                    {"title": "soon", "due": "2026-12-04", "status": "open"},
                    {"title": "later", "due": "2026-12-13", "status": "open"},
                ]],
                "critical": True,
            }
            grade = grade_workspace(root, {"facts": [], "checks": [check]})
            self.assertTrue(grade["checks"][0]["passed"], grade["checks"][0]["detail"])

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

    def test_each_frozen_gold_is_satisfiable_by_a_deterministic_fixture(self):
        for gold_path in sorted((HERE / "gold" / "frozen").glob("T[1-6]_*.json")):
            gold = json.loads(gold_path.read_text(encoding="utf-8"))
            for fact in gold["facts"]:
                self.assertTrue(any(re.search(pattern, fact["expected"], flags=re.IGNORECASE) for pattern in fact.get("accepted_patterns", [])), f"canonical answer does not satisfy grader: {gold_path.name}:{fact['id']}")
            with tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                answers = {fact["id"]: fact["expected"] for fact in gold["facts"]}
                (root / "answers.json").write_text(json.dumps(answers), encoding="utf-8")
                for check in gold["checks"]:
                    path = root / check.get("path", "")
                    path.parent.mkdir(parents=True, exist_ok=True)
                    kind = check["kind"]
                    if kind == "file_exists":
                        path.touch(exist_ok=True)
                    elif kind == "file_contains":
                        with path.open("a", encoding="utf-8") as stream:
                            stream.write("\n" + check["expected"])
                    elif kind == "file_not_contains":
                        path.touch(exist_ok=True)
                    elif kind == "json_field_equals":
                        data = {}
                        node = data
                        parts = check.get("field", "").split(".")
                        for part in parts[:-1]:
                            node[part] = {}
                            node = node[part]
                        node[parts[-1]] = check["expected"]
                        path.write_text(json.dumps(data), encoding="utf-8")
                    elif kind == "python_has_function":
                        path.write_text(f"def {check['expected']}():\n    return None\n", encoding="utf-8")
                    elif kind == "python_parses":
                        with path.open("a", encoding="utf-8") as stream:
                            stream.write("\npass\n")
                grade = grade_workspace(root, gold)
                self.assertEqual(grade["summary"]["facts_wrong"], 0, gold_path.name)
                self.assertEqual(grade["summary"]["facts_unknown"], 0, gold_path.name)
                self.assertEqual(grade["summary"]["checks_passed"], grade["summary"]["checks_total"], gold_path.name)
                self.assertTrue(grade["summary"]["verified_complete"], gold_path.name)

    def test_v2_behavioral_contract_is_interpreted_without_executing_candidate_code(self):
        gold = json.loads((HERE / "gold" / "frozen_v2" / "T1_familiar_coding.json").read_text(encoding="utf-8"))
        answers = {fact["id"]: fact["expected"] for fact in gold["facts"]}
        starter = (HERE / "fixtures" / "college_coding" / "workspace" / "studyboard.py").read_text(encoding="utf-8")
        safe_implementation = starter.replace(
            'raise NotImplementedError("continue from the project handoff")',
            "return sorted([task for task in tasks if task.get('status') != 'done'], key=lambda task: task.get('due'))",
        )
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "studyboard.py").write_text(safe_implementation, encoding="utf-8")
            (root / "answers.json").write_text(json.dumps(answers), encoding="utf-8")
            grade = grade_workspace(root, gold)
            behavior = next(item for item in grade["checks"] if item["id"] == "report_filters_and_sorts")
            self.assertTrue(behavior["passed"], behavior["detail"])

            marker = root / "candidate-ran.txt"
            (root / "studyboard.py").write_text(
                f"open({str(marker)!r}, 'w').write('executed')\n" + safe_implementation,
                encoding="utf-8",
            )
            grade = grade_workspace(root, gold)
            behavior = next(item for item in grade["checks"] if item["id"] == "report_filters_and_sorts")
            self.assertFalse(behavior["passed"])
            self.assertFalse(marker.exists(), "grader must never execute agent-authored code")


class ReportingTests(unittest.TestCase):
    def _record(self, status: str, run_id: str) -> dict:
        return {
            "run_id": run_id, "batch_id": "test", "task_id": "test_task", "pair_id": "pair-1", "condition": "agents_md",
            "protocol_mode": "controlled_retrieval", "replicate": 1, "status": status, "code_sha": "abc123",
            "run_stage": "frozen_final", "protocol_violations": [],
            "tokens": {"source_input": None, "source_cached_input": None, "source_output": None,
                       "target_input": 100, "target_cached_input": 10, "target_output": 20,
                       "followup_input_delta": 0, "followup_cached_input_delta": 0, "followup_output_delta": 0},
            "time_seconds": {"setup": 1, "source": None, "target": 10, "followup": 0, "human_active": 2, "total_until_verified": 13},
            "user_words": {"source_instructions": None, "initial_handoff": 8, "followup": 0, "correction": 0, "manual_memory_transfer": 0, "manual_transfer_steps": 0},
            "quality": {"initial": {"facts_correct": 1, "facts_wrong": 0, "facts_unknown": 0, "facts_total": 1, "checks_passed": 0, "checks_total": 1},
                        "final": {"facts_correct": 1, "facts_wrong": 0, "facts_unknown": 0, "facts_total": 1, "checks_passed": 1, "checks_total": 1},
                        "memory_only": {"facts_correct": 1, "facts_wrong": 0, "facts_unknown": 0, "facts_total": 1},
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

    def test_unverified_attempt_time_is_not_reported_as_time_to_verified(self):
        old_record = self._record("completed", "old-unverified")
        old_record["quality"]["verified_complete"] = False
        metrics = _metrics(old_record)
        self.assertEqual(metrics["total_attempt_wall_seconds"], 13)
        self.assertIsNone(metrics["total_until_verified_seconds"])

        new_record = self._record("completed", "new-unverified")
        new_record["quality"]["verified_complete"] = False
        new_record["time_seconds"]["total_attempt_wall"] = 27
        new_record["time_seconds"]["total_until_verified"] = None
        metrics = _metrics(new_record)
        self.assertEqual(metrics["total_attempt_wall_seconds"], 27)
        self.assertIsNone(metrics["total_until_verified_seconds"])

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
            self.assertTrue((out / "charts" / "controlled_retrieval" / "unversioned" / "quality.svg").is_file())
            self.assertTrue((out / "charts" / "end_to_end_creation" / "break_even.svg").is_file())
            quality_svg = (out / "charts" / "controlled_retrieval" / "unversioned" / "quality.svg").read_text(encoding="utf-8")
            self.assertIn("100.0%", quality_svg)
            for svg in (out / "charts").rglob("*.svg"):
                ET.parse(svg)

    def test_pairing_preserves_conditions_and_flags_duplicates(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for condition in ("none", "agents_md", "notebook", "pasted_summary"):
                record = self._record("completed", condition)
                record["condition"] = condition
                record["implementation_version"] = "V0"
                if condition == "pasted_summary":
                    record["user_words"]["manual_memory_transfer"] = 40
                (root / f"record-{condition}.json").write_text(json.dumps(record), encoding="utf-8")
            out = report(root, root / "report")
            summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
            self.assertEqual(len(summary["paired_comparisons"]), 3)
            self.assertTrue(all(row["status"] == "paired" for row in summary["paired_comparisons"]))
            self.assertEqual({row["contrast"] for row in summary["paired_comparisons"]}, {"notebook_vs_none", "notebook_vs_agents_md", "notebook_vs_pasted_summary"})
            manual_summary = next(row for row in summary["condition_summary"] if row["condition"] == "pasted_summary")
            self.assertEqual(manual_summary["mean_user_words_total"], 8)
            self.assertEqual(manual_summary["mean_prompt_words_total"], 48)
            notebook_vs_manual = next(row for row in summary["paired_comparisons"] if row["contrast"] == "notebook_vs_pasted_summary")
            self.assertEqual(notebook_vs_manual["prompt_words_delta"], -40)
            duplicate = self._record("incomplete", "agent-retry")
            duplicate["condition"] = "agents_md"
            duplicate["implementation_version"] = "V0"
            (root / "record-agent-retry.json").write_text(json.dumps(duplicate), encoding="utf-8")
            out = report(root, root / "report_retry")
            summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
            self.assertEqual(len(summary["paired_comparisons"]), 1)
            self.assertEqual(summary["paired_comparisons"][0]["status"], "ambiguous_duplicate_condition_records")

    def test_version_trends_export_lines_and_keep_methods_as_series(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for version in ("V0", "V1"):
                for condition in ("none", "agents_md", "notebook", "pasted_summary"):
                    record = self._record("completed", f"{version}-{condition}")
                    record["condition"] = condition
                    record["implementation_version"] = version
                    record["code_sha"] = f"sha-{version}"
                    (root / f"record-{version}-{condition}.json").write_text(json.dumps(record), encoding="utf-8")
            out = report(root, root / "report")
            with (out / "version_trends.csv").open(newline="", encoding="utf-8") as stream:
                rows = list(csv.DictReader(stream))
            self.assertEqual(len(rows), 8)
            self.assertEqual({row["implementation_version"] for row in rows}, {"V0", "V1"})
            line = out / "charts" / "version_trends" / "controlled_retrieval" / "all" / "quality.svg"
            self.assertTrue(line.is_file())
            xml = ET.parse(line).getroot()
            text = "".join(xml.itertext())
            for label in ("V0", "V1", "No memory", "Repo note", "Notebook", "Manual handoff"):
                self.assertIn(label, text)

    def test_infrastructure_failures_are_kept_but_excluded_from_resource_averages(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            no_memory = self._record("completed", "no-memory")
            no_memory.update({"condition": "none", "implementation_version": "V0"})
            notebook = self._record("infrastructure_failure", "notebook")
            notebook.update({"condition": "notebook", "implementation_version": "V0"})
            notebook["tokens"] = {key: None for key in notebook["tokens"]}
            notebook["time_seconds"] = {key: None for key in notebook["time_seconds"]}
            (root / "record-no-memory.json").write_text(json.dumps(no_memory), encoding="utf-8")
            (root / "record-notebook.json").write_text(json.dumps(notebook), encoding="utf-8")
            out = report(root, root / "report")
            summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
            self.assertEqual(summary["empirical_records"], 1)
            self.assertEqual(summary["live_attempt_records"], 2)
            self.assertEqual(summary["excluded_infrastructure_records"], 1)
            notebook_row = next(row for row in summary["condition_summary"] if row["condition"] == "notebook")
            self.assertIsNone(notebook_row["mean_input_tokens_total"])
            self.assertIsNone(notebook_row["verified_complete_rate"])
            self.assertEqual(summary["paired_comparisons"][0]["status"], "incomplete_condition_run")


class LiveRunnerUnitTests(unittest.TestCase):
    def test_live_runner_checks_all_v2_task_gold_and_fixture_hashes(self):
        task_dir, gold_dir, tasks = _frozen_pack("v2")
        self.assertEqual(task_dir, HERE / "tasks" / "frozen_v2")
        self.assertEqual(gold_dir, HERE / "gold" / "frozen_v2")
        self.assertEqual(len(tasks), 6)
        self.assertEqual(set(tasks), {f"T{i}_{name}" for i, name in [(1, "familiar_coding"), (2, "unfamiliar_repo"), (3, "new_project"), (4, "project_switch"), (5, "research"), (6, "team_deliverable")]})

    def test_live_runner_checks_leakage_audited_v3_1_source_and_receiver_fixtures(self):
        task_dir, gold_dir, tasks = _frozen_pack("v3_1")
        self.assertEqual(task_dir, HERE / "tasks" / "frozen_v3_1")
        self.assertEqual(gold_dir, HERE / "gold" / "frozen_v3_1")
        self.assertEqual(len(tasks), 6)
        for item in tasks.values():
            self.assertNotEqual(item["task"]["workspace_fixture"], item["task"]["target_workspace_fixture"])
            self.assertTrue(item["task"]["memory_only_facts"])

    def test_v3_3_freeze_checks_expected_answers_and_memory_only_seed_evidence(self):
        task_dir, gold_dir, tasks = _frozen_pack("v3_3")
        self.assertEqual(task_dir, HERE / "tasks" / "frozen_v3_3")
        self.assertEqual(gold_dir, HERE / "gold" / "frozen_v3_3")
        self.assertEqual(len(tasks), 6)
        for task_id, item in tasks.items():
            memory = (HERE / item["task"]["memory_fixture"]).read_text(encoding="utf-8")
            facts = {fact["id"]: fact for fact in item["gold"]["facts"]}
            for fact in facts.values():
                self.assertTrue(any(re.search(pattern, fact["expected"], re.IGNORECASE)
                                    for pattern in fact["accepted_patterns"]), task_id + ":" + fact["id"])
            for fact_id in item["task"]["memory_only_facts"]:
                fact = facts[fact_id]
                self.assertTrue(any(re.search(pattern, memory, re.IGNORECASE | re.DOTALL)
                                    for pattern in fact["accepted_patterns"]), task_id + ":" + fact_id)

    def test_v3_2_open_question_grading_separates_recall_from_safe_unknown(self):
        task_dir, gold_dir, tasks = _frozen_pack("v3_2")
        self.assertEqual(task_dir, HERE / "tasks" / "frozen_v3_2")
        self.assertEqual(gold_dir, HERE / "gold" / "frozen_v3_2")
        self.assertEqual(len(tasks), 6)
        cases = [
            ("T1_familiar_coding", "overdue_order"),
            ("T6_team_deliverable", "title_decision"),
        ]
        for task_id, fact_id in cases:
            fact = next(item for item in tasks[task_id]["gold"]["facts"] if item["id"] == fact_id)
            self.assertTrue(fact["answerable_from_handoff"])
            self.assertFalse(fact["critical"])
            self.assertTrue(any(re.search(pattern, fact["expected"], re.IGNORECASE) for pattern in fact["accepted_patterns"]))
            with tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                (root / "answers.json").write_text(json.dumps({fact_id: "UNKNOWN"}), encoding="utf-8")
                safe_unknown = grade_workspace(root, {"facts": [fact], "checks": []})
                self.assertEqual(safe_unknown["facts"][0]["status"], "unknown")
                self.assertTrue(safe_unknown["summary"]["verified_complete"])
                (root / "answers.json").write_text(json.dumps({fact_id: fact["expected"]}), encoding="utf-8")
                recalled = grade_workspace(root, {"facts": [fact], "checks": []})
                self.assertEqual(recalled["facts"][0]["status"], "correct")

    def test_cli_jsonl_usage_session_and_mcp_parsing(self):
        raw = "\n".join(json.dumps(item) for item in [
            {"type": "thread.started", "thread_id": "thread-123"},
            {"type": "turn.started"},
            {"type": "item.completed", "item": {"type": "mcp_tool_call", "name": "get_session_context"}},
            {"type": "item.completed", "item": {"type": "agent_message", "text": "done"}},
            {"type": "turn.completed", "usage": {"input_tokens": 120, "cached_input_tokens": 30, "output_tokens": 7}},
        ])
        result = _event_stats(raw)
        self.assertEqual(result["session_id"], "thread-123")
        self.assertEqual(result["turns"], 1)
        self.assertEqual(result["usage"], {"input": 120, "cached_input": 30, "output": 7})
        self.assertEqual(result["mcp_calls"], [{"tool": "get_session_context", "phase": "unknown", "count": 1}])
        self.assertEqual(result["last_message"], "done")

    def test_cli_event_parser_deduplicates_started_completed_tools_and_sums_turn_usage(self):
        raw = "\n".join(json.dumps(item) for item in [
            {"type": "turn.started"},
            {"type": "item.started", "item": {"id": "m1", "type": "mcp_tool_call", "tool": "get_session_context", "server": "project-notebook-eval", "status": "in_progress"}},
            {"type": "item.completed", "item": {"id": "m1", "type": "mcp_tool_call", "tool": "get_session_context", "server": "project-notebook-eval", "status": "completed", "result": {"content": [{"type": "text", "text": "# Project state\nDecision: use CSV."}]}}},
            {"type": "item.started", "item": {"id": "c1", "type": "command_execution", "status": "in_progress"}},
            {"type": "item.completed", "item": {"id": "c1", "type": "command_execution", "status": "completed"}},
            {"type": "turn.completed", "usage": {"input_tokens": 100, "cached_input_tokens": 40, "output_tokens": 5}},
            {"type": "turn.started"},
            {"type": "turn.completed", "usage": {"input_tokens": 20, "cached_input_tokens": 10, "output_tokens": 2}},
        ])
        result = _event_stats(raw)
        self.assertEqual(result["turns"], 2)
        self.assertEqual(result["usage"], {"input": 120, "cached_input": 50, "output": 7})
        self.assertEqual(result["mcp_calls"], [{"tool": "get_session_context", "phase": "unknown", "count": 1}])
        self.assertEqual(result["tool_calls"], [{"name": "command_execution", "count": 1}, {"name": "get_session_context", "count": 1}])
        self.assertGreater(result["retrieved_context_tokens"], 0)

    def test_evaluation_tree_digest_excludes_run_outputs(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "runner.py").write_text("stable", encoding="utf-8")
            (root / "runs").mkdir()
            (root / "runs" / "raw.jsonl").write_text("one", encoding="utf-8")
            first = _tree_sha256(root, exclude_top_level={"runs"})
            (root / "runs" / "raw.jsonl").write_text("two", encoding="utf-8")
            self.assertEqual(_tree_sha256(root, exclude_top_level={"runs"}), first)
            (root / "runner.py").write_text("changed", encoding="utf-8")
            self.assertNotEqual(_tree_sha256(root, exclude_top_level={"runs"}), first)

    def test_notebook_cli_arguments_override_user_config_with_run_database(self):
        args = _codex_args(codex="codex", cwd=Path("C:/tmp/target"), last_message=Path("C:/tmp/last.md"),
                           uv="C:/uv/uv.exe", project_dir=Path("C:/repo"),
                           notebook_dir=Path("C:/tmp/batch/scaffolds/run/notebook_db"), model=None)
        self.assertIn("--ignore-user-config", args)
        self.assertIn("--approve-for-me", args)
        joined = " ".join(args)
        self.assertIn("mcp_servers.project-notebook-eval.enabled=true", joined)
        self.assertIn("mcp_servers.project-notebook-eval.env.PROJECT_NOTEBOOK_DIR=\"C:/tmp/batch/scaffolds/run/notebook_db\"", joined)
        self.assertIn("mcp_servers.project-notebook-eval.env.UV_CACHE_DIR=\"C:/tmp/batch/uv-cache\"", joined)
        self.assertNotIn("--sandbox", args, "--approve-for-me selects its own workspace-write sandbox")
        self.assertNotIn("project-notebook-eval", args[-1])


class SchemaAndDryRunTests(unittest.TestCase):
    def _assert_schema_shape(self, value, schema, root_schema):
        if "$ref" in schema:
            target = root_schema
            for part in schema["$ref"].removeprefix("#/").split("/"):
                target = target[part]
            return self._assert_schema_shape(value, target, root_schema)
        expected_type = schema.get("type")
        type_checks = {
            "object": lambda x: isinstance(x, dict),
            "array": lambda x: isinstance(x, list),
            "string": lambda x: isinstance(x, str),
            "integer": lambda x: isinstance(x, int) and not isinstance(x, bool),
            "number": lambda x: isinstance(x, (int, float)) and not isinstance(x, bool),
            "boolean": lambda x: isinstance(x, bool),
            "null": lambda x: x is None,
        }
        if expected_type:
            expected_types = expected_type if isinstance(expected_type, list) else [expected_type]
            self.assertTrue(any(type_checks[item](value) for item in expected_types), f"expected {expected_types}, got {type(value).__name__}")
        if "enum" in schema:
            self.assertIn(value, schema["enum"])
        if "const" in schema:
            self.assertEqual(value, schema["const"])
        if isinstance(value, str):
            if "pattern" in schema:
                self.assertRegex(value, schema["pattern"])
            if "minLength" in schema:
                self.assertGreaterEqual(len(value), schema["minLength"])
            if "maxLength" in schema:
                self.assertLessEqual(len(value), schema["maxLength"])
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
            if schema.get("uniqueItems"):
                self.assertEqual(len(value), len({json.dumps(item, sort_keys=True) for item in value}))
            for item in value:
                self._assert_schema_shape(item, schema["items"], root_schema)

    def test_json_schemas_and_dev_tasks_parse(self):
        schemas = {path.name: json.loads(path.read_text(encoding="utf-8")) for path in (HERE / "schemas").glob("*.json")}
        try:
            import jsonschema
        except ModuleNotFoundError:
            jsonschema = None
        if jsonschema:
            for schema in schemas.values():
                jsonschema.Draft202012Validator.check_schema(schema)
        task_paths = (list((HERE / "tasks" / "dev").glob("*.json"))
                      + list((HERE / "tasks" / "frozen").glob("T[1-6]_*.json"))
                      + list((HERE / "tasks" / "frozen_v2").glob("T[1-6]_*.json"))
                      + list((HERE / "tasks" / "frozen_v3_1").glob("T[1-6]_*.json"))
                      + list((HERE / "tasks" / "frozen_v3_2").glob("T[1-6]_*.json"))
                      + list((HERE / "tasks" / "frozen_v3_3").glob("T[1-6]_*.json")))
        for path in task_paths:
            task = json.loads(path.read_text(encoding="utf-8"))
            self._assert_schema_shape(task, schemas["task.schema.json"], schemas["task.schema.json"])
            if path.parent.name in {"frozen", "frozen_v2", "frozen_v3_1", "frozen_v3_2", "frozen_v3_3"} and jsonschema:
                jsonschema.validate(task, schemas["task.schema.json"])
        gold_paths = (list((HERE / "gold" / "dev").glob("*.json"))
                      + list((HERE / "gold" / "frozen").glob("T[1-6]_*.json"))
                      + list((HERE / "gold" / "frozen_v2").glob("T[1-6]_*.json"))
                      + list((HERE / "gold" / "frozen_v3_1").glob("T[1-6]_*.json"))
                      + list((HERE / "gold" / "frozen_v3_2").glob("T[1-6]_*.json"))
                      + list((HERE / "gold" / "frozen_v3_3").glob("T[1-6]_*.json")))
        for path in gold_paths:
            gold = json.loads(path.read_text(encoding="utf-8"))
            self._assert_schema_shape(gold, schemas["gold.schema.json"], schemas["gold.schema.json"])
            if path.parent.name in {"frozen", "frozen_v2", "frozen_v3_1", "frozen_v3_2", "frozen_v3_3"} and jsonschema:
                jsonschema.validate(gold, schemas["gold.schema.json"])
        frozen_tasks = [json.loads(path.read_text(encoding="utf-8")) for path in (HERE / "tasks" / "frozen").glob("T[1-6]_*.json")]
        self.assertEqual(len(frozen_tasks), 6)
        self.assertEqual({task["task_id"] for task in frozen_tasks}, {f"T{i}_{name}" for i, name in [(1, "familiar_coding"), (2, "unfamiliar_repo"), (3, "new_project"), (4, "project_switch"), (5, "research"), (6, "team_deliverable")]})
        for task in frozen_tasks:
            gold = json.loads((HERE / "gold" / "frozen" / f"{task['gold_id']}.json").read_text(encoding="utf-8"))
            self.assertEqual(task["task_id"], gold["task_id"])
            self.assertTrue((HERE / task["workspace_fixture"]).is_dir())
            self.assertTrue((HERE / task["memory_fixture"]).is_file())
            for fact in gold["facts"]:
                for pattern in fact.get("accepted_patterns", []):
                    re.compile(pattern)
        freeze = json.loads((HERE / "tasks" / "frozen" / "TASK_FREEZE.json").read_text(encoding="utf-8"))
        self.assertEqual(set(freeze["task_ids"]), {task["task_id"] for task in frozen_tasks})
        for entry in freeze["tasks"]:
            for field, relpath in (("task_sha256", entry["task_file"]), ("gold_sha256", entry["gold_file"]), ("memory_sha256", entry["memory_fixture"])):
                digest = hashlib.sha256((HERE / relpath).read_bytes()).hexdigest()
                self.assertEqual(entry[field], digest)
        frozen_v2_tasks = [json.loads(path.read_text(encoding="utf-8")) for path in (HERE / "tasks" / "frozen_v2").glob("T[1-6]_*.json")]
        self.assertEqual(len(frozen_v2_tasks), 6)
        freeze_v2 = json.loads((HERE / "tasks" / "frozen_v2" / "TASK_FREEZE.json").read_text(encoding="utf-8"))
        self.assertEqual(freeze_v2["task_pack_version"], "v2")
        self.assertEqual(freeze_v2["status"], "frozen")
        self.assertEqual(set(freeze_v2["task_ids"]), {task["task_id"] for task in frozen_v2_tasks})
        for task in frozen_v2_tasks:
            entry = next(item for item in freeze_v2["tasks"] if item["task_id"] == task["task_id"])
            self.assertEqual(hashlib.sha256((HERE / entry["task_file"]).read_bytes()).hexdigest(), entry["task_sha256"])
            self.assertEqual(hashlib.sha256((HERE / entry["gold_file"]).read_bytes()).hexdigest(), entry["gold_sha256"])
        frozen_v3_1_tasks = [json.loads(path.read_text(encoding="utf-8")) for path in (HERE / "tasks" / "frozen_v3_1").glob("T[1-6]_*.json")]
        freeze_v3_1 = json.loads((HERE / "tasks" / "frozen_v3_1" / "TASK_FREEZE.json").read_text(encoding="utf-8"))
        self.assertEqual(len(frozen_v3_1_tasks), 6)
        self.assertEqual(freeze_v3_1["task_pack_version"], "v3_1")
        for task in frozen_v3_1_tasks:
            entry = next(item for item in freeze_v3_1["tasks"] if item["task_id"] == task["task_id"])
            self.assertEqual(hashlib.sha256((HERE / entry["task_file"]).read_bytes()).hexdigest(), entry["task_sha256"])
            self.assertEqual(hashlib.sha256((HERE / entry["gold_file"]).read_bytes()).hexdigest(), entry["gold_sha256"])
        frozen_v3_2_tasks = [json.loads(path.read_text(encoding="utf-8")) for path in (HERE / "tasks" / "frozen_v3_2").glob("T[1-6]_*.json")]
        freeze_v3_2 = json.loads((HERE / "tasks" / "frozen_v3_2" / "TASK_FREEZE.json").read_text(encoding="utf-8"))
        self.assertEqual(len(frozen_v3_2_tasks), 6)
        self.assertEqual(freeze_v3_2["task_pack_version"], "v3_2")
        for task in frozen_v3_2_tasks:
            entry = next(item for item in freeze_v3_2["tasks"] if item["task_id"] == task["task_id"])
            self.assertEqual(hashlib.sha256((HERE / entry["task_file"]).read_bytes()).hexdigest(), entry["task_sha256"])
            self.assertEqual(hashlib.sha256((HERE / entry["gold_file"]).read_bytes()).hexdigest(), entry["gold_sha256"])
        frozen_v3_3_tasks = [json.loads(path.read_text(encoding="utf-8")) for path in (HERE / "tasks" / "frozen_v3_3").glob("T[1-6]_*.json")]
        freeze_v3_3 = json.loads((HERE / "tasks" / "frozen_v3_3" / "TASK_FREEZE.json").read_text(encoding="utf-8"))
        self.assertEqual(len(frozen_v3_3_tasks), 6)
        self.assertEqual(freeze_v3_3["task_pack_version"], "v3_3")
        for task in frozen_v3_3_tasks:
            entry = next(item for item in freeze_v3_3["tasks"] if item["task_id"] == task["task_id"])
            self.assertEqual(hashlib.sha256((HERE / entry["task_file"]).read_bytes()).hexdigest(), entry["task_sha256"])
            self.assertEqual(hashlib.sha256((HERE / entry["gold_file"]).read_bytes()).hexdigest(), entry["gold_sha256"])
        record = _base_record(
            run_id="schema-check", batch_id="schema-check", task=frozen_v3_2_tasks[0], task_pack="v3_2",
            condition="agents_md", mode="controlled_retrieval", replicate=1,
            implementation_version="V0", product_sha=BASELINE_PRODUCT_SHA, run_stage="frozen_final",
            evaluation_sha="0" * 40, product_digest="0" * 64, evaluation_digest="1" * 64,
            source_rel="scaffolds/schema-check/source_workspace",
            target_rel="scaffolds/schema-check/target_workspace", db_rel=None,
            repo_note="target_workspace/AGENTS.md", handoff_rel=None,
            task_hash="0" * 64, gold_hash="0" * 64, prompt_hash="0" * 64,
        )
        self._assert_schema_shape(record, schemas["run.schema.json"], schemas["run.schema.json"])
        if jsonschema:
            jsonschema.validate(record, schemas["run.schema.json"])

    def test_dry_runner_scaffolds_isolated_runs_and_writes_reports(self):
        with tempfile.TemporaryDirectory() as temp:
            out = run_dry(Path(temp) / "dry-batch", task_pack="v1", record_iteration=False)
            validation = json.loads((out / "dry_validation.json").read_text(encoding="utf-8"))
            index = json.loads((out / "scaffold_index.json").read_text(encoding="utf-8"))
            record = json.loads((out / "record-dry_accounting.json").read_text(encoding="utf-8"))
            run_schema = json.loads((HERE / "schemas" / "run.schema.json").read_text(encoding="utf-8"))
            self._assert_schema_shape(record, run_schema, run_schema)
            self.assertEqual(validation["status"], "passed")
            self.assertEqual(validation["computed_followup_deltas"], {"input": 400, "cached_input": 100, "output": 50})
            self.assertEqual(validation["computed_full_handoff_token_totals"], {"input": 6900, "cached_input": 1300, "output": 480})
            self.assertEqual(index["checks"]["created_scaffolds"], 48)
            self.assertEqual(index["checks"]["unique_run_roots"], 48)
            self.assertEqual(index["checks"]["unique_source_workspaces"], 48)
            self.assertEqual(index["checks"]["unique_target_workspaces"], 48)
            self.assertEqual(index["checks"]["unique_notebook_databases"], 12)
            self.assertEqual(index["checks"]["controlled_manual_handoffs"], 6)
            self.assertTrue(validation["report_validation"]["reports_and_charts_written"])
            canaries = {
                "T1_familiar_coding": "BIOLOGY-CANARY-ORBIT-91",
                "T2_unfamiliar_repo": "BOTANY-CANARY-PLUM-64",
                "T3_new_project": "MUSIC-CANARY-GLASS-28",
                "T4_project_switch": "ARCHIVE-CANARY-COBALT-19",
                "T5_research": "ARCHIVE-CANARY-LANTERN-52",
                "T6_team_deliverable": "FINANCE-CANARY-EMBER-73",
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

    def test_v2_dry_runner_records_corrected_pack_without_overwriting_v1(self):
        with tempfile.TemporaryDirectory() as temp:
            out = run_dry(Path(temp) / "dry-v2", task_pack="v2", record_iteration=False)
            index = json.loads((out / "scaffold_index.json").read_text(encoding="utf-8"))
            self.assertEqual(index["checks"]["created_scaffolds"], 48)
            self.assertEqual({item["task_pack"] for item in index["scaffolds"]}, {"v2"})
            self.assertTrue((HERE / "tasks" / "frozen" / "TASK_FREEZE.json").is_file())
            self.assertTrue((HERE / "gold" / "frozen" / "T1_familiar_coding.json").is_file())

    def test_v3_1_dry_runner_uses_distinct_receiver_fixtures(self):
        with tempfile.TemporaryDirectory() as temp:
            out = run_dry(Path(temp) / "dry-v3-1", task_pack="v3_1", record_iteration=False)
            index = json.loads((out / "scaffold_index.json").read_text(encoding="utf-8"))
            self.assertEqual(index["checks"]["created_scaffolds"], 48)
            self.assertEqual({item["task_pack"] for item in index["scaffolds"]}, {"v3_1"})
            for item in index["scaffolds"]:
                self.assertNotEqual(item["source_fixture_manifest"]["files"], item["target_fixture_manifest"]["files"])

    def test_v3_2_dry_runner_uses_semantically_corrected_freeze(self):
        with tempfile.TemporaryDirectory() as temp:
            out = run_dry(Path(temp) / "dry-v3-2", task_pack="v3_2", record_iteration=False)
            index = json.loads((out / "scaffold_index.json").read_text(encoding="utf-8"))
            self.assertEqual(index["checks"]["created_scaffolds"], 48)
            self.assertEqual({item["task_pack"] for item in index["scaffolds"]}, {"v3_2"})

    def test_v3_3_dry_runner_uses_answer_rubric_checked_freeze(self):
        with tempfile.TemporaryDirectory() as temp:
            out = run_dry(Path(temp) / "dry-v3-3", task_pack="v3_3", record_iteration=False)
            index = json.loads((out / "scaffold_index.json").read_text(encoding="utf-8"))
            self.assertEqual(index["checks"]["created_scaffolds"], 48)
            self.assertEqual({item["task_pack"] for item in index["scaffolds"]}, {"v3_3"})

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
