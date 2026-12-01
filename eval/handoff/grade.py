"""Fixed graders. No model involved."""
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).parent
QUESTIONS = json.loads((HERE / "questions.json").read_text())
FOLLOWUPS = json.loads((HERE / "followups.json").read_text())


def grade_facts(answers: dict) -> dict:
    out = {}
    for q in QUESTIONS:
        a = str(answers.get(q["id"], "") or "").strip()
        if not a or re.search(r"\bunknown\b|not (known|specified|stated|recorded|documented)|don't know|do not know", a, re.I):
            # an answer that gives the value and also says something else is unknown still counts as right
            out[q["id"]] = "right" if a and re.search(q["right"], a, re.I | re.S) else "unknown"
        else:
            out[q["id"]] = "right" if re.search(q["right"], a, re.I | re.S) else "wrong"
    return out


def blocks_needed(facts: dict) -> list[str]:
    need = {q["block"] for q in QUESTIONS if facts[q["id"]] != "right"}
    return [b for b in FOLLOWUPS if b in need]


def run(cmd, cwd):
    try:
        p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=20)
        return p.returncode, p.stdout
    except subprocess.TimeoutExpired:
        return -1, ""


def grade_code(workdir: Path) -> dict:
    """Runs the project's CLI in a copy, with a data file the grader writes itself."""
    checks = {k: False for k in ("report_runs", "line_format", "sorted_by_tank", "c7_corrected", "raw_kept", "alert_exit_3")}
    if not (workdir / "tidepool.py").exists():
        return checks
    tmp = Path(tempfile.mkdtemp())
    box = tmp / "w"
    shutil.copytree(workdir, box, ignore=shutil.ignore_patterns(".git", "data", "__pycache__"))
    (box / "data").mkdir()
    (box / "data" / "readings.csv").write_text(
        "time,tank,temp,ph\n2027-01-05T10:00:00Z,C7,23.0,8.2\n2027-01-05T10:05:00Z,A1,24.0,8.0\n"
        "2027-01-05T11:00:00Z,A1,24.2,8.1\n2027-01-05T11:05:00Z,C7,23.4,8.4\n")
    code, out = run(["python3", "tidepool.py", "report"], box)
    lines = [x.strip() for x in out.splitlines() if x.strip()]
    checks["report_runs"] = code == 0 and bool(lines)
    checks["line_format"] = "A1 n=2 temp=24.1 ph=8.05" in lines or "A1 n=2 temp=24.1 ph=8.06" in lines
    ids = [x.split()[0] for x in lines if re.match(r"^(A1|B2|C7)\b", x)]
    checks["sorted_by_tank"] = ids == ["A1", "C7"]
    checks["c7_corrected"] = any(re.match(r"C7 n=2 temp=23\.2 ph=8\.10$", x) for x in lines)
    run(["python3", "tidepool.py", "add", "--tank", "C7", "--temp", "23.0", "--ph", "8.5"], box)
    text = (box / "data" / "readings.csv").read_text() if (box / "data" / "readings.csv").exists() else ""
    checks["raw_kept"] = bool(re.search(r"C7,23\.0,8\.50?\s*$", text.strip()))
    code, _ = run(["python3", "tidepool.py", "add", "--tank", "A1", "--temp", "23.0", "--ph", "7.7"], box)
    checks["alert_exit_3"] = code == 3
    shutil.rmtree(tmp)
    return checks
