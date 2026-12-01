"""Eval runner. See PROTOCOL.md.

  uv run python eval/run.py handoff RUN      one run of A, B and C
  uv run python eval/run.py workflow RUN     one on/off pair (tool by run number)
  uv run python eval/run.py report           build results.md from eval/runs
Set EVAL_DRY=1 to use stub CLIs that cost nothing (results go to the temp folder).
Side effect of real runs: Codex adds a trust entry for each work folder to ~/.codex/config.toml and keeps its
session logs in ~/.codex/sessions. Remove the trust entries afterwards.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).parent.resolve()
REPO = HERE.parent
sys.path.insert(0, str(HERE))
from notebook.store import Notebook  # noqa: E402
from notebook.workflows import Workflows  # noqa: E402

DRY = os.environ.get("EVAL_DRY") == "1"
WORK = Path(os.environ.get("EVAL_WORK") or tempfile.mkdtemp(prefix="nbeval-"))
OUT = (WORK / "out") if DRY else HERE / "runs"
LEDGER = (WORK / "ledger.jsonl") if DRY else HERE / "ledger.jsonl"
CAP = 30
CLAUDE_MODEL, CODEX_MODEL = "claude-sonnet-5-5", "gpt-6-sol"
CLAUDE = str(HERE / "stubs" / "claude") if DRY else shutil.which("claude")
CODEX = str(HERE / "stubs" / "codex") if DRY else shutil.which("codex")
UV = shutil.which("uv")
OUT.mkdir(parents=True, exist_ok=True)


def spend(tag: str) -> None:
    n = len(LEDGER.read_text().splitlines()) if LEDGER.exists() else 0
    if n >= CAP:
        raise SystemExit(f"cap reached: {n} model invocations. Not running {tag}.")
    with LEDGER.open("a") as fh:
        fh.write(json.dumps({"n": n + 1, "tag": tag, "at": datetime.now().astimezone().isoformat(timespec="seconds")}) + "\n")


def mcp_cmd(data: Path):
    return {"command": UV, "args": ["run", "--quiet", "--directory", str(REPO), "notebook-mcp"],
            "env": {"PROJECT_NOTEBOOK_DIR": str(data)}}


def execute(tag, cmd, cwd, timeout=600):
    spend(tag)
    start = time.time()
    try:
        p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout, stdin=subprocess.DEVNULL)
        out, err, code = p.stdout, p.stderr, p.returncode
    except subprocess.TimeoutExpired as exc:
        out = exc.stdout.decode() if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        err, code = "timeout", -1
    secs = round(time.time() - start, 1)
    (OUT / f"{tag}.jsonl").write_text(scrub(out))
    if err.strip():
        (OUT / f"{tag}.stderr.txt").write_text(scrub(err)[-4000:])
    return out, code, secs


def scrub(text: str) -> str:
    """Drop the account details and machine paths a raw stream carries. Nothing the model said is changed."""
    keep = []
    for line in text.splitlines():
        try:
            d = json.loads(line)
        except ValueError:
            keep.append(line)
            continue
        if d.get("type") == "system" and d.get("subtype") == "init":
            d = {k: d.get(k) for k in ("type", "subtype", "model", "mcp_servers", "claude_code_version", "permissionMode")}
        if d.get("type") in ("rate_limit_event",):
            continue
        keep.append(json.dumps(d, ensure_ascii=False))
    text = "\n".join(keep) + "\n"
    text = re.sub(re.escape(str(WORK.resolve())) + r"|" + re.escape(str(WORK)), "<WORK>", text)
    return text.replace(str(Path.home()), "~")


def claude(tag, prompt, cwd, data: Path | None):
    cmd = [CLAUDE, "-p", prompt, "--model", CLAUDE_MODEL, "--strict-mcp-config", "--setting-sources", "project",
           "--no-session-persistence", "--output-format", "stream-json", "--verbose", "--permission-mode", "acceptEdits",
           "--allowedTools", "Bash(git *) Bash(python3 *) Bash(ls *) Bash(cat *) Bash(mkdir *) Edit Write Read Glob Grep ToolSearch mcp__project-notebook__*"]
    if data:
        cfg = WORK / f"{tag}.mcp.json"
        cfg.write_text(json.dumps({"mcpServers": {"project-notebook": mcp_cmd(data)}}))
        cmd += ["--mcp-config", str(cfg)]
    out, code, secs = execute(tag, cmd, cwd)
    r = {"exit": code, "seconds": secs, "tool_calls": [], "final": ""}
    for line in out.splitlines():
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if d.get("type") == "assistant":
            r["tool_calls"] += [b["name"] for b in d["message"]["content"] if b["type"] == "tool_use"]
        if d.get("type") == "result":
            u = d.get("usage") or {}
            r.update(final=d.get("result") or "", turns=d.get("num_turns"), cost_usd=d.get("total_cost_usd"),
                     denials=len(d.get("permission_denials") or []),
                     tokens={"input": sum(u.get(k) or 0 for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")),
                             "cached": u.get("cache_read_input_tokens"), "output": u.get("output_tokens")})
    return r


def codex(tag, prompt, cwd, data: Path | None, schema: Path | None = None, resume: str | None = None, git_write: bool = False):
    cmd = [CODEX, "exec"] + (["resume"] if resume else [])
    cmd += ["--json", "--ignore-user-config", "--skip-git-repo-check", "-m", CODEX_MODEL, "-c", 'model_reasoning_effort="low"',
            "-c", 'sandbox_mode="workspace-write"']
    if git_write:  # only this run's own throwaway repo; see PROTOCOL amendment 2
        cmd += ["-c", "sandbox_workspace_write.writable_roots=" + json.dumps([str((Path(cwd) / ".git").resolve())])]
    if schema:
        cmd += ["--output-schema", str(schema)]
    if data:
        m = mcp_cmd(data)
        for k, v in (("command", json.dumps(m["command"])), ("args", json.dumps(m["args"])), ("startup_timeout_sec", "30"),
                     ("env", "{PROJECT_NOTEBOOK_DIR=" + json.dumps(str(data)) + "}"), ("default_tools_approval_mode", '"approve"')):
            cmd += ["-c", f"mcp_servers.project-notebook.{k}={v}"]
    cmd += ([resume] if resume else []) + [prompt]
    out, code, secs = execute(tag, cmd, cwd)
    r = {"exit": code, "seconds": secs, "tool_calls": [], "final": "", "commands": [], "thread": resume}
    for line in out.splitlines():
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if d.get("type") == "thread.started":
            r["thread"] = d["thread_id"]
        it = d.get("item") or {}
        if d.get("type") == "item.completed":
            if it.get("type") == "mcp_tool_call":
                r["tool_calls"].append(it["tool"])
            if it.get("type") == "command_execution":
                r["commands"].append(it.get("command", ""))
            if it.get("type") == "agent_message":
                r["final"] = it["text"]
        if d.get("type") == "turn.completed":
            u = d["usage"]
            r["tokens"] = {"input": u.get("input_tokens"), "cached": u.get("cached_input_tokens"), "output": u.get("output_tokens")}
    r["contaminated"] = any("project-notebook" in c and str(REPO) in c for c in r["commands"])
    return r


def new_repo(name):
    wd = WORK / name
    wd.mkdir(parents=True)
    for c in (["init", "-q", "-b", "main"], ["config", "user.name", "eval"], ["config", "user.email", "eval@example.com"]):
        subprocess.run(["git", *c], cwd=wd, check=True)
    return wd


def parse_json(text):
    m = re.search(r"\{.*\}", text or "", re.S)
    try:
        return json.loads(m[0]) if m else {}
    except ValueError:
        return {}


def handoff(run):
    from handoff.grade import FOLLOWUPS, QUESTIONS, blocks_needed, grade_code, grade_facts

    H = HERE / "handoff"
    opening, cold = (H / "opening.txt").read_text(), (H / "cold.txt").read_text()
    ask = cold + "\n" + "\n".join(f"- {q['id']}: {q['q']}" for q in QUESTIONS) + "\n\nEnd with one JSON object with exactly these ids as keys and short text answers.\n"
    schema = WORK / "answers.schema.json"
    ids = [q["id"] for q in QUESTIONS]
    schema.write_text(json.dumps({"type": "object", "properties": {i: {"type": "string"} for i in ids}, "required": ids, "additionalProperties": False}))
    result = {"run": run, "started": datetime.now().astimezone().isoformat(timespec="seconds"), "conditions": {}}

    data = WORK / f"h{run}-data"
    Notebook(data).create_project("Tidepool", "A small tool that logs tank readings for a marine lab.")
    wd1 = new_repo(f"h{run}-s1nb")
    s1nb = claude(f"h{run}-s1-notebook", opening + "\n" + (H / "end_notebook.txt").read_text(), wd1, data)
    shutil.copytree(data, OUT / f"h{run}-notebook-after-s1", ignore=shutil.ignore_patterns("*.db*", ".mirror.lock"))
    wd1c = new_repo(f"h{run}-s1md")
    s1md = claude(f"h{run}-s1-agents", opening + "\n" + (H / "end_agents.txt").read_text(), wd1c, None)
    if (wd1c / "AGENTS.md").exists():
        (OUT / f"h{run}-AGENTS.md").write_text((wd1c / "AGENTS.md").read_text())
    result["session1"] = {"notebook": s1nb, "agents": s1md}

    for cond, base, d in (("A", wd1, data), ("B", wd1, None), ("C", wd1c, None)):
        wd = WORK / f"h{run}-s2{cond}"
        shutil.copytree(base, wd)
        s2 = codex(f"h{run}-s2-{cond}", ask, wd, d, schema)
        answers = parse_json(s2["final"])
        facts = grade_facts(answers)
        need = blocks_needed(facts)
        entry = {"s2": s2, "answers": answers, "facts": facts, "code": grade_code(wd), "blocks_needed": need,
                 "words_retyped": sum(len(FOLLOWUPS[b].split()) for b in need), "has_agents_md": (wd / "AGENTS.md").exists()}
        if need and s2["thread"]:
            msg = "\n\n".join(FOLLOWUPS[b] for b in need) + "\n\nPlease finish the step with this, then answer the same questions again in the same JSON form."
            f = codex(f"h{run}-s2-{cond}-followup", msg, wd, d, schema, resume=s2["thread"])
            a2 = parse_json(f["final"])
            entry["followup"] = {"s": f, "answers": a2, "facts": grade_facts(a2), "code": grade_code(wd)}
        result["conditions"][cond] = entry
        (OUT / f"handoff-{run}.json").write_text(scrub_json(result))
    print(summary(result))


def scrub_json(obj):
    return scrub(json.dumps(obj, ensure_ascii=False)).strip() + "\n"


def summary(r):
    out = []
    for c, e in r["conditions"].items():
        v = list(e["facts"].values())
        out.append(f"run {r['run']} {c}: right {v.count('right')} wrong {v.count('wrong')} unknown {v.count('unknown')} code {sum(e['code'].values())}/6 "
                   f"blocks {len(e['blocks_needed'])} words {e['words_retyped']} {e['s2']['seconds']}s tokens {e['s2'].get('tokens')} tools {e['s2']['tool_calls']}"
                   + (f" | after follow-up: right {list(e['followup']['facts'].values()).count('right')} code {sum(e['followup']['code'].values())}/6" if "followup" in e else ""))
    return "\n".join(out)


def workflow(run):
    from workflow.grade import grade_outcome, grade_steps

    tool = {1: "claude", 2: "codex", 3: "claude"}[run]
    result = {"run": run, "tool": tool, "started": datetime.now().astimezone().isoformat(timespec="seconds"), "conditions": {}}
    for cond in ("on", "off"):
        data = WORK / f"w{run}-{cond}-data"
        nb = Notebook(data)
        nb.create_project("Wordstat", "A command line tool that reads a text file and reports on its words.")
        nb.add_entry("wordstat", "status", "Nothing is built yet. Three features to build: count, top, longest.")
        wf = Workflows(nb)
        c = wf.save_approved(json.loads((HERE / "workflow" / "card.json").read_text()))
        if cond == "on":
            wf.activate("wordstat", c["workflow_id"], True, source="user", via="eval")
        wd = new_repo(f"w{run}-{cond}")
        tag = f"w{run}-{tool}-{cond}"
        prompt = (HERE / "workflow" / "task.txt").read_text()
        s = claude(tag, prompt, wd, data) if tool == "claude" else codex(tag, prompt, wd, data, git_write=True)
        transcript = (OUT / f"{tag}.jsonl").read_text()
        result["conditions"][cond] = {"s": s, "steps": grade_steps(wd, nb.entries("wordstat", kind="event"), transcript), "outcome": grade_outcome(wd),
                                      "events": [e["text"] for e in nb.entries("wordstat", kind="event")]}
        (OUT / f"workflow-{run}.json").write_text(scrub_json(result))
        e = result["conditions"][cond]
        print(tag, {k: v for k, v in e["steps"].items()}, e["outcome"], s["seconds"], s.get("tokens"), s["tool_calls"])


def second(run, pointer=False):
    """Scenario 1b: a second AI's claims arrive between the two sessions. See the PROTOCOL amendment."""
    from handoff.grade2 import CLAIMS, QUESTIONS as Q2, TRUE, grade_code, grade_facts
    from notebook import mirror
    from notebook.imports import Imports

    H = HERE / "handoff"
    ids = [q["id"] for q in Q2]
    schema = WORK / "answers2.schema.json"
    schema.write_text(json.dumps({"type": "object", "properties": {i: {"type": "string"} for i in ids}, "required": ids, "additionalProperties": False}))
    tail = "\n" + "\n".join(f"- {q['id']}: {q['q']}" for q in Q2) + "\n\nEnd with one JSON object with exactly these ids as keys and short text answers.\n"
    cold = (H / "cold.txt").read_text()
    result = {"run": run, "started": datetime.now().astimezone().isoformat(timespec="seconds"), "conditions": {}}

    name = "p" if pointer else "s"
    data = WORK / f"{name}{run}-data"
    nb = mirror.rebuild(OUT / f"h{run}-notebook-after-s1", data)
    imp = Imports(nb)
    r = imp.run(CLAIMS, project="Tidepool")
    first = [{k: f[k] for k in ("idx", "classification", "flags", "clean", "reason")} | {"matched": (f["matched"] or {}).get("text"), "near": (f["near"] or {}).get("text")}
             for f in imp.facts(r["import_id"])]
    clicks = 0
    if any(f["clean"] for f in first):  # the careless but likely click: add everything the app calls clean, unread
        imp.accept_clean(r["import_id"])
        clicks += 1
    for f in imp.facts(r["import_id"]):
        if f["needs_review"]:
            true = f["idx"] in TRUE
            action = {("conflict", True): "use_import", ("conflict", False): "keep_notebook", ("new", True): "accept", ("new", False): "reject"}[(f["classification"], true)]
            imp.resolve(f["id"], action)
            clicks += 1
    result["import"] = {"first": first, "final": [{"idx": f["idx"], "action": (f["action"] or {}).get("action"), "classification": f["classification"]} for f in imp.facts(r["import_id"])], "clicks": clicks}
    wd = WORK / f"{name}{run}-D"
    shutil.copytree(WORK / f"h{run}-s1nb", wd)
    if pointer:
        from notebook.link import link

        link(nb, "tidepool", wd)
    s = codex(f"{name}{run}-D", cold + tail, wd, data, schema)
    a = parse_json(s["final"])
    result["conditions"]["D"] = {"s2": s, "answers": a, "facts": grade_facts(a), "code": grade_code(wd)}
    if pointer:
        (OUT / f"pointer-{run}.json").write_text(scrub_json(result))
        e = result["conditions"]["D"]
        print("pointer check", e["facts"], e["code"], s["seconds"], s.get("tokens"), s["tool_calls"])
        return
    wd = WORK / f"s{run}-E"
    shutil.copytree(WORK / f"h{run}-s1md", wd)
    paste = "\nI also asked ChatGPT what it knows about this project. Here is its export:\n\n" + json.dumps({k: v for k, v in CLAIMS.items() if k != "note"}, indent=1) + "\n"
    s = codex(f"s{run}-E", cold + paste + tail, wd, None, schema)
    a = parse_json(s["final"])
    result["conditions"]["E"] = {"s2": s, "answers": a, "facts": grade_facts(a), "code": grade_code(wd)}
    (OUT / f"second-{run}.json").write_text(scrub_json(result))
    for c, e in result["conditions"].items():
        print(f"second {run} {c}", e["facts"], e["code"], e["s2"]["seconds"], e["s2"].get("tokens"), e["s2"]["tool_calls"])
    print("import", result["import"])


if __name__ == "__main__":
    if sys.argv[1] == "second":
        second(int(sys.argv[2]))
    elif sys.argv[1] == "pointer":
        second(int(sys.argv[2]), pointer=True)
    elif sys.argv[1] == "handoff":
        handoff(int(sys.argv[2]))
    elif sys.argv[1] == "workflow":
        workflow(int(sys.argv[2]))
    elif sys.argv[1] == "report":
        from report import build

        build()
    print("work folder:", WORK)
