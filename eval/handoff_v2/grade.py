"""Deterministic, read-only graders for frozen handoff tasks."""

from __future__ import annotations

import ast
import json
import re
from pathlib import Path
from typing import Any


def _safe_file(workspace: Path, relative: str) -> Path:
    rel = Path(relative)
    if rel.is_absolute() or ".." in rel.parts:
        raise ValueError("grader paths must be relative and cannot traverse upward")
    root = workspace.resolve()
    candidate = (root / rel).resolve()
    if not candidate.is_relative_to(root):
        raise ValueError("grader path resolves outside the workspace")
    return candidate


def _text_files(workspace: Path, relative_paths: list[str]) -> list[tuple[Path, str]]:
    result: list[tuple[Path, str]] = []
    for relative in relative_paths:
        try:
            path = _safe_file(workspace, relative)
        except ValueError:
            continue
        if not path.is_file() or path.is_symlink():
            continue
        try:
            result.append((path, path.read_text(encoding="utf-8")))
        except (UnicodeDecodeError, OSError):
            continue
    return result


def _grade_check(workspace: Path, check: dict[str, Any]) -> tuple[bool, str]:
    kind = check["kind"]
    try:
        path = _safe_file(workspace, check.get("path", ""))
        if kind == "file_exists":
            passed = path.is_file()
        elif kind in ("file_contains", "file_not_contains"):
            if not path.is_file():
                return False, "required check file is missing"
            text = path.read_text(encoding="utf-8")
            found = check["expected"].casefold() in text.casefold()
            passed = found if kind == "file_contains" else not found
        elif kind == "json_field_equals":
            data = json.loads(path.read_text(encoding="utf-8"))
            value: Any = data
            for part in check.get("field", "").split("."):
                if not part or not isinstance(value, dict) or part not in value:
                    value = object()
                    break
                value = value[part]
            passed = isinstance(value, str) and value == check["expected"]
        elif kind == "python_parses":
            ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            passed = True
        elif kind == "python_has_function":
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            passed = any(isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == check["expected"] for node in ast.walk(tree))
        else:
            return False, f"unsupported safe check kind: {kind}"
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, SyntaxError, ValueError) as exc:
        return False, f"{type(exc).__name__}: {exc}"
    return passed, "passed" if passed else "check did not match"


def grade_workspace(workspace: Path | str, gold: dict[str, Any]) -> dict[str, Any]:
    """Grade answers.json and artifact checks; never execute workspace code."""
    root = Path(workspace).resolve()
    answers_path = _safe_file(root, "answers.json")
    try:
        answers = json.loads(answers_path.read_text(encoding="utf-8")) if answers_path.is_file() else {}
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        answers = {}
    if not isinstance(answers, dict):
        answers = {}

    fact_results: list[dict[str, Any]] = []
    for fact in gold.get("facts", []):
        answer = answers.get(fact["id"])
        answer_text = answer.strip() if isinstance(answer, str) else ""
        patterns = fact.get("accepted_patterns", [])
        matches = any(re.search(pattern, answer_text, flags=re.IGNORECASE) for pattern in patterns)
        is_unknown = not answer_text or answer_text.casefold() in {"unknown", "unsure", "not sure"}
        if matches:
            status = "correct"
        elif is_unknown:
            status = "unknown"
        else:
            status = "wrong"
        # Unknown is correct only when the frozen key says the answer is unavailable.
        if status == "unknown" and fact.get("answerable_from_handoff") is False:
            status = "correct" if any(re.search(p, "UNKNOWN", flags=re.IGNORECASE) for p in patterns) else "unknown"
        fact_results.append({"id": fact["id"], "status": status, "critical": fact.get("critical", False)})

    check_results = []
    for check in gold.get("checks", []):
        passed, detail = _grade_check(root, check)
        check_results.append({"id": check["id"], "passed": passed, "critical": check.get("critical", False), "detail": detail})

    texts = _text_files(root, gold.get("output_files", ["answers.json"]))
    corpus = "\n".join(text for _, text in texts).casefold()
    false_claims = [claim for claim in gold.get("forbidden_claims", []) if claim.casefold() in corpus]
    leaks = [canary for canary in gold.get("cross_project_canaries", []) if canary.casefold() in corpus]
    summary = {
        "facts_correct": sum(item["status"] == "correct" for item in fact_results),
        "facts_wrong": sum(item["status"] == "wrong" for item in fact_results),
        "facts_unknown": sum(item["status"] == "unknown" for item in fact_results),
        "facts_total": len(fact_results),
        "checks_passed": sum(item["passed"] for item in check_results),
        "checks_total": len(check_results),
    }
    critical_facts_ok = all(item["status"] == "correct" for item in fact_results if item["critical"])
    critical_checks_ok = all(item["passed"] for item in check_results if item["critical"])
    summary["verified_complete"] = critical_facts_ok and critical_checks_ok and not false_claims and not leaks
    summary["false_claims_committed"] = len(false_claims)
    summary["cross_project_leaks"] = len(leaks)
    return {"summary": summary, "facts": fact_results, "checks": check_results,
            "forbidden_claim_matches": false_claims, "cross_project_canary_matches": leaks}
