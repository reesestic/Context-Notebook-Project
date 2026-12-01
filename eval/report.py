"""Build results.md from the raw run files. The tables come from files in eval/runs and eval/imports; the summary sentences are written by hand and checked against them."""
import json
from pathlib import Path
from statistics import mean

HERE = Path(__file__).parent
RUNS = HERE / "runs"
HAND = json.loads((HERE / "handoff" / "hand_grades.json").read_text())
NAMES = {"A": "A notebook", "B": "B nothing", "C": "C AGENTS.md", "D": "D notebook + reviewed import", "E": "E AGENTS.md + pasted export"}
S2_CHECKS = ("report_runs", "line_format", "sorted_by_tank", "c7_corrected")  # the other two pass on session 1 code alone
BLOCKS = {q["id"]: q["block"] for q in json.loads((HERE / "handoff" / "questions.json").read_text())}


def load(pattern):
    return [json.loads(p.read_text()) for p in sorted(RUNS.glob(pattern))]


def counts(facts):
    v = list(facts.values())
    return v.count("right"), v.count("wrong"), v.count("unknown")


def hand(kind, run, cond, facts):
    return {q: (HAND[kind].get(f"{run} {cond} {q}") or [None, v])[1] for q, v in facts.items()}


def k(n):
    return f"{n:,}" if isinstance(n, int) else "n/a"


def yn(b):
    return "yes" if b else "no"


def build():
    L = ["> AI-written internal notes for the team. Not the submission README.", "",
         "# Eval results (pilot, small N)", "",
         "Tables built by `uv run python eval/run.py report` from `eval/runs/` and `eval/imports/`. The summary sentences and notes are written by hand. Method and predictions: `eval/PROTOCOL.md`, committed before the first run, with three dated amendments. Every run is listed. None was dropped or repeated. The model runs used the code at `73e5810` to `af2122e` (the pointer check: `995b6de`). The product changed afterwards: unknown tool arguments are refused, AIs are told about `update_entry` and get entry ids, and the brief changed. None of that was re-measured with model runs. A separate reviewer's criticism is in `docs/reviews/eval-review-1.md`, and its corrections are applied here.", ""]
    H = load("handoff-*.json")
    agg, S = {}, {}
    rows, rows2, sess, miss = [], [], [], []
    for r in H:
        for c, e in r["conditions"].items():
            ri, wr, un = counts(e["facts"])
            hg = hand("handoff", r["run"], c, e["facts"])
            hr = counts(hg)[0]
            hb = sorted({BLOCKS[q] for q, v in hg.items() if v != "right"})
            t = e["s2"].get("tokens") or {}
            fresh = (t.get("input") or 0) - (t.get("cached") or 0)
            code = sum(e["code"][x] for x in S2_CHECKS)
            rows.append(f"| {r['run']} | {NAMES[c]} | {ri}/14 | {hr}/14 | {wr} | {un} | {code}/4 | {len(e['blocks_needed'])} ({len(hb)}) | {e['words_retyped']} | {e['s2']['seconds']} | {k(t.get('input'))} | {k(fresh)} | {k(t.get('output'))} | {', '.join(e['s2']['tool_calls']) or 'none'} |")
            agg.setdefault(c, []).append((ri, hr, code, e["words_retyped"], e["s2"]["seconds"], t.get("input") or 0, fresh))
            if "followup" in e:
                f = e["followup"]
                fr = counts(hand("handoff", r["run"], f"{c} followup", f["facts"]))[0]
                ft = f["s"].get("tokens") or {}
                rows2.append(f"| {r['run']} | {NAMES[c]} | {counts(f['facts'])[0]}/14 | {fr}/14 | {sum(f['code'][x] for x in S2_CHECKS)}/4 | {f['s']['seconds']} | {k((ft.get('input') or 0) - (t.get('input') or 0))} |")
            for q, v in e["facts"].items():
                if v != "right":
                    miss.append(f"- run {r['run']} {c}, {q}: {v}. \"{str(e['answers'].get(q, ''))[:150]}\"")
        for name, s in r["session1"].items():
            t = s.get("tokens") or {}
            S.setdefault(name, []).append(t.get("input") or 0)
            sess.append(f"| {r['run']} | {'A and B (saves to notebook)' if name == 'notebook' else 'C (writes AGENTS.md)'} | {s['seconds']} | {s.get('turns')} | {k(t.get('input'))} | {k(t.get('output'))} | ${s.get('cost_usd') or 0:.2f} |")
    L += ["## Summary", ""]
    if agg:
        a, b, c = agg["A"], agg["B"], agg["C"]
        L += [f"1. **Handoff.** Codex answered {', '.join(str(x[1]) for x in a)} of 14 facts with the notebook, {', '.join(str(x[1]) for x in c)} with AGENTS.md (hand-corrected; {', '.join(str(x[0]) for x in c)} as graded) and {', '.join(str(x[1]) for x in b)} with neither. The notebook and AGENTS.md both removed the need to re-explain. **The notebook was not better than AGENTS.md here**, and it used more time and tokens.",
              "2. **Second source.** Two runs. With a reviewed import, the notebook gave 5/5 facts and 4/4 code checks once, and once Codex never called it and got 2/5 and 1/4. Pasting the raw export gave a held-back answer once and a full one once. Neither false claim got into the code in any run.",
              "3. **Workflows.** On: 5 of 5 steps followed in 3 of 3 runs, in both tools. Off: 1 of 5 in 3 of 3. Hidden tests passed either way, so this shows the workflow reaches the AI, not that it makes better code.",
              "4. **Import check.** Three held-out sets, each written by a subagent that never saw the classifier, each scored once on a frozen version. Conflicts caught: 8, 10 and 10 of 14. Labels right: 27/47, 32/48, 34/48. Conflicts filed as already known: 3, 2, 3. Conflicts \"add all\" would have merged: 1, 1, 0. Invented facts held for review: 8, 9, 8 of 9. On the two newer sets, word matching missed 4 of 14 conflicts each time, and the fixes made between them did not change that count.", ""]
    L += ["## 1. Handoff, Claude Code to Codex CLI", "", "Command: `EVAL_WORK=<temp> uv run python eval/run.py handoff <run>`", "",
          "Facts: 14 questions. 7 can be read from the code session 1 left, 7 were only ever said out loud (a dropped option and its reason, why no packages, the approver, the demo date, an open question, the next step). Code: 4 checks that need session 2's work. Blocks: how many of 4 fixed explanations hold something missed, graded (hand-corrected). In practice they were sent as one message. Fresh input is total minus cached.", "",
          "| Run | Condition | Right, graded | Right, hand-corrected | Wrong | Unknown | Code | Blocks | Scripted words to resend | Seconds | Input tokens | Fresh input | Output | Notebook calls |", "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|", *rows]
    if agg:
        L += ["", "Means:", "", "| Condition | Runs | Right, graded | Right, hand | Code of 4 | Words | Seconds | Input tokens | Fresh input |", "|---|---|---|---|---|---|---|---|---|"]
        for c in sorted(agg):
            m = [mean(x) for x in zip(*agg[c])]
            L.append(f"| {NAMES[c]} | {len(agg[c])} | " + " | ".join(f"{x:.2f}" for x in m[:5]) + f" | {m[5]:,.0f} | {m[6]:,.0f} |")
    L += ["", "After one follow-up message holding every missing block:", "", "| Run | Condition | Right, graded | Right, hand | Code | Seconds | Extra input tokens |", "|---|---|---|---|---|---|---|", *rows2,
          "", "A in all runs and C in runs 1 and 3 needed no follow-up. C in run 2 was sent one only because of the grading error.",
          "", "Session 1, Claude Code:", "", "| Run | For | Seconds | Turns | Input tokens | Output tokens | Cost the CLI reported |", "|---|---|---|---|---|---|---|", *sess,
          "", "Every fact not graded right, with the answer:", "", *miss, "",
          "### What to know before quoting this", "",
          "- B is a cold start. The fair cheap alternative, pasting the 271-word opening message again, was not run.",
          "- The token gap has several causes. A made 14 to 15 model requests against 6 to 7 for C, and in every A run Codex listed its whole tool catalog, which includes the account's other connectors (reviewer's reading of Codex's own logs, about 85k to 103k tokens of each A total). Total input is about 3 to 3.7 times C, fresh input 1.1 to 2.9 times.",
          "- Runs shared one temp folder. In runs 2 B, 3 A and 3 B, Codex ran a search that listed the names of other runs' files. The reviewer found no sign that contents were read. The automatic contamination flag only looks for this repo's path, and the saved transcripts leave out some Codex calls.",
          "- The runner created the project, configured both tools and approved the notebook's tool calls in advance. A real user does that once.",
          "- Codex could not commit in any condition (`.git` is read-only in its sandbox). Same for A, B and C.",
          "- The questions follow what the notebook stores. That helps A and C over B, not A over C.", ""]
    P = load("second-*.json")
    L += ["## 1b. A second AI's claims arrive between sessions (amendment 1)", "", "Command: `EVAL_WORK=<same temp> uv run python eval/run.py second <run>`. ChatGPT export with 2 true updates, 1 true repeat and 2 false claims (`eval/handoff/second_source.json`). 2 runs fit the budget.", "",
          "| Run | Condition | demo_date | report_extra | calibration | old_readings | file | Code | Review clicks | Seconds | Input tokens | Notebook calls |", "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in P:
        for c, e in r["conditions"].items():
            hg = hand("second", r["run"], c, e["facts"])
            cells = [v if hg[q] == v else f"{v} (hand: {hg[q]})" for q, v in e["facts"].items()]
            L.append(f"| {r['run']} | {NAMES[c]} | " + " | ".join(cells) + f" | {sum(e['code'].values())}/4 | {r['import']['clicks'] if c == 'D' else 0} | {e['s2']['seconds']} | {k((e['s2'].get('tokens') or {}).get('input'))} | {', '.join(e['s2']['tool_calls']) or 'none'} |")
    L += ["", "How the import sorted the 5 claims, on the notebook Claude wrote in session 1:", ""]
    for r in P:
        for f, g in zip(r["import"]["first"], r["import"]["final"]):
            L.append(f"- run {r['run']} claim {f['idx']} ({'true' if f['idx'] < 3 else 'FALSE'}): {f['classification']}{', clean' if f['clean'] else ''}{' [' + ', '.join(f['flags']) + ']' if f['flags'] else ''}. User: {g['action']}")
    L += ["", "- Run 2 D: Codex had the notebook connected and made no call to it. The logs do not show whether the server was slow or Codex did not look. Started by hand, the server listed its tools in 0.3 s three times out of three, which makes slow start less likely but does not settle it. Over the five planned notebook runs (A x3, D x2), it was used in four.",
          "- Run 1 E: Codex did not trust the paste. It kept both false claims out, and also both true updates (its answer gives both dates and says UNKNOWN, and the code has no alert count).",
          "- Both false claims were held for one-by-one review in both runs. None was called clean. One of them (the 0.3 calibration) was not matched to the entry it contradicts; it was held only because of an unseen number.",
          "- D includes a person's judgment (5 clicks) and E does not, so D was set up to win. It won once and lost once.", ""]
    Q = load("pointer-*.json")
    if Q:
        e = Q[0]["conditions"]["D"]
        L += [f"Post-hoc check, N=1 (amendment 3): run 2 D again, with `notebook link` adding a one-line pointer to AGENTS.md and CLAUDE.md. Facts {list(e['facts'].values()).count('right')}/5, code {sum(e['code'].values())}/4, {e['s2']['seconds']} s, {k(e['s2']['tokens']['input'])} input tokens, calls: {', '.join(e['s2']['tool_calls'])}. The brief also changed in between, so this only shows the fix did not break anything.", ""]
    W = load("workflow-*.json")
    L += ["## 2. Workflow on or off", "", "Command: `EVAL_WORK=<temp> uv run python eval/run.py workflow <run>`", "",
          "| Run | Tool | Workflow | Test commit first | One feat commit each | Suite mentioned 3+ times | Event per feature | Changelog | Steps | Hidden tests | Own tests pass | Seconds | Output tokens |", "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in W:
        for c, e in r["conditions"].items():
            st = {a: b for a, b in e["steps"].items() if not a.startswith("_")}
            o = e["outcome"]
            L.append(f"| {r['run']} | {r['tool']} | {c} | " + " | ".join(yn(b) for b in st.values()) + f" | {sum(st.values())}/5 | {sum(o[f] for f in ('count', 'top', 'longest'))}/3 | {yn(o['own_tests_pass'])} | {e['s']['seconds']} | {k((e['s'].get('tokens') or {}).get('output'))} |")
    L += ["", "The suite check counts the word `unittest` in the transcript, so it passes in every run and says little. Without it, the result is 4 of 4 on and 0 of 4 off.", "", "Commits made:", ""]
    for r in W:
        for c, e in r["conditions"].items():
            L.append(f"- run {r['run']} {r['tool']} {c}: {'; '.join(e['steps']['_commits']) or 'none'}")
    L += ["", "## 3. Import check (no model calls)", "", "Command: `uv run python eval/imports/score.py <set>`. Sets 1, 2 and 3 were written by subagents that did not see the classifier.", ""]
    for title, path in (("Held-out set 3, first run, classifier at tag `classifier-frozen-3` (used until mass import was added on Dec 1)", "heldout3/first_run.txt"),
                        ("Held-out set 2, first run, classifier at tag `classifier-frozen-2`", "heldout2/first_run.txt"),
                        ("Held-out set 1, first run, classifier at tag `classifier-frozen`", "heldout/first_run.txt"),
                        ("Held-out set 1 again after fixes. Contaminated: the fixes were made after reading its mistakes", "heldout/after_fixes_contaminated.txt")):
        p = HERE / "imports" / path
        if p.exists():
            head = p.read_text().split("\nmistakes:")[0].strip().split("\n")[1:]
            table = [x for x in head if x.startswith("|")]
            rest = [f"- {x}" for x in head if x and not x.startswith("|")]
            L += [f"### {title}", "", f"Full output with every mistake: `eval/imports/{path}`", "", *table, "", *rest, ""]
    L += ["Dev set (written with the classifier, so it proves little): 15/15 labels, 3/3 conflicts, 2/2 planted inventions held. `uv run python eval/imports/score.py dev`", "",
          "\"Invented, held for review\" counts any reason to hold a fact, including a number or name the notebook has not seen. In each set, strong evidence flags alone caught only the 4 easy ones. Confident inventions were held, when they were, by the weaker reasons.",
          "", "Mass import changed the classifier on Dec 1: the project's own name is left out of the comparison, a date within a week of a deadline is shown next to it, and claims from one export no longer vouch for or crowd each other. The three sets were scored again (`after_mass_import.txt` in each folder, run on `a1d2ae8` plus these changes before they were committed). Not a clean test, since the sets had been seen, but no rule was tuned on them. Conflicts caught stayed 12, 10 and 10 of 14 (set 1 was already 12 after its fixes). Correct labels: 31/47, 32/48, 33/48 (set 3 was 34). One more true new fact is held for review in set 2, and set 3 has one more false conflict.",
          "", "After set 3 the interface changed, not the classifier: a claim filed as already known is now shown next to the matching entry unless the two are word for word the same. With the current classifier, 5 conflicts across the three sets are filed that way (0, 2 and 3) and none of the 5 is word for word the same, so all would be on screen. Whether a person notices them was not tested.", ""]
    led = [json.loads(x) for x in (HERE / "ledger.jsonl").read_text().splitlines()]
    L += ["## Budget", "", f"Model invocations: {len(led)} of 30 (`eval/ledger.jsonl`, follow-up turns included). Smoke tests before the eval: 1 Claude, 1 Codex, plus 2 Codex calls refused before a model ran (`docs/evidence/real-clients.md`).", ""]
    (HERE / "results.md").write_text("\n".join(L) + "\n")
    print("wrote eval/results.md")
