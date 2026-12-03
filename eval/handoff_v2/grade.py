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


def _python_function_output(workspace: Path, check: dict[str, Any]) -> tuple[bool, str]:
    """Interpret a small, explicitly supported Python contract without executing it.

    Agent-written source is untrusted input. This oracle recognizes a list
    comprehension that filters completed tasks and passes the result to sorted
    with the due-date key. It applies that recognized behavior to JSON test cases;
    it never imports, compiles, or executes candidate code. Other implementations
    are reported as unsupported rather than executed speculatively.
    """
    relative = check.get("path", "")
    path = _safe_file(workspace, relative)
    if not path.is_file() or path.is_symlink():
        return False, "required Python file is missing or is a symlink"
    source = path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(path))
    function_name = check["function"]
    functions = [node for node in tree.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == function_name]
    if len(functions) != 1 or isinstance(functions[0], ast.AsyncFunctionDef):
        return False, "expected exactly one synchronous function"
    try:
        function = functions[0]
        for top_level in tree.body:
            if top_level is function or isinstance(top_level, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if getattr(top_level, "decorator_list", []):
                    return False, "decorated functions are outside the behavioral check's supported subset"
                continue
            if isinstance(top_level, (ast.Import, ast.ImportFrom)):
                modules = ([alias.name.split(".")[0] for alias in top_level.names]
                           if isinstance(top_level, ast.Import)
                           else [str(top_level.module or "").split(".")[0]])
                if any(module not in {"csv", "datetime", "json", "math", "re", "typing"} for module in modules):
                    return False, "module imports outside the task's standard-library allowlist"
                continue
            if isinstance(top_level, ast.Expr) and isinstance(top_level.value, ast.Constant) and isinstance(top_level.value.value, str):
                continue
            if isinstance(top_level, ast.If):
                test = top_level.test
                is_main_guard = (isinstance(test, ast.Compare) and isinstance(test.left, ast.Name)
                                 and test.left.id == "__name__" and len(test.ops) == 1
                                 and isinstance(test.ops[0], ast.Eq) and len(test.comparators) == 1
                                 and isinstance(test.comparators[0], ast.Constant)
                                 and test.comparators[0].value == "__main__")
                if is_main_guard:
                    continue
            return False, "unsupported top-level statement in behavioral check"
        if function.decorator_list or function.args.vararg or function.args.kwarg or function.args.kwonlyargs or function.args.defaults or function.args.kw_defaults:
            return False, "unsupported function signature or decorator"
        body = [node for node in function.body
                if not (isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str))]
        if len(function.args.args) != 1 or len(body) != 1 or not isinstance(body[0], ast.Return):
            return False, "supported contract requires one argument and one return statement"
        parameter = function.args.args[0].arg
        returned = body[0].value
        if not isinstance(returned, ast.Call) or not isinstance(returned.func, ast.Name) or returned.func.id != "sorted":
            return False, "supported contract requires sorted(filtered_tasks, key=...)"
        if len(returned.args) != 1 or len(returned.keywords) != 1 or returned.keywords[0].arg != "key":
            return False, "unsupported sorted() arguments"
        filtered = returned.args[0]
        if not isinstance(filtered, (ast.ListComp, ast.GeneratorExp)) or len(filtered.generators) != 1:
            return False, "supported contract requires one filtered task comprehension"
        generator = filtered.generators[0]
        if generator.is_async or not isinstance(generator.target, ast.Name):
            return False, "unsupported comprehension target"
        item_name = generator.target.id
        if not isinstance(generator.iter, ast.Name) or generator.iter.id != parameter or len(generator.ifs) != 1:
            return False, "comprehension must iterate the function argument with one status filter"
        criterion = generator.ifs[0]
        if not isinstance(criterion, ast.Compare) or len(criterion.ops) != 1 or not isinstance(criterion.ops[0], ast.NotEq):
            return False, "status filter must exclude status == 'done'"
        status_expr, done_expr = criterion.left, criterion.comparators[0]

        def field_expr(node: ast.AST, field: str) -> str | None:
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                valid = (isinstance(node.func.value, ast.Name) and node.func.value.id == item_name
                         and node.func.attr == "get" and len(node.args) == 1 and not node.keywords
                         and isinstance(node.args[0], ast.Constant) and node.args[0].value == field)
                return "get" if valid else None
            valid = (isinstance(node, ast.Subscript) and isinstance(node.value, ast.Name)
                     and node.value.id == item_name and isinstance(node.slice, ast.Constant)
                     and node.slice.value == field)
            return "subscript" if valid else None

        imported_date_names = {
            alias.asname or alias.name
            for node in tree.body
            if isinstance(node, ast.ImportFrom) and node.module == "datetime"
            for alias in node.names
            if alias.name == "date"
        }

        def due_field_expr(node: ast.AST) -> str | None:
            direct = field_expr(node, "due")
            if direct:
                return direct
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                    and node.func.attr == "fromisoformat" and isinstance(node.func.value, ast.Name)
                    and node.func.value.id in imported_date_names and len(node.args) == 1 and not node.keywords):
                return field_expr(node.args[0], "due")
            return None

        status_access = field_expr(status_expr, "status")
        if not status_access or not isinstance(done_expr, ast.Constant) or done_expr.value != "done":
            return False, "status filter must keep each task whose status is not 'done'"
        key = returned.keywords[0].value
        if not isinstance(key, ast.Lambda) or len(key.args.args) != 1 or key.args.args[0].arg != item_name or key.args.defaults:
            return False, "sort key must be a one-argument lambda over the filtered task"
        due_access = due_field_expr(key.body)
        if not due_access:
            return False, "sort key must use the task due date"

        actual = []
        for case in check.get("cases", []):
            args = case.get("args", [])
            if len(args) != 1 or case.get("kwargs"):
                return False, "behavioral cases must pass one positional list of task dictionaries"
            tasks = args[0]
            if not isinstance(tasks, list) or any(not isinstance(task, dict) for task in tasks):
                return False, "behavioral case tasks must be JSON objects"
            def field_value(task: dict[str, Any], field: str, access: str) -> Any:
                if access == "get":
                    return task.get(field)
                return task[field]

            active = [task for task in tasks if field_value(task, "status", status_access) != "done"]
            actual.append(sorted(active, key=lambda task: field_value(task, "due", due_access)))
        passed = actual == check["expected"]
        return passed, "passed" if passed else f"behavioral output differed: {json.dumps(actual, ensure_ascii=False)[:500]}"
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, SyntaxError, TypeError, ValueError) as exc:
        return False, f"{type(exc).__name__}: {exc}"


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
        elif kind == "python_function_output":
            return _python_function_output(workspace, check)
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
