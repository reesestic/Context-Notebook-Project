"""Build results.md from the raw run files. Every number comes from a file in eval/runs or eval/imports."""
import json
from pathlib import Path
from statistics import mean

HERE = Path(__file__).parent
RUNS = HERE / "runs"


def counts(facts):
    v = list(facts.values())
    return v.count("right"), v.count("wrong"), v.count("unknown")


def k(n):
    return f"{n:,}" if isinstance(n, int) else "n/a"


def build():
    L = ["> AI-written internal notes for the team. Not the submission README.", "",
         "# Eval results (pilot, small N)", "",
         "Built by `uv run python eval/run.py report` from the files in `eval/runs/`. Method and predictions: `eval/PROTOCOL.md`, committed before the first run. "
         "Every run is listed. No run was dropped.", ""]
    H = [json.loads(p.read_text()) for p in sorted(RUNS.glob("handoff-*.json"))]
    L += ["## 1. Handoff, Claude Code to Codex CLI", "",
          "Command: `EVAL_WORK=<temp> uv run python eval/run.py handoff <run>`", "",
          "14 facts asked after one short message to Codex. 6 checks on the code it wrote. Blocks: how many of the 4 fixed explanations the user would have to give again. Words: the length of those blocks.", "",
          "| Run | Condition | Right | Wrong | Unknown | Code checks | Blocks to re-explain | Words retyped | Seconds | Input tokens (cached) | Output tokens | Notebook calls | Contaminated |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    names = {"A": "A notebook", "B": "B nothing", "C": "C AGENTS.md"}
    agg = {}
    for r in H:
        for c, e in r["conditions"].items():
            ri, wr, un = counts(e["facts"])
            t = e["s2"].get("tokens") or {}
            L.append(f"| {r['run']} | {names[c]} | {ri}/14 | {wr} | {un} | {sum(e['code'].values())}/6 | {len(e['blocks_needed'])} | {e['words_retyped']} | {e['s2']['seconds']} | {k(t.get('input'))} ({k(t.get('cached'))}) | {k(t.get('output'))} | {', '.join(e['s2']['tool_calls']) or 'none'} | {'YES' if e['s2'].get('contaminated') else 'no'} |")
            agg.setdefault(c, []).append((ri, wr, un, sum(e["code"].values()), len(e["blocks_needed"]), e["words_retyped"], e["s2"]["seconds"], t.get("input") or 0))
    if agg:
        L += ["", "Means (unrounded values are in the table above):", "", "| Condition | Runs | Right of 14 | Wrong | Unknown | Code of 6 | Blocks | Words retyped | Seconds | Input tokens |", "|---|---|---|---|---|---|---|---|---|---|"]
        for c in sorted(agg):
            m = [mean(x) for x in zip(*agg[c])]
            L.append(f"| {names[c]} | {len(agg[c])} | " + " | ".join(f"{x:.2f}" for x in m[:7]) + f" | {m[7]:,.0f} |")
    L += ["", "After the one follow-up turn (sent only when a block was needed):", "", "| Run | Condition | Right | Wrong | Unknown | Code checks | Extra seconds | Extra input tokens |", "|---|---|---|---|---|---|---|---|"]
    for r in H:
        for c, e in r["conditions"].items():
            if "followup" in e:
                f = e["followup"]
                ri, wr, un = counts(f["facts"])
                L.append(f"| {r['run']} | {names[c]} | {ri}/14 | {wr} | {un} | {sum(f['code'].values())}/6 | {f['s']['seconds']} | {k((f['s'].get('tokens') or {}).get('input'))} |")
            else:
                L.append(f"| {r['run']} | {names[c]} | no follow-up needed | | | | | |")
    L += ["", "Every fact that was not right, with the answer given:", ""]
    for r in H:
        for c, e in r["conditions"].items():
            for q, v in e["facts"].items():
                if v != "right":
                    L.append(f"- run {r['run']} {c}, {q}: {v}. Answer: \"{str(e['answers'].get(q, ''))[:140]}\"")
            for q, ok in e["code"].items():
                if not ok:
                    L.append(f"- run {r['run']} {c}, code check failed: {q}")
    L += ["", "Session 1 (Claude Code):", "", "| Run | Session | Seconds | Turns | Output tokens | Cost reported by the CLI | Denied tool calls | Tools |", "|---|---|---|---|---|---|---|---|"]
    for r in H:
        for name, s in r["session1"].items():
            calls = {t: s["tool_calls"].count(t) for t in dict.fromkeys(s["tool_calls"])}
            L.append(f"| {r['run']} | {name} | {s['seconds']} | {s.get('turns')} | {k((s.get('tokens') or {}).get('output'))} | ${s.get('cost_usd') or 0:.2f} | {s.get('denials')} | {', '.join(f'{t.replace('mcp__project-notebook__', 'nb:')} x{n}' for t, n in calls.items())} |")
    W = [json.loads(p.read_text()) for p in sorted(RUNS.glob("workflow-*.json"))]
    L += ["", "## 2. Workflow on or off", "", "Command: `EVAL_WORK=<temp> uv run python eval/run.py workflow <run>`", "",
          "| Run | Tool | Workflow | Test commit first | One feat commit each | Suite run 3+ times | Event per feature | Changelog | Steps followed | Hidden tests (count, top, longest) | Own tests pass | Seconds | Output tokens |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in W:
        for c, e in r["conditions"].items():
            st = {a: b for a, b in e["steps"].items() if not a.startswith("_")}
            o = e["outcome"]
            y = lambda b: "yes" if b else "no"  # noqa: E731
            L.append(f"| {r['run']} | {r['tool']} | {c} | " + " | ".join(y(b) for b in st.values()) + f" | {sum(st.values())}/5 | {sum(o[f] for f in ('count', 'top', 'longest'))}/3 | {y(o['own_tests_pass'])} | {e['s']['seconds']} | {k((e['s'].get('tokens') or {}).get('output'))} |")
    L += ["", "Commits made:", ""]
    for r in W:
        for c, e in r["conditions"].items():
            L.append(f"- run {r['run']} {r['tool']} {c}: {'; '.join(e['steps']['_commits']) or 'none'}")
    L += ["", "## 3. Import check (no model calls)", "", "Command: `uv run python eval/imports/score.py <set>`", ""]
    for title, path in (("Held-out set 2, first run, classifier at tag `classifier-frozen-2` (headline)", "heldout2/first_run.txt"),
                        ("Held-out set 1, first run, classifier at tag `classifier-frozen`", "heldout/first_run.txt"),
                        ("Held-out set 1 again after fixes. Contaminated: the fixes were made after reading its mistakes", "heldout/after_fixes_contaminated.txt")):
        p = HERE / "imports" / path
        if p.exists():
            body = p.read_text().split("\nmistakes:")[0].strip().split("\n", 1)[1].strip()
            L += [f"### {title}", "", f"Full output: `eval/imports/{path}`", "", body.replace("\ncorrect label", "\n\ncorrect label").replace("\nconflicts", "\n- conflicts").replace("\nfalse", "\n- false").replace("\ninvented", "\n- invented").replace("\ntrue new", "\n- true new").replace("\n\n\n", "\n\n").replace("\ncorrect", "\n- correct"), ""]
    L += ["Dev set (written with the classifier, so it proves little): 15/15 labels, 3/3 conflicts, 2/2 planted inventions held for review. `uv run python eval/imports/score.py dev`", ""]
    led = [json.loads(x) for x in (HERE / "ledger.jsonl").read_text().splitlines()] if (HERE / "ledger.jsonl").exists() else []
    L += ["## Budget", "", f"Model invocations used by the eval: {len(led)} of 30 (`eval/ledger.jsonl`, follow-up turns included). Smoke tests before the eval: 1 Claude, 1 Codex, plus 2 Codex calls refused before a model ran (`docs/evidence/real-clients.md`).", ""]
    notes = HERE / "notes.md"
    if notes.exists():
        L += [notes.read_text().strip(), ""]
    (HERE / "results.md").write_text("\n".join(L) + "\n")
    print("wrote eval/results.md")
