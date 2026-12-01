"""Verified imports.

An export from another AI is a list of claims. This module sorts them for review:
  duplicate  the notebook already says this. Linked as corroboration, nothing added.
  conflict   the notebook says something that does not agree.
  new        the notebook says nothing about it.
Any claim can also carry flags (no evidence, low confidence, a specific we cannot
trace). Flags and conflicts have to be decided one by one. Nothing is written to
the notebook until the user accepts it.

Sorting is deterministic: no model, no network, same answer every time. It leans
toward calling something a conflict, because a false conflict costs one click and
a missed one puts a contradiction in front of every AI.
"""

from __future__ import annotations

import functools
import hashlib
import json
import math
import re
from datetime import date as Date
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

import jsonschema

from .store import (SINGLETONS, Notebook, NotebookError, clean_date, clean_line, clean_text, clean_via,
                    local_date, new_id, now, today)

SCHEMA_PATH = Path(__file__).resolve().parents[2] / "schemas" / "export.v1.json"
MAX_BYTES = 1_000_000
ACTIONS = ("accept", "use_import", "use_date", "keep_notebook", "keep_both", "reject")

STOP = set(
    "a an the and or of to in on at by for from with is are was were be been being as it its this that "
    "these those will would shall should can could may might has have had do does did we our us i my you "
    "your they their he she his her who which what when where there here also so than then into over per "
    "about up out if but just very more most any all each".split())
NEGATION = {"not", "no", "never", "without", "cannot", "won't", "don't", "isn't", "aren't", "instead",
            "no longer", "dropped", "cancelled", "canceled", "rejected"}
WORD_NUM = {w: n for n, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
    "seventeen eighteen nineteen twenty".split())} | {"thirty": 30, "forty": 40, "fifty": 50, "sixty": 60,
    "seventy": 70, "eighty": 80, "ninety": 90, "hundred": 100, "dozen": 12}
MONTHS = {m: i for i, names in enumerate(
    ["january jan", "february feb", "march mar", "april apr", "may", "june jun", "july jul", "august aug",
     "september sept sep", "october oct", "november nov", "december dec"], 1) for m in names.split()}
_M = "|".join(sorted(MONTHS, key=len, reverse=True))
DATE_RES = [
    (re.compile(r"\b(\d{4})-(\d{2})-(\d{2})(?:[T ]\d{2}:\d{2})?"), lambda m: (int(m[1]), int(m[2]), int(m[3]))),
    (re.compile(rf"\b({_M})\.? (\d{{1,2}})(?:st|nd|rd|th)?(?:,? (\d{{4}}))?\b", re.I),
     lambda m: (int(m[3]) if m[3] else None, MONTHS[m[1].lower()], int(m[2]))),
    (re.compile(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?(?: of)? ({_M})\.?(?:,? (\d{{4}}))?\b", re.I),
     lambda m: (int(m[3]) if m[3] else None, MONTHS[m[2].lower()], int(m[1]))),
    (re.compile(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{4}))?\b"),
     lambda m: (int(m[3]) if m[3] else None, int(m[1]), int(m[2]))),
]
TIME_RE = re.compile(r"\b(\d{1,2})(?::(\d{2}))?\s*([ap])\.?m\b\.?", re.I)
URL_RE = re.compile(r"https?://[^\s)>\]]+", re.I)
NUM_RE = re.compile(r"(?<![\w.])\$?(\d[\d,]*(?:\.\d+)?)\s*(%|k\b|K\b)?")
NAME_RE = re.compile(r"\b[A-Z][a-z]+(?:[ -][A-Z][a-z]+)+\b")
TITLE_WORDS = set("The A An Our We Use Uses Add Keep This That It They Project Team".split())


# -- reading what was pasted ------------------------------------------------


@functools.lru_cache
def schema() -> dict:
    return json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))


def parse(raw: Any) -> dict:
    """Accept a dict or pasted text, including a fenced block with chat around it."""
    if isinstance(raw, dict):
        data = raw
        if len(json.dumps(raw)) > MAX_BYTES:
            raise NotebookError("the export is larger than 1 MB.")
    else:
        if not isinstance(raw, str) or not raw.strip():
            raise NotebookError("paste the JSON the AI gave you.")
        if len(raw.encode()) > MAX_BYTES:
            raise NotebookError("the export is larger than 1 MB.")
        start, end = raw.find("{"), raw.rfind("}")
        if start < 0 or end <= start:
            raise NotebookError("no JSON object found. Paste the whole reply, from { to }.")
        try:
            data = json.loads(raw[start : end + 1])
        except json.JSONDecodeError as exc:
            raise NotebookError(
                f"the JSON is broken at line {exc.lineno}, column {exc.colno}: {exc.msg}. "
                "Ask the AI to output it again.") from exc
        except RecursionError as exc:
            raise NotebookError("the JSON is nested too deeply.") from exc
    try:
        errors = sorted(jsonschema.Draft202012Validator(schema()).iter_errors(data),
                        key=lambda e: [str(p) for p in e.absolute_path])
    except RecursionError as exc:
        raise NotebookError("the JSON is nested too deeply.") from exc
    if errors:
        shown = []
        for e in errors[:3]:
            where = "/".join(str(p) for p in e.absolute_path) or "top level"
            shown.append(f"{where}: {e.message[:160]}")
        more = f" ({len(errors) - 3} more problems)" if len(errors) > 3 else ""
        raise NotebookError("this does not match export schema 1.0. " + "; ".join(shown) + more)
    return data


# -- comparing two statements -------------------------------------------------


def _stem(word: str) -> str:
    for suffix in ("ations", "ation", "ingly", "ings", "ing", "edly", "ies", "ied", "ed", "es", "s", "ly"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            word = word[: -len(suffix)]
            return word + "y" if suffix in ("ies", "ied") else word
    return word


def dates_in(text: str) -> set[tuple]:
    found = set()
    for pattern, build in DATE_RES:
        for m in pattern.finditer(text):
            y, mo, d = build(m)
            if 1 <= mo <= 12 and 1 <= d <= 31:
                found.add((y, mo, d))
    return found


def times_in(text: str) -> set[tuple]:
    out = set()
    for h, m, ap in TIME_RE.findall(text):
        out.add(((int(h) % 12) + (12 if ap.lower() == "p" else 0), int(m or 0)))
    for h, m in re.findall(r"\d{4}-\d{2}-\d{2}[T ](\d{2}):(\d{2})", text):
        out.add((int(h), int(m)))
    return out


def _strip_dates(text: str) -> str:
    for pattern, _ in DATE_RES:
        text = pattern.sub(" ", text)
    return TIME_RE.sub(" ", text)


def numbers_in(text: str) -> set[float]:
    text = _strip_dates(URL_RE.sub(" ", text))
    out = set()
    for num, unit in NUM_RE.findall(text):
        value = float(num.replace(",", "")) * (1000 if unit in ("k", "K") else 1)
        out.add(value)
    for word in re.findall(r"[a-z]+", text.lower()):
        if word in WORD_NUM and word != "one":
            out.add(float(WORD_NUM[word]))
    return out


def word_list(text: str) -> list[str]:
    text = _strip_dates(URL_RE.sub(" ", text)).lower().replace("’", "'")
    words = re.findall(r"[a-z][a-z'+#-]*", text)
    stems = [_stem(w.strip("'-")) for w in words if w not in STOP and w not in WORD_NUM and len(w) > 1]
    return [w for w in stems if w]


def words_in(text: str) -> set[str]:
    return set(word_list(text))


def negated(text: str) -> bool:
    low = " " + re.sub(r"[^a-z']+", " ", text.lower().replace("’", "'")) + " "
    return any(f" {w} " in low for w in NEGATION)


def urls_in(text: str) -> set[str]:
    return {u.rstrip(".,/").lower() for u in URL_RE.findall(text)}


def names_in(text: str) -> set[str]:
    out = set()
    for name in NAME_RE.findall(text):
        parts = [p for p in re.split(r"[ -]", name) if p not in TITLE_WORDS]
        if len(parts) >= 2:
            out.add(" ".join(parts).lower())
    return out


ROUTE_RE = re.compile(r"\bfrom (?:the )?(.{3,40}?) to (?:the )?(.{3,40}?)(?= (?:along|via|by|on|at|in|with|about)\b|[,.;]|$)", re.I)


def swapped_direction(a: str, b: str) -> bool:
    """'from X to Y' against 'from Y to X': the same words, the opposite meaning."""
    x, y = ROUTE_RE.search(a), ROUTE_RE.search(b)
    if not x or not y:
        return False
    x1, x2, y1, y2 = (words_in(t) for t in (x[1], x[2], y[1], y[2]))

    def part(a: set, b: set) -> float:
        return len(a & b) / min(len(a), len(b)) if a and b else 0.0

    return part(x1, y2) > part(x1, y1) and part(x2, y1) > part(x2, y2)


def _both_have_extra(a: set, b: set) -> bool:
    """Each side states a value the other does not. Sharing one value is not agreement:
    'budget 9,100 with a 5,000 grant' and 'budget 8,400 with a 5,000 grant' disagree."""
    return bool(a - b) and bool(b - a)


def _same_date(a: set[tuple], b: set[tuple]) -> bool:
    return any(x[1:] == y[1:] and (None in (x[0], y[0]) or x[0] == y[0]) for x in a for y in b)


class Statement:
    """One entry or one imported fact, with everything we compare already pulled out."""

    def __init__(self, row: dict):
        self.row = row
        self.kind = row["kind"]
        self.text = row["text"]
        full = " ".join(filter(None, (row.get("date"), row["text"])))
        # digits count in a key: 'milestone 1' is not 'milestone 2'
        self.key = " ".join(sorted(_stem(w) for w in re.findall(r"\w+", row["key"].lower()) if w not in STOP)) if row.get("key") else ""
        self.order = word_list(row["text"])
        self.words = set(self.order)
        self.dates = dates_in(full)
        self.times = times_in(full)
        self.numbers = numbers_in(row["text"])
        self.urls = urls_in(row["text"])
        self.names = names_in(row["text"])
        first = next((n for n in NAME_RE.findall(row["text"]) if n.split()[0] not in TITLE_WORDS), "")
        self.lead_name = re.sub("-", " ", first).lower()
        self.neg = negated(row["text"])


def _own_name(names: tuple[str, ...]) -> re.Pattern | None:
    """The project's name however it is punctuated, with a 'the' in front and an 's behind."""
    alts = [r"[\W_]+".join(map(re.escape, re.findall(r"\w+", n))) for n in names if len(re.findall(r"\w+", n)) >= 2]
    if not alts:
        return None  # one common word, like 'Garden', is too likely to mean the thing itself
    return re.compile(r"(?:\b(?:the|my|our)\s+)?[\"'\u201c]?\b(?:" + "|".join(sorted(alts, key=len, reverse=True)) + r")\b[\"'\u201d]?(?:['\u2019]s)?", re.I)


@functools.lru_cache(maxsize=20000)
def _statement(kind: str, text: str, key: str | None, date: str | None, names: tuple[str, ...] = ()) -> Statement:
    own = _own_name(names)
    if own:  # an AI repeats the name in every claim, which makes unrelated claims look alike
        short = " ".join(own.sub(" ", text).split())
        if len(words_in(short)) >= 2:
            text = short
    return Statement({"kind": kind, "text": text, "key": key, "date": date})


def statement(row: dict, names: tuple[str, ...] = ()) -> Statement:
    """Reading a sentence is the slow part, so each one is read once per process."""
    return _statement(row["kind"], row["text"], row.get("key"), row.get("date"), names)


def similarity(a: Statement, b: Statement) -> float:
    if not a.words or not b.words:
        return 1.0 if a.text.strip().lower() == b.text.strip().lower() else 0.0
    shared = len(a.words & b.words)
    jaccard = shared / len(a.words | b.words)
    contain = shared / min(len(a.words), len(b.words))
    if min(len(a.words), len(b.words)) < 3:
        contain = jaccard  # a two-word entry is contained in almost anything
    order = 0.0
    if jaccard >= 0.3:  # letter-by-letter comparison is slow, and pointless without shared words
        match = SequenceMatcher(None, a.text.lower(), b.text.lower())
        if match.real_quick_ratio() > 0.8 and match.quick_ratio() > 0.8:
            order = match.ratio()
    return round(max(0.5 * jaccard + 0.5 * contain, order if order > 0.8 else 0.0), 3)


def disagreements(a: Statement, b: Statement) -> list[str]:
    """Values both sides state, and state differently."""
    out = []
    if a.dates and b.dates and not _same_date(a.dates, b.dates):
        out.append("the date differs")
    elif a.times and b.times and not (a.times & b.times):
        out.append("the time differs")
    if _both_have_extra(a.numbers, b.numbers):
        out.append("a number differs")
    if _both_have_extra(a.names, b.names):
        out.append("a name differs")
    if swapped_direction(a.text, b.text):
        out.append("the direction is reversed")
    if a.urls and b.urls and not (a.urls & b.urls):
        out.append("the link differs")
    if a.neg != b.neg:
        out.append("one of them is negated")
    return out


def _one_word_swap(a: Statement, b: Statement) -> bool:
    """'before the eval' against 'after the eval', 'random effect' against 'fixed effect': one or
    two words traded for others in an otherwise shared sentence. Could be a synonym. The user decides."""
    shared = len(a.words & b.words)
    if shared < 2 or not (a.words - b.words and b.words - a.words):
        return False
    swaps = [(i2 - i1, j2 - j1) for op, i1, i2, j1, j2 in
             SequenceMatcher(None, a.order, b.order, autojunk=False).get_opcodes() if op == "replace"]
    # traded in place, not added in one spot and dropped in another
    return bool(swaps) and all(x == y and x <= 2 for x, y in swaps) and sum(x for x, _ in swaps) <= shared / 2


def compare(fact: Statement, entry: Statement) -> tuple[str | None, float, str]:
    """(classification or None, strength, reason) for one fact against one entry."""
    same_kind = fact.kind == entry.kind
    same_key = bool(fact.key) and fact.key == entry.key
    same_url = bool(fact.urls & entry.urls)
    if not (fact.words & entry.words or same_key or same_url or (same_kind and fact.kind in SINGLETONS)):
        return None, 0.0, ""
    sim = similarity(fact, entry)
    diffs = disagreements(fact, entry)

    if same_url and same_kind and fact.kind == "link":
        return "duplicate", max(sim, 0.9), "same link"
    if same_key:
        if diffs:
            return "conflict", 0.95, f"same key '{fact.row['key']}', but {' and '.join(diffs)}"
        if _one_word_swap(fact, entry):
            return "conflict", 0.93, f"same key '{fact.row['key']}', but a word differs"
        if sim >= 0.45 or (fact.dates and _same_date(fact.dates, entry.dates)):
            return "duplicate", 0.95, f"same key '{fact.row['key']}' and same value"
        return "conflict", 0.9, f"same key '{fact.row['key']}', but the wording does not match"
    if same_kind and fact.kind in SINGLETONS:
        if sim >= 0.5 and not diffs:
            return "duplicate", 0.9, f"says the same as the current {fact.kind}"
        return "conflict", 0.6, f"the notebook already has a different {fact.kind}"

    if same_kind and fact.kind == "person":
        # the first name is the person; later ones are usually places or groups
        shared = fact.lead_name and (fact.lead_name in entry.names or entry.lead_name in fact.names)
        if shared:
            if sim >= 0.7 and not diffs:
                return "duplicate", sim, "same person, same role"
            return "conflict", max(sim, 0.7), "same person, described differently"
        rest = (fact.words & entry.words) - set(f"{fact.lead_name} {entry.lead_name}".split())
        if fact.lead_name and entry.lead_name and len(rest) >= 2 and sim >= 0.3:
            return "conflict", 0.6, "same role, different person"
        return None, sim, ""

    if sim >= 0.7 and not diffs:
        only_a, only_b = fact.words - entry.words, entry.words - fact.words
        if fact.kind == entry.kind == "decision" and only_a and only_b:
            return "conflict", sim, "nearly the same decision, with a different choice"
        if _one_word_swap(fact, entry):
            return "conflict", sim, "nearly the same wording, but a word differs"
        return "duplicate", sim, "says the same thing"
    if diffs and sim >= (0.45 if same_kind else 0.6):
        return "conflict", sim, "same subject, but " + " and ".join(diffs)
    if same_kind and fact.kind == "decision" and sim >= 0.45:
        return "conflict", sim, "a different choice on the same subject"
    if fact.dates and _same_date(fact.dates, entry.dates) and not diffs and sim >= 0.4 and same_kind:
        return "duplicate", sim, "same subject and same date"
    return None, sim, ""


def evidence_flags(fact: dict, known: list[Statement], names: tuple[str, ...] = ()) -> list[str]:
    """Why a claim deserves a look. These say 'check this', never 'this is false'."""
    flags = []
    ev = fact.get("evidence") or {}
    etype, detail = ev.get("type"), (ev.get("detail") or "").strip()
    if not ev:
        flags.append("no evidence given")
    elif etype in ("inferred", "unknown"):
        flags.append(f"evidence is {etype}")
    elif not detail:
        flags.append("evidence has no detail")
    if fact["confidence"] == "low":
        flags.append("low confidence")
    if not known:
        return flags  # an empty notebook has seen nothing, and a warning on every line warns about none of them
    s = statement(fact, names)
    known_numbers = set().union(*(k.numbers for k in known))
    known_urls = set().union(*(k.urls for k in known))
    known_text = " ".join(k.text.lower() for k in known)
    if s.numbers - known_numbers:
        flags.append("a number the notebook has not seen")
    if s.urls - known_urls:
        flags.append("a link the notebook has not seen")
    if any(n not in known_text for n in s.names):
        flags.append("a name the notebook has not seen")
    if s.kind == "deadline" and s.dates and not any(_same_date(s.dates, k.dates) for k in known):
        flags.append("a date the notebook has not seen")  # a wrong deadline does the most harm
    return flags


STRONG_FLAGS = ("no evidence", "evidence is", "evidence has no detail", "low confidence")


def is_strong(flag: str) -> bool:
    return any(s in flag for s in STRONG_FLAGS)


def _features(s: Statement) -> set:
    out: set = set(s.words) | {("n", n) for n in s.numbers} | {("d", d[1:]) for d in s.dates}
    return out | ({("k", s.key)} if s.key else set())


NEARBY = 0.3


def nearest(target: Statement, known: list[Statement], entries: list[dict]) -> tuple[float, dict | None]:
    """The closest entry even when we cannot say how it relates. Rare words count for more.

    This is a safety net. Word matching misses heavy paraphrase, so anything with a close
    neighbor is shown next to that neighbor and left out of 'add all'."""
    feats = [_features(k) for k in known]
    mine = _features(target)
    df: dict = {}
    for f in [*feats, mine]:
        for x in f:
            df[x] = df.get(x, 0) + 1
    weight = {x: math.log(1 + (len(known) + 1) / n) for x, n in df.items()}
    best, row = 0.0, None
    for entry_row, f in zip(entries, feats):
        shared = mine & f
        if not shared:
            continue
        total = min(sum(weight[x] for x in mine), sum(weight[x] for x in f))
        score = sum(weight[x] for x in shared) / total if total else 0.0
        if len(shared) >= 2 and score > best:
            best, row = score, entry_row
    return round(best, 3), row


CLOSE_DAYS = 7


def _close_deadline(fact: dict, entries: list[dict]) -> dict | None:
    """The open deadline nearest in time, if it is within a week and not the same day. Word matching
    cannot tell that 'the talk' is 'Final presentation', but two dates a day apart deserve a look."""
    when = fact.get("date")
    if not when or fact["kind"] not in ("deadline", "event"):
        return None
    if fact["kind"] == "event" and when[:10] < today():  # something that already happened is not a rival date
        return None
    mine, best = Date.fromisoformat(when[:10]), None
    dated = [(abs((Date.fromisoformat(e["date"][:10]) - mine).days), e) for e in entries
             if e["kind"] == "deadline" and e.get("date") and e.get("state") == "active"]
    if any(gap == 0 for gap, _ in dated):
        return None  # that day is a deadline here too
    for gap, e in dated:
        if gap <= CLOSE_DAYS and (best is None or gap < best[0]):
            best = (gap, e)
    return best[1] if best else None


def _proper(text: str) -> set[str]:
    """Capitalized words that are not just the start of a sentence."""
    return {w.lower() for w in re.findall(r"(?<![.!?]\s)(?<!^)\b[A-Z][\w'-]+", text)} - {w.lower() for w in TITLE_WORDS} - set(MONTHS)


def _separate_subjects(a: Statement, b: Statement) -> bool:
    """'The Illinois application is due...' and 'The Michigan application is due...', from one list.
    An AI that lists both is telling us about two things."""
    x, y = _proper(a.text), _proper(b.text)
    return bool(x - y and y - x)


def classify(fact: dict, entries: list[dict], names: tuple[str, ...] = ()) -> dict:
    known = [statement(e, names) for e in entries]
    target = statement(fact, names)
    best = None
    for k, entry_row in zip(known, entries):
        label, strength, reason = compare(target, k)
        if not label:
            continue
        if label == "conflict" and fact.get("import_id") and entry_row.get("import_id") == fact["import_id"] \
                and not (target.key and target.key == k.key) and target.kind not in SINGLETONS and _separate_subjects(target, k):
            continue
        # an exact restatement beats a looser conflict; otherwise conflict wins ties
        rank = (strength + (0.05 if label == "conflict" else 0), label == "conflict")
        if best is None or rank > best[0]:
            best = (rank, label, strength, reason, entry_row)
    # claims from one export cannot vouch for each other, and their likeness to each other is on screen already
    outside = [e for e in entries if not fact.get("import_id") or e.get("import_id") != fact["import_id"]]
    others = [statement(e, names) for e in outside]
    out = {"flags": evidence_flags(fact, others, names), "classification": "new", "similarity": None,
           "reason": "nothing in the notebook matches", "matched": None, "near": None}
    if best:
        _, label, strength, reason, row = best
        out.update(classification=label, similarity=strength, reason=reason, matched=row)
    else:
        score, row = nearest(target, others, outside)
        rival = _close_deadline(fact, outside)
        if rival:
            out.update(near=rival, reason="a different date, close to a deadline you have")
            out["flags"] = [*out["flags"], "close to something the notebook says"]
        elif row and score >= NEARBY:
            out.update(near=row, similarity=score, reason="close to an entry, but not clearly the same or different")
            out["flags"] = [*out["flags"], "close to something the notebook says"]
    return out


# -- the import itself --------------------------------------------------------


class AlreadyImported(NotebookError):
    def __init__(self, import_id: str, message: str):
        super().__init__(message)
        self.import_id = import_id


def _whole_characters(value: Any) -> Any:
    """JSON can carry half of a surrogate pair, which no file or database can store."""
    if isinstance(value, str):
        return "".join(ch for ch in value if not 0xD800 <= ord(ch) <= 0xDFFF)
    if isinstance(value, list):
        return [_whole_characters(v) for v in value]
    if isinstance(value, dict):
        return {_whole_characters(k): _whole_characters(v) for k, v in value.items()}
    return value


def _identical(fact: dict, entry: dict) -> bool:
    """Word for word the same, small words included. Only these are safe to fold away:
    'opt in to' and 'opt out of' differ only in words the comparison ignores."""
    a, b = statement(fact), statement(entry)
    return re.findall(r"\w+", fact["text"].lower()) == re.findall(r"\w+", entry["text"].lower()) and (
        not a.dates or not b.dates or _same_date(a.dates, b.dates))


class Imports:
    def __init__(self, nb: Notebook):
        self.nb = nb
        self._cache: dict[tuple, dict] = {}

    def _names(self, project_id: str) -> tuple[str, ...]:
        """Only the name in the notebook. One from the export could be chosen to hide words from the check."""
        return (self.nb.project(project_id)["name"],)

    def _classify(self, fact: dict, entries: list[dict], stamp: tuple, names: tuple[str, ...]) -> dict:
        """Classification depends only on the fact and the project's entries, so reuse it until they change."""
        key = (fact["id"], stamp)
        if key not in self._cache:
            if len(self._cache) > 20000:
                self._cache.clear()
            self._cache[key] = classify(fact, entries, names)
        return self._cache[key]

    def run(self, raw: Any, *, project: str | None = None, via: str = "app") -> dict:
        data = _whole_characters(parse(raw))
        project_id = self.nb.resolve_project(project or data["project"])
        canonical = json.dumps(data, sort_keys=True, ensure_ascii=False)
        sha = hashlib.sha256(canonical.encode()).hexdigest()
        entries = self.nb.entries(project_id, include_done=True)
        import_id = new_id("i")
        names = self._names(project_id)
        facts = []
        for idx, raw_fact in enumerate(data["facts"]):
            fact = {
                "kind": raw_fact["kind"],
                "text": clean_text(raw_fact["text"], f"fact {idx} text"),
                "why": clean_text(raw_fact.get("why"), "why", required=False),
                "key": clean_line(raw_fact.get("key"), "key", required=False, limit=80),
                "date": clean_date(raw_fact.get("date")),
                "confidence": raw_fact["confidence"],
                "evidence": raw_fact.get("evidence"),
            }
            facts.append({**fact, **classify(fact, entries, names)})
        with self.nb.tx() as conn:
            seen = conn.execute("SELECT id, created_at FROM imports WHERE project_id=? AND sha256=?",
                                (project_id, sha)).fetchone()
            if seen:
                raise AlreadyImported(seen["id"], f"this exact export was already imported as {seen['id']} "
                                                  f"on {local_date(seen['created_at'])}.")
            conn.execute("INSERT INTO imports VALUES (?,?,?,?,?,?,?,?)",
                         (import_id, project_id, data["ai"], data["schema_version"],
                          json.dumps(data, ensure_ascii=False), sha, clean_via(via), now()))
            for idx, f in enumerate(facts):
                m = f["matched"] or {}
                conn.execute(
                    "INSERT INTO import_facts VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (f"{import_id}-{idx}", import_id, idx, f["kind"], f["text"], f["why"], f["key"],
                     f["date"], f["confidence"], json.dumps(f["evidence"]) if f["evidence"] else None,
                     f["classification"], json.dumps(f["flags"]), m.get("entry_id"), m.get("version"),
                     f["similarity"], f["reason"]))
        self.nb.sync_mirror(project_id)
        return {"import_id": import_id, "project": project_id, "ai": data["ai"],
                "name_mismatch": data["project"] if project and not self._same_name(data["project"], project_id) else None,
                **self.counts(import_id)}

    def _same_name(self, name: str, project_id: str) -> bool:
        try:
            return self.nb.resolve_project(name) == project_id
        except NotebookError:
            return False

    def imports(self, project: str | None = None) -> list[dict]:
        sql, args = "SELECT * FROM imports", []
        if project:
            sql, args = sql + " WHERE project_id=?", [self.nb.resolve_project(project)]
        with self.nb.read() as conn:
            rows = [dict(r) for r in conn.execute(sql + " ORDER BY created_at DESC, id", args)]
        return [{**r, **self.counts(r["id"])} for r in rows]

    def get(self, import_id: str) -> dict:
        with self.nb.read() as conn:
            row = conn.execute("SELECT * FROM imports WHERE id=?", (import_id,)).fetchone()
        if not row:
            raise NotebookError(f"no import '{import_id}'.")
        return dict(row)

    def facts(self, import_id: str, only: str | None = None) -> list[dict]:
        """Facts with their current state. Undecided ones are compared again with the notebook as
        it is now, because accepting one fact can turn the next one into a duplicate or conflict."""
        info = self.get(import_id)
        with self.nb.read() as conn:
            rows = [dict(r) for r in conn.execute(
                "SELECT * FROM import_facts WHERE import_id=? AND (? IS NULL OR id=?) ORDER BY idx",
                (import_id, only, only))]
            actions = {r["fact_id"]: dict(r) for r in conn.execute(
                "SELECT a.* FROM review_actions a JOIN import_facts f ON f.id=a.fact_id "
                "WHERE f.import_id=? ORDER BY a.row_id", (import_id,))}
        live = self.nb.entries(info["project_id"], include_done=True)
        stamp = (str(self.nb.path), len(live), max((e["row_id"] for e in live), default=0),
                 live[0]["created_at"] if live else "")
        names = self._names(info["project_id"])
        out = []
        for row in rows:
            row["evidence"] = json.loads(row["evidence"]) if row["evidence"] else None
            row["flags"] = json.loads(row["flags"])
            row["first_classification"] = row["classification"]
            row["action"] = actions.get(row["id"])
            row["project_id"], row["ai"] = info["project_id"], info["ai"]
            row["matched"] = row["near"] = None
            if row["action"] is None:
                row.update(self._classify(row, live, stamp, names))
            elif row["matched_entry_id"]:
                row["matched"] = next(
                    (v for v in self.nb.entry_history(row["matched_entry_id"])
                     if v["version"] == row["matched_version"]), None)
            row["shown"] = f"{row['matched']['entry_id']}@{row['matched']['version']}" if row["matched"] else ""
            row["exact"] = row["classification"] == "duplicate" and bool(row["matched"]) and _identical(row, row["matched"])
            row["clean"] = row["classification"] == "new" and not row["flags"]
            row["needs_review"] = row["action"] is None and row["classification"] != "duplicate"
            out.append(row)
        return out

    def counts(self, import_id: str) -> dict:
        facts = self.facts(import_id)
        return {
            "facts": len(facts),
            "new": sum(f["classification"] == "new" for f in facts),
            "duplicate": sum(f["classification"] == "duplicate" for f in facts),
            "conflict": sum(f["classification"] == "conflict" for f in facts),
            "flagged": sum(bool(f["flags"]) and f["classification"] != "duplicate" for f in facts),
            "clean": sum(f["clean"] and f["action"] is None for f in facts),
            "waiting": sum(f["needs_review"] for f in facts),
        }

    def open_imports(self, project: str | None = None) -> list[str]:
        """Imports with a claim still waiting, or one filed as known that nobody has looked at and is not identical."""
        return [i for i in self._ids(project)
                if any(f["needs_review"] or (f["classification"] == "duplicate" and not f["exact"] and not f["action"])
                       for f in self.facts(i))]

    def queue(self, project: str | None = None) -> list[dict]:
        order = {"conflict": 0, "new": 1}
        rows = [f for i in self._ids(project) for f in self.facts(i) if f["needs_review"]]
        return sorted(rows, key=lambda f: (order[f["classification"]], not f["flags"]))

    def _ids(self, project: str | None) -> list[str]:
        sql, args = "SELECT id FROM imports", []
        if project:
            sql, args = sql + " WHERE project_id=?", [self.nb.resolve_project(project)]
        with self.nb.read() as conn:
            return [r["id"] for r in conn.execute(sql + " ORDER BY created_at, id", args)]

    def fact(self, fact_id: str) -> dict:
        import_id = fact_id.rsplit("-", 1)[0]
        found = self.facts(import_id, only=fact_id)
        if found:
            return found[0]
        raise NotebookError(f"no imported fact '{fact_id}'.")

    # -- user choices (not reachable over MCP) ------------------------------

    def resolve(self, fact_id: str, action: str, *, text: str | None = None, date: str | None = None,
                note: str | None = None, actor: str = "user", shown: str | None = None, sync: bool = True) -> dict:
        """Record the user's choice. `shown` is the entry@version the page displayed next to the claim.
        If the notebook has moved on since, refuse, so a click never decides something unseen."""
        if action not in ACTIONS:
            raise NotebookError(f"action must be one of: {', '.join(ACTIONS)}.")
        fact = self.fact(fact_id)
        if fact["action"]:
            raise NotebookError(f"already decided: {fact['action']['action']}.")
        if action in ("use_import", "use_date", "keep_notebook") and not fact["matched"]:
            raise NotebookError(f"'{action}' needs a matching notebook entry. Use accept or reject.")
        if action == "accept" and fact["classification"] == "conflict":
            raise NotebookError("this conflicts with the notebook. Choose use_import, keep_notebook or keep_both.")
        if shown is not None and shown != fact["shown"]:
            raise NotebookError("the notebook changed after this page was loaded. Look at the claim again.")
        if action == "use_date" and not fact["date"]:
            raise NotebookError("the import gives no date.")
        if action == "keep_both" and fact["kind"] in SINGLETONS:
            raise NotebookError(f"a project has one {fact['kind']}. Keep yours or use the imported one.")
        source = fact["ai"] if fact["ai"] in ("chatgpt", "claude", "gemini", "codex") else "import"
        new_text = text if text and text.strip() else fact["text"]
        new_date = date if date else fact["date"]
        if action == "use_import":
            new_date = new_date or fact["matched"]["date"]  # leaving a date out is not the same as saying there is none
            if fact["classification"] == "duplicate" and not fact["why"]:
                fact["why"] = fact["matched"]["why"]
        fields = dict(why=fact["why"], date=clean_date(new_date), source=source, via="import",
                      import_id=fact["import_id"])
        new_text = clean_text(new_text, "text")
        matched, entry_id = fact["matched"], None
        with self.nb.tx() as conn:  # the choice and its effect are one transaction, so a double click cannot act twice
            if conn.execute("SELECT 1 FROM review_actions WHERE fact_id=?", (fact_id,)).fetchone():
                raise NotebookError("already decided.")
            if matched:
                row = conn.execute("SELECT MAX(version) AS v FROM entries WHERE entry_id=?",
                                   (matched["entry_id"],)).fetchone()
                if row["v"] != matched["version"]:
                    raise NotebookError("the notebook changed while you were deciding. Look at the claim again.")
            if action in ("accept", "keep_both"):
                entry_id = self.nb._insert(conn, fact["project_id"], fact["kind"], new_text, key=fact["key"], **fields)
            elif action == "use_import":
                entry_id = self.nb._insert(conn, fact["project_id"], matched["kind"], new_text,
                                           key=fact["key"] or matched["key"], entry_id=matched["entry_id"], **fields)
            elif action == "use_date":  # only the date moves; the words, the reason and a known time stay
                old, new = matched["date"] or "", fact["date"]
                when = new + old[10:] if "T" not in new and "T" in old else new
                entry_id = self.nb._insert(conn, fact["project_id"], matched["kind"], matched["text"], why=matched["why"],
                                           key=matched["key"], date=when, source=source, via="import",
                                           import_id=fact["import_id"], entry_id=matched["entry_id"])
            elif action == "keep_notebook":
                entry_id = matched["entry_id"]
            conn.execute("INSERT INTO review_actions(fact_id,action,entry_id,actor,note,created_at) "
                         "VALUES (?,?,?,?,?,?)", (fact_id, action, entry_id, actor, note, now()))
        if sync:
            self.nb.sync_mirror(fact["project_id"])
        return self.fact(fact_id)

    def accept_clean(self, import_id: str, ids: list[str] | None = None) -> int:
        """Accept new, unflagged facts. With `ids`, only the ones the page listed. Each is checked again,
        since accepting one changes the next."""
        done = 0
        wanted = [f["id"] for f in self.facts(import_id) if f["clean"] and not f["action"]]
        try:
            for fact_id in wanted:
                if ids is not None and fact_id not in ids:
                    continue
                fact = self.fact(fact_id)
                if fact["clean"] and not fact["action"]:
                    try:
                        self.resolve(fact_id, "accept", sync=False)
                        done += 1
                    except NotebookError:
                        continue  # decided in another tab a moment ago
        finally:  # the files are written once, not once per claim
            if done:
                self.nb.sync_mirror(self.get(import_id)["project_id"])
        return done
