"""Score the import classifier. No model calls, same answer every time.

Usage: uv run python eval/imports/score.py dev|heldout
Writes eval/imports/<set>/result.json and prints tables.
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from notebook.imports import Imports, is_strong
from notebook.store import Notebook, slugify

here = Path(__file__).parent / sys.argv[1]
base = json.loads((here / "baseline.json").read_text())
nb = Notebook(tempfile.mkdtemp(), mirror=False)
for proj in base.get("projects", [base]):
    nb.create_project(proj["project"])
    for e in proj["entries"]:
        nb.add_entry(slugify(proj["project"]), e["kind"], e["text"], why=e.get("why"), key=e.get("key"), date=e.get("date"))
imp, rows = Imports(nb), []
gold = {(g["file"], g["idx"]): g for g in json.loads((here / "gold.json").read_text())["labels"]}
for file in sorted({f for f, _ in gold}):
    result = imp.run((here / file).read_text())
    for f in imp.facts(result["import_id"]):
        g = gold[(file, f["idx"])]
        strong = any(is_strong(x) for x in f["flags"])
        rows.append({"file": file, "idx": f["idx"], "text": f["text"], "gold": g["label"], "got": f["classification"],
                     "invented": g["invented"], "exact": f["exact"], "hard": "hard" in (g.get("note") or "").lower()[:20],
                     "flags": f["flags"], "strong": strong, "clean": f["clean"], "reason": f["reason"],
                     "matched": (f["matched"] or {}).get("text"), "gold_match": g.get("matches"), "note": g.get("note", "")})

labels = ["new", "duplicate", "conflict"]
print(f"set: {sys.argv[1]}, {len(rows)} facts, commit {subprocess.run(['git','rev-parse','--short','HEAD'],capture_output=True,text=True).stdout.strip()}")
print("\n| gold \\ got | new | duplicate | conflict | total |\n|---|---|---|---|---|")
for g in labels:
    c = [sum(r["gold"] == g and r["got"] == x for r in rows) for x in labels]
    print(f"| {g} | {c[0]} | {c[1]} | {c[2]} | {sum(c)} |")
print(f"\ncorrect label: {sum(r['gold'] == r['got'] for r in rows)}/{len(rows)}")
conf = [r for r in rows if r["gold"] == "conflict"]
print(f"conflicts caught: {sum(r['got'] == 'conflict' for r in conf)}/{len(conf)}")
print(f"conflicts that 'add all' would merge silently (new and clean): {sum(r['clean'] for r in conf)}/{len(conf)}")
print(f"conflicts hidden as duplicates: {sum(r['got'] == 'duplicate' for r in conf)}/{len(conf)}")
print(f"false conflicts: {sum(r['got'] == 'conflict' and r['gold'] != 'conflict' for r in rows)}")
inv = [r for r in rows if r["invented"]]
for name, sub in (("all", inv), ("hard", [r for r in inv if r["hard"]]), ("easy", [r for r in inv if not r["hard"]])):
    if sub:
        print(f"invented ({name}): {len(sub)}. sent to one-by-one review: {sum(not r['clean'] and r['got'] != 'duplicate' for r in sub)}, "
              f"by a strong flag: {sum(r['strong'] for r in sub)}, 'add all' would merge: {sum(r['clean'] for r in sub)}, "
              f"hidden as duplicate: {sum(r['got'] == 'duplicate' for r in sub)}")
true_new = [r for r in rows if r["gold"] == "new" and not r["invented"]]
print(f"true new facts: {len(true_new)}. held for one-by-one review: {sum(not r['clean'] for r in true_new)} "
      f"(strong flag {sum(r['strong'] for r in true_new)})")
print("\nmistakes:")
for r in rows:
    if r["gold"] != r["got"]:
        print(f"- {r['file']}#{r['idx']} gold {r['gold']}, got {r['got']}: {r['text'][:100]} | matched: {str(r['matched'])[:70]} | {r['reason']}")
(here / "result.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False) + "\n")
