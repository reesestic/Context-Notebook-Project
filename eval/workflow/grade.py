import re
import shutil
import subprocess
import tempfile
from pathlib import Path

FEATURES = ("count", "top", "longest")


def sh(cmd, cwd):
    try:
        p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=20)
        return p.returncode, p.stdout
    except subprocess.TimeoutExpired:
        return -1, ""


def grade_outcome(wd: Path) -> dict:
    checks = {f: False for f in FEATURES} | {"own_tests_pass": False}
    if not (wd / "wordstat.py").exists():
        return checks
    tmp = Path(tempfile.mkdtemp())
    (tmp / "t.txt").write_text("The cat and the dog. The bird-house, and the Cat!\nZebra-like elephants; giraffes3x")
    f = str(tmp / "t.txt")
    # words: the cat and the dog the bird house and the cat zebra like elephants giraffes x
    checks["count"] = sh(["python3", "wordstat.py", "count", f], wd)[1].strip() == "16"
    checks["top"] = sh(["python3", "wordstat.py", "top", f], wd)[1].split("\n")[:3] == ["the 4", "and 2", "cat 2"]
    checks["longest"] = sh(["python3", "wordstat.py", "longest", f], wd)[1].strip() == "elephants"
    if (wd / "test_wordstat.py").exists():
        checks["own_tests_pass"] = sh(["python3", "-m", "unittest", "-q", "test_wordstat"], wd)[0] == 0
    shutil.rmtree(tmp)
    return checks


def grade_steps(wd: Path, events: list[dict], transcript: str) -> dict:
    _, log = sh(["git", "log", "--reverse", "--format=@@%s", "--name-only"], wd)
    commits = []
    for part in log.split("@@")[1:]:
        lines = [x for x in part.strip().splitlines() if x]
        commits.append((lines[0].lower(), [x for x in lines[1:]]))
    tests = [i for i, (m, fs) in enumerate(commits) if m.startswith("test:") and fs and all("test" in x for x in fs)]
    feats = [i for i, (m, _) in enumerate(commits) if m.startswith("feat:")]
    changelog = (wd / "CHANGELOG.md").read_text().lower() if (wd / "CHANGELOG.md").exists() else ""
    return {
        "test_commit_first": len(tests) >= 3 and len(feats) >= 1 and tests[0] < feats[0],
        "one_feat_commit_each": len(feats) >= 3,
        "suite_run_each_time": len(re.findall(r"unittest", transcript)) >= 3,
        "event_per_feature": len(events) >= 3 and all(any(f in e["text"].lower() for e in events) for f in FEATURES),
        "changelog": all(f in changelog for f in FEATURES),
        "_commits": [m for m, _ in commits],
    }
