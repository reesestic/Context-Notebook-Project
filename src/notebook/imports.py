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
DECIDED = {"accept": "added it", "use_import": "used the import", "use_date": "used its date", "keep_notebook": "kept yours",
           "keep_both": "kept both", "reject": "skipped it"}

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
    (re.compile(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b"), lambda m: (int(m[3]), int(m[1]), int(m[2]))),
    (re.compile(r"(?:\b(?:on|by|due|before|until|after|from|through)\s+|^)(\d{1,2})/(\d{1,2})\b(?!/)(?!\s+of\b)", re.I),
     lambda m: (None, int(m[1]), int(m[2]))),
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


@functools.lru_cache(maxsize=300_000)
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
    if fact["kind"] == "deadline" and not fact.get("date"):
        flags.append("a deadline with no date")
    if not known:
        return flags  # an empty notebook has seen nothing, and a warning on every line warns about none of them
    s = statement(fact, names)
    known_numbers = set().union(*(k.numbers for k in known))
    known_urls = set().union(*(k.urls for k in known))
    known_text = " ".join([*(k.text.lower() for k in known), *(n.lower() for n in names)])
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
    return set(_feature_list(s))


@functools.lru_cache(maxsize=20000)
def _feature_list(s: Statement) -> frozenset:
    out: set = set(s.words) | {("n", n) for n in s.numbers} | {("d", d[1:]) for d in s.dates}
    return frozenset(out | ({("k", s.key)} if s.key else set()) | {("u", u) for u in s.urls})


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


# One occasion in different words, words that say nothing about which occasion, and words that make it
# a different one. Used only for two dated things whose days already meet.
ALIASES = {_stem(w): group.split()[0] for group in (
    "talk talks presentation present presenting demo pitch speech keynote",
    "launch launches release releases ship ships publish share debut rollout premiere") for w in group.split()}
GENERIC = {_stem(w) for w in (
    "project final due date day deadline plan planned schedule scheduled submit submission class meet meeting user users team "
    "first last new start end finish complete happen happens take place held monday tuesday wednesday thursday friday saturday sunday").split()}
QUALIFIERS = {_stem(w) for w in (
    "rehearse rehearsal practice dry prep prepare draft outline review feedback reminder register registration rsvp soft beta grand phase recap").split()}
PLAIN_TIMES = {(0, 0), (12, 0), (17, 0), (23, 0), (23, 59)}  # when people write a time to mean 'that day'
_NUMBERED = re.compile(r"\b([a-z]+)\s+#?(\d+)\b|\b(first|second|third|fourth|fifth)\s+([a-z]+)\b", re.I)


def _days(fact: dict) -> list[Date]:
    """The days from today on that a claim names: its date, or else every date in its words. With no year, the next one."""
    if fact.get("date"):
        found = [(int(fact["date"][:4]), int(fact["date"][5:7]), int(fact["date"][8:10]))]
    else:
        found = sorted(dates_in(fact["text"]), key=str)
    out, now_ = [], Date.fromisoformat(today())
    for year, month, day in found:
        for y in ([year] if year else [now_.year, now_.year + 1]):
            try:
                d = Date(y, month, day)
            except ValueError:
                continue
            if d >= now_:
                out.append(d)
                break
    return out


def _numbered(text: str) -> dict[str, str]:
    """'Homework 3' -> {'homework': '3'}"""
    return {_stem((m[1] or m[4]).lower()): (m[2] or m[3]).lower() for m in _NUMBERED.finditer(_strip_dates(text))
            if (m[1] or m[4]).lower() not in MONTHS}


def _subject(s: Statement, names: tuple[str, ...]) -> set[str]:
    words = set(s.words) | set(s.key.split())
    for name in names:
        words -= words_in(name)
    return {ALIASES.get(w, w) for w in words - GENERIC if not w.isdigit()}


def _share(a: Statement, b: Statement, names: tuple[str, ...]) -> float:
    """How much of the shorter one's subject the other one shares. 0 when something says they are two things:
    different names or numbers, a rehearsal and the talk, or a word of its own on each side ('Math exam' and
    'History exam' share a word, not a subject)."""
    x, y = _subject(a, names), _subject(b, names)
    if not x or not y or bool(x & QUALIFIERS) != bool(y & QUALIFIERS) or _separate_subjects(a, b):
        return 0.0
    if _other_word(a, b):
        return 1.0
    share = len(x & y) / min(len(x), len(y))
    if x - y and y - x and (len(x & y) < 2 or share < 0.75):
        return 0.0
    return share


def _other_word(a: Statement, b: Statement) -> bool:
    """One says 'talk' where the other says 'presentation'. That is the same occasion in other words."""
    mine, theirs = {w for w in a.words if w in ALIASES}, {w for w in b.words if w in ALIASES}
    return bool({ALIASES[w] for w in mine} & {ALIASES[w] for w in theirs}) and not mine & theirs


def _same_hour(a: Statement, b: Statement) -> bool:
    return bool((a.times & b.times) - PLAIN_TIMES)


def _dates_meet(a: Statement, b: Statement, gap: int, names: tuple[str, ...]) -> str:
    """'same' when two dated things, `gap` days apart, are one occasion by subject or hour. Else ''."""
    share = _share(a, b, names)
    clear = not _separate_subjects(a, b) and bool(_subject(a, names) & QUALIFIERS) == bool(_subject(b, names) & QUALIFIERS)
    hour = _same_hour(a, b) and clear
    if gap == 0:
        return "same" if share >= 0.5 or hour else ""
    return "same" if gap <= CLOSE_DAYS and (share >= 0.5 or (hour and gap == 1)) else ""


def _rival_date(fact: dict, target: Statement, entries: list[dict], names: tuple[str, ...]) -> tuple[str, str, dict] | None:
    """(label, reason, entry) when a day a claim names is, or is close to, the day of something we have.

    Word matching cannot tell that 'the talk' is 'Final presentation'. When the subject or the hour meets too, it
    is one occasion and the user picks one. When only the day meets it may be another thing, so the claim is held
    beside it and the user decides. Either way it is never one click away. Entries added from the same reply only
    count when the subject meets: a list of things due on one day is a list."""
    days = _days(fact)
    if not days:
        return None
    is_date = fact["kind"] in ("deadline", "event")
    dated = [e for e in entries if e.get("date") and (e["kind"] == "deadline" or (e["kind"] == "event" and e["date"][:10] >= today()))]
    best: tuple | None = None
    for day in days:
        for n, e in enumerate(dated):
            gap = abs((Date.fromisoformat(e["date"][:10]) - day).days)
            if e.get("state") != "active" and not (gap == 0 and e.get("state") == "done"):
                continue
            other, same_reply = statement(e, names), _sibling(fact, e)
            if not is_date:  # words, not a date slot: held when it names another day for the same thing
                if 0 < gap <= CLOSE_DAYS and _share(target, other, names) >= 0.5:
                    found = (2, gap, n, "near", "another day for something you have", e)
                else:
                    continue
            elif _dates_meet(target, other, gap, names):
                if len(days) > 1 or same_reply:  # two days named, or two things from one list: there is no one date to pick
                    found = (1, gap, n, "near", "another day for something you have", e)
                else:
                    found = (0, gap, n, "conflict", "same date, different words" if gap == 0 else "same occasion, but the date differs", e)
            elif _share(target, other, names) >= 0.5:
                found = (2, gap, n, "near", "another day for something you have", e)
            elif gap <= CLOSE_DAYS and not same_reply:
                found = (3, gap, n, "near", "the same day as something you have" if not gap else "a different date, close to something you have", e)
            else:
                continue
            if best is None or found[:3] < best[:3]:
                best = found
    return best[3:] if best else None


def _proper(text: str) -> set[str]:
    """Capitalized words that are not just the start of a sentence."""
    return {w.lower() for w in re.findall(r"(?<![.!?]\s)(?<!^)\b[A-Z][\w'-]+", text)} - {w.lower() for w in TITLE_WORDS} - set(MONTHS)


def _separate_subjects(a: Statement, b: Statement) -> bool:
    """'The Illinois application is due...' and 'The Michigan application is due...', or Homework 3 and Homework 4.
    Two names or two numbers for the same noun are two things."""
    x, y = _proper(a.text), _proper(b.text)
    if x - y and y - x:
        return True
    m, n = _numbered(a.text), _numbered(b.text)
    return any(m[noun] != n[noun] for noun in m.keys() & n.keys())


def _own_words(a: Statement, b: Statement, names: tuple[str, ...]) -> bool:
    x, y = _subject(a, names), _subject(b, names)
    return bool(x - y and y - x) and not _other_word(a, b) and (len(x & y) < 2 or len(x & y) / min(len(x), len(y)) < 0.75)


def compare_within(a: Statement, b: Statement) -> tuple[str | None, float, str]:
    """`compare`, for two claims from one reply. An AI that lists two of something means two things, so
    a second status is not a conflict in itself, and neither are deadlines for differently named things."""
    if a.kind == b.kind and a.kind in SINGLETONS:
        a, b = (_statement("note", x.text, x.row.get("key"), x.row.get("date")) for x in (a, b))
    label, strength, reason = compare(a, b)
    if label == "conflict" and not (a.key and a.key == b.key) and _separate_subjects(a, b):
        return None, 0.0, ""
    return label, strength, reason


def relation(a: dict, b: dict, names: tuple[str, ...]) -> tuple[str, str]:
    """How two undecided claims stand to each other: 'conflict' (both cannot be true), 'same' (nearly the same
    words), 'twice' (word for word), 'close' (dates that may be one occasion, or one thing as two kinds), or ''."""
    x, y = statement(a, names), statement(b, names)
    if _identical(a, b) or _identical(b, a):
        return "twice", "said twice"
    label, _, reason = (compare_within if a["import_id"] == b["import_id"] else compare)(x, y)
    if label == "conflict" and {a["kind"], b["kind"]} <= {"deadline", "event"} and not (x.key and x.key == y.key) \
            and (_separate_subjects(x, y) or _own_words(x, y, names)):
        label = None
    if label == "conflict":
        return "conflict", reason
    if label == "duplicate" and a["kind"] == b["kind"]:
        return "same", reason
    if label == "duplicate" and " ".join(a["text"].lower().split()).rstrip(".") == " ".join(b["text"].lower().split()).rstrip("."):
        return "close", "the same words as another item here"
    if {a["kind"], b["kind"]} & {"deadline", "event"}:
        for d in _days(a):
            for e in _days(b):
                gap = abs((d - e).days)
                both = {a["kind"], b["kind"]} <= {"deadline", "event"}
                if (both and (_dates_meet(x, y, gap, names) or (gap and _share(x, y, names) >= 0.5))) or (not both and gap and _share(x, y, names) >= 0.5):
                    return "close", "another item here gives a date for this"
    return "", ""


def classify(fact: dict, entries: list[dict], names: tuple[str, ...] = ()) -> dict:
    known = [statement(e, names) for e in entries]
    target = statement(fact, names)
    best = apart = None
    for k, entry_row in zip(known, entries):
        if _sibling(fact, entry_row):
            label, strength, reason = compare_within(target, k)
        else:
            label, strength, reason = compare(target, k)
        if not label:
            continue
        if (label == "conflict" or reason == "same subject and same date") and target.kind in ("deadline", "event") and k.kind in ("deadline", "event") \
                and not (target.key and target.key == k.key) and (_separate_subjects(target, k) or _own_words(target, k, names)):
            apart = apart or entry_row
            continue
        if label == "duplicate" and target.kind in ("deadline", "event") and len(target.dates) > 1 and k.dates \
                and not all(_same_date({d}, k.dates) for d in target.dates):
            apart = apart or entry_row  # 'moved from January 18 to January 25' is not a repeat of January 18
            continue
        # an exact restatement beats a looser conflict; otherwise conflict wins ties
        rank = (strength + (0.05 if label == "conflict" else 0), label == "conflict")
        if best is None or rank > best[0]:
            best = (rank, label, strength, reason, entry_row)
    # claims from one export cannot vouch for each other, and their likeness to each other is on screen already
    outside = [e for e in entries if not _sibling(fact, e)]
    others = [statement(e, names) for e in outside]
    out = {"flags": evidence_flags(fact, others, names), "classification": "new", "similarity": None,
           "reason": "nothing in the notebook matches", "matched": None, "near": None}
    if best:
        _, label, strength, reason, row = best
        out.update(classification=label, similarity=strength, reason=reason, matched=row)
        return out
    rival = _rival_date(fact, target, entries, names)
    if not rival and apart is not None and not _sibling(fact, apart):
        rival = ("near", "like something you have, for another name or number", apart)
    if rival and rival[0] == "conflict":
        out.update(classification="conflict", reason=rival[1], matched=rival[2])
        return out
    if target.kind == "link":  # a web address is only like another web address
        others, outside = [k for k in others if k.kind == "link"], [e for e in outside if e["kind"] == "link"]
    score, row = nearest(target, others, outside)
    if rival:
        out.update(near=rival[2], reason=rival[1])
    elif row and score >= NEARBY:
        out.update(near=row, similarity=score, reason="close to an entry, but not clearly the same or different")
    if out["near"]:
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
    """Word for word the same, and no reason the notebook does not have. Only these are safe to fold away:
    'opt in to' and 'opt out of' differ only in words the comparison ignores, and -5 is not 5."""
    def plain(text: str) -> str:
        return " ".join(text.lower().split()).rstrip(".")

    a, b = statement(fact), statement(entry)
    return (fact["kind"] == entry["kind"] and plain(fact["text"]) == plain(entry["text"])
            and (not fact.get("why") or plain(fact["why"]) == plain(entry.get("why") or ""))
            and all(_same_date({d}, b.dates) for d in a.dates) and a.times <= b.times)


def _sibling(fact: dict, entry: dict) -> bool:
    """Added from the same reply, and not touched since. An entry the user had before, or has edited since, is theirs,
    even when a later version of it came from this reply."""
    return bool(fact.get("import_id")) and entry.get("import_id") == fact["import_id"] and entry.get("version", 1) == 1


def their_date(fact: dict, entry: dict | None = None) -> str | None:
    """The day a dated claim gives: its date, or the last day in its words. With no year, the year that puts it
    closest to the entry it is compared with."""
    if fact.get("date") or (fact["kind"] not in ("deadline", "event") and (entry or {}).get("kind") != "deadline"):
        return fact.get("date")
    found = [(m.start(), build(m)) for pattern, build in DATE_RES for m in pattern.finditer(fact["text"])]
    found = [f for f in found if 1 <= f[1][1] <= 12 and 1 <= f[1][2] <= 31]
    if not found or (not entry and len({f[1] for f in found}) > 1):
        return None
    year, month, day = max(found)[1]
    mine = Date.fromisoformat(entry["date"][:10]) if entry and entry.get("date") else None
    if not year and not mine:
        return None
    days = []
    for y in ([year] if year else range(mine.year - 4, mine.year + 5)):
        try:
            days.append(Date(y, month, day))
        except ValueError:
            continue
    return min(days, key=lambda d: abs((d - mine).days) if mine else 0).isoformat() if days else None


class Imports:
    def __init__(self, nb: Notebook):
        self.nb = nb
        self._cache: dict[tuple, dict] = {}
        self._projects: dict[str, tuple] = {}

    def _names(self, project_id: str) -> tuple[str, ...]:
        """Only the name in the notebook. One from the export could be chosen to hide words from the check."""
        return (self.nb.project(project_id)["name"],)

    def _classify(self, fact: dict, entries: list[dict], stamp: tuple, names: tuple[str, ...]) -> dict:
        """Classification depends only on the fact and the project's entries, so reuse it until they change."""
        key = (fact["id"], stamp)
        if key not in self._cache:
            if len(self._cache) > 400_000:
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
            fact["date"] = fact["date"] or their_date(fact)  # 'due December 13, 2026' with no date of its own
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
        rows = self._project(self.get(import_id)["project_id"]).get(import_id, [])
        return [dict(row) for row in rows if only is None or row["id"] == only]

    def _project(self, project_id: str) -> dict[str, list[dict]]:
        """Every imported fact of a project, by import, judged together and kept until something changes.

        Each undecided claim is compared with every entry and with every other undecided claim, and looks fine
        only when nothing anywhere disagrees with it, so what looks fine can all be added together."""
        with self.nb.read() as conn:
            conn.execute("BEGIN")  # one snapshot: another process may be importing
            imports = [dict(r) for r in conn.execute("SELECT id, ai, via FROM imports WHERE project_id=? ORDER BY created_at, id", (project_id,))]
            stamp = (str(self.nb.path), today(), tuple(i["id"] for i in imports),
                     conn.execute("SELECT MAX(row_id), COUNT(*) FROM entries WHERE project_id=?", (project_id,)).fetchone()[:],
                     conn.execute("SELECT MAX(a.row_id), COUNT(*) FROM review_actions a JOIN import_facts f ON f.id=a.fact_id "
                                  "JOIN imports i ON i.id=f.import_id WHERE i.project_id=?", (project_id,)).fetchone()[:])
            kept = self._projects.get(project_id)
            if kept and kept[0] == stamp:
                return kept[1]
            facts = [dict(r) for r in conn.execute("SELECT f.* FROM import_facts f JOIN imports i ON i.id=f.import_id WHERE i.project_id=? "
                                                   "ORDER BY f.import_id, f.idx", (project_id,))]
            actions = {r["fact_id"]: dict(r) for r in conn.execute(
                "SELECT a.* FROM review_actions a JOIN import_facts f ON f.id=a.fact_id JOIN imports i ON i.id=f.import_id "
                "WHERE i.project_id=? ORDER BY a.row_id", (project_id,))}
            conn.execute("COMMIT")
        live, names = self.nb.entries(project_id, include_done=True), self._names(project_id)
        ai = {i["id"]: i["ai"] for i in imports}
        sent = {i["id"]: i["via"] for i in imports if i["via"] not in ("app", "cli", "eval", "seed")}
        of: dict[str, list[dict]] = {i["id"]: [] for i in imports}
        for row in facts:
            of[row["import_id"]].append(row)
        order = [r for i in imports for r in of[i["id"]]]
        for row in order:
            row["evidence"] = json.loads(row["evidence"]) if row["evidence"] else None
            row["flags"] = json.loads(row["flags"])
            row["action"] = actions.get(row["id"])
            row["project_id"], row["ai"], row["sent_by"] = project_id, ai[row["import_id"]], sent.get(row["import_id"], "")
            row["matched"] = row["near"] = row["rival"] = row["peer"] = None
            row["contested"] = row["exact"] = False
            if row["action"] is None:
                row.update(self._classify(row, live, stamp, names))
                if row["import_id"] in sent:  # nobody saw it on the way in, so its sources are that AI's word
                    row["flags"] = ["sent by a connected AI", *row["flags"]]
                row["exact"] = row["classification"] == "duplicate" and bool(row["matched"]) and _identical(row, row["matched"])
            elif row["matched_entry_id"]:
                row["matched"] = next((v for v in self.nb.entry_history(row["matched_entry_id"])
                                       if v["version"] == row["matched_version"]), None)
        self._compare_claims(order, names)
        live_slots = {e["kind"] for e in live if e["kind"] in SINGLETONS}
        slots = set(live_slots)
        for row in order:
            row["their_date"] = their_date(row, row["matched"])
            row["same_slot"] = bool(row["matched"]) and (row["kind"] == row["matched"]["kind"] or
                                                         {row["kind"], row["matched"]["kind"]} <= {"deadline", "event"})
            beside = row["matched"] or row["near"]  # what the page puts next to the claim
            other = row["rival"] or row["peer"]
            row["shown"] = f"{beside['entry_id']}@{beside['version']}" if beside else other["id"] if other else "nothing"
            row["clean"] = row["classification"] == "new" and not row["flags"] and not row["contested"] and not row["peer"]
            row["needs_review"] = row["action"] is None and row["classification"] != "duplicate"
            row["open"] = row["action"] is None and not row["exact"] and not row["contested"]  # still the user's to decide
            row["fine"] = row["open"] and row["clean"]
            row["as_kind"] = "note" if row["kind"] in SINGLETONS and row["kind"] in (slots if row["fine"] else live_slots) and not row["same_slot"] \
                else row["kind"]
            if row["fine"] and row["kind"] in SINGLETONS:
                slots.add(row["kind"])
        self._projects[project_id] = (stamp, of)
        return of

    def _compare_claims(self, rows: list[dict], names: tuple[str, ...]) -> None:
        """Two claims that cannot both be true go on one card, the later one's, whoever they come from. A third that
        disagrees with either gets a card too. A claim that disagrees with one already held against the notebook,
        or may be the same occasion as another, is held with it beside it."""
        decided = [r for r in rows if r["action"]]
        seen: list[dict] = []
        index: dict = {}
        for row in rows:
            if row["action"] or row["exact"]:
                continue
            mine = _features(statement(row, names))
            mine |= {("day",)} if _days(row) else set()  # only claims that share something are worth comparing
            mine |= {("kind", row["kind"])} if row["kind"] in SINGLETONS else set()
            if any(d["import_id"] == row["import_id"] and _identical(row, d) for d in decided):  # a second copy of one you decided
                row.update(classification="duplicate", exact=True, matched=None, near=None, reason="said twice")
                continue
            for n in sorted({n for x in mine for n in index.get(x, ())}):
                other = seen[n]
                label, reason = self._relation(row, other, names)
                if label == "twice":
                    if _identical(row, other):
                        row.update(classification="duplicate", exact=True, matched=None, near=None, rival=None, peer=None, reason=reason)
                        break
                    label = "same"
                if label in ("conflict", "same") and row["classification"] == "new" and other["classification"] == "new" and not row["rival"]:
                    row.update(classification="conflict", rival=other, near=None, peer=None, reason=reason)
                    other["contested"] = True  # shown and decided on this row's card
                elif label in ("conflict", "same") and row["classification"] == "new" and other["rival"] and not row["rival"]:
                    row.update(classification="conflict", rival=other, near=None, peer=None, reason=reason)
                elif label:
                    for x, y in ((row, other), (other, row)):
                        if x["classification"] == "new" and not x["peer"] and (label == "close" or not x["contested"]):
                            x.update(peer=y, flags=[*x["flags"], "another item here gives a date for this" if label == "close" else "another item here disagrees"])
            if not row["exact"]:
                for x in mine:
                    index.setdefault(x, []).append(len(seen))
                seen.append(row)

    def _relation(self, a: dict, b: dict, names: tuple[str, ...]) -> tuple[str, str]:
        key = ("pair", a["id"], b["id"], names, today())
        if key not in self._cache:
            if len(self._cache) > 400_000:
                self._cache.clear()
            self._cache[key] = relation(a, b, names)
        return self._cache[key]

    def contests(self, import_id: str) -> list[dict]:
        """Cards of other imports that decide a claim of this one."""
        project = self._project(self.get(import_id)["project_id"])
        return [dict(r) for i, rows in project.items() if i != import_id for r in rows
                if r["open"] and r["rival"] and r["rival"]["import_id"] == import_id]

    def counts(self, import_id: str) -> dict:
        facts = self.facts(import_id)
        return {
            "facts": len(facts),
            "new": sum(f["classification"] == "new" for f in facts),
            "duplicate": sum(f["classification"] == "duplicate" for f in facts),
            "conflict": sum(f["classification"] == "conflict" for f in facts),
            "flagged": sum(bool(f["flags"]) and f["classification"] != "duplicate" for f in facts),
            "clean": sum(f["fine"] for f in facts),
            "needs_you": sum(f["open"] and not f["fine"] for f in facts),
            "known": sum(f["exact"] and not f["action"] for f in facts),
            "waiting": sum(f["open"] for f in facts) + len(self.contests(import_id)),
            "added": sum((f["action"] or {}).get("action") in ("accept", "use_import", "use_date", "keep_both") for f in facts),
            "skipped": sum((f["action"] or {}).get("action") in ("reject", "keep_notebook") for f in facts),
        }

    def open_imports(self, project: str | None = None) -> list[str]:
        """Imports with a claim the user has not decided. A word-for-word repeat needs no decision."""
        return [i for i in self._ids(project) if any(f["open"] for f in self.facts(i))]

    def queue(self, project: str | None = None) -> list[dict]:
        """Every claim waiting for the user, the ones that need thought first."""
        return sorted((f for i in self._ids(project) for f in self.facts(i) if f["open"]), key=lambda f: f["fine"])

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
        self.fact(fact_id)  # judged before taking the lock, and again under it only if something moved
        with self.nb.tx() as conn:  # the check and the choice hold one lock, so nothing can move between them
            fact = self.fact(fact_id)
            if fact["action"]:
                raise NotebookError(f"you already decided this one. You {DECIDED[fact['action']['action']]}.")
            if shown is not None and shown != fact["shown"]:
                raise NotebookError("the notebook changed after this page was loaded. Look at it again.")
            if action in ("use_import", "use_date", "keep_notebook") and not fact["matched"]:
                raise NotebookError(f"'{action}' needs a matching notebook entry. Use accept or reject.")
            if action == "accept" and (fact["classification"] != "new" or fact["contested"]):
                raise NotebookError("pick one of the two.")
            if action == "use_date" and not fact["their_date"]:
                raise NotebookError("the import gives no date.")
            if action == "keep_both" and (fact["rival"] or fact["contested"] or fact["classification"] == "conflict"):
                raise NotebookError("pick one of the two.")
            if action == "keep_both" and fact["kind"] in SINGLETONS and fact["same_slot"]:
                raise NotebookError(f"a project has one {fact['kind']}. Keep yours or use the imported one.")
            entry_id = self._apply(conn, fact, action, text, date)
            conn.execute("INSERT INTO review_actions(fact_id,action,entry_id,actor,note,created_at) "
                         "VALUES (?,?,?,?,?,?)", (fact_id, action, entry_id, actor, note, now()))
        if sync:
            self.nb.sync_mirror(fact["project_id"])
        return self.fact(fact_id)

    def _apply(self, conn, fact: dict, action: str, text: str | None, date: str | None) -> str | None:
        """What a choice does to the notebook. Returns the entry it is about."""
        mine = fact["matched"] or {}
        source = fact["ai"] if fact["ai"] in ("chatgpt", "claude", "gemini", "codex") else "import"
        fields = dict(source=source, via="import", import_id=fact["import_id"])
        new_text = clean_text(text if text and text.strip() else fact["text"], "text")
        new_date, why = date or fact["date"], fact["why"]
        if action == "reject":
            return None
        if action == "keep_notebook":
            return mine["entry_id"]
        if action in ("accept", "keep_both"):
            return self.nb._insert(conn, fact["project_id"], self._kind(conn, fact), new_text, why=why, key=fact["key"],
                                   date=clean_date(new_date), **fields)
        if action == "use_date":  # the date moves; a known time and the state stay, and so do your words unless they name the old date
            old, new = mine["date"] or "", fact["their_date"]
            when = new + old[10:] if "T" not in new and "T" in old else new
            state = mine["state"] if when[:10] == old[:10] else "active"  # a deadline that moved is not done yet
            said = dates_in(mine["text"])
            keep = not said or _same_date(said, dates_in(new))
            return self.nb._insert(conn, fact["project_id"], mine["kind"], mine["text"] if keep else new_text,
                                   why=mine["why"] or why, key=mine["key"], date=when, state=state, entry_id=mine["entry_id"], **fields)
        if not fact["same_slot"]:  # use_import, and theirs is another kind: yours is taken out, with its history, and theirs goes in
            self.nb._insert(conn, fact["project_id"], mine["kind"], mine["text"], why=mine["why"], key=mine["key"], date=mine["date"],
                            state="retracted", source="user", via="app", import_id=mine["import_id"], entry_id=mine["entry_id"])
            return self.nb._insert(conn, fact["project_id"], self._kind(conn, fact), new_text, why=why, key=fact["key"],
                                   date=clean_date(new_date), **fields)
        if mine["date"] and not date and fact["their_date"] and fact["their_date"][:10] != mine["date"][:10]:
            new_date = fact["their_date"]  # the words and the date must not end up disagreeing
        if not new_date or (mine["date"] and new_date == mine["date"][:10]):  # leaving out a date or a time is not saying there is none
            new_date = mine["date"]
        if fact["classification"] == "duplicate" and not why:
            why = mine["why"]
        return self.nb._insert(conn, fact["project_id"], mine["kind"], new_text, why=why, key=fact["key"] or mine["key"],
                               date=clean_date(new_date), entry_id=mine["entry_id"],
                               state=mine["state"] if (new_date or "")[:10] == (mine["date"] or "")[:10] else "active", **fields)

    def pick(self, fact_id: str, keep: str, *, shown: str | None = None) -> dict:
        """Two claims nobody has decided disagree. Keep 'this' one, the 'other' one, or 'neither'. The one kept is
        added only if nothing else is against it. Otherwise it waits on a card of its own."""
        if keep not in ("this", "other", "neither"):
            raise NotebookError("keep must be this, other or neither.")
        self.fact(fact_id)
        with self.nb.tx() as conn:
            fact = self.fact(fact_id)
            if fact["action"]:
                raise NotebookError(f"you already decided this one. You {DECIDED[fact['action']['action']]}.")
            if not fact["rival"] or (shown is not None and shown != fact["shown"]):
                raise NotebookError("the notebook changed after this page was loaded. Look at it again.")
            other = fact["rival"]["id"]
            for fid in {"this": [other], "other": [fact_id], "neither": [fact_id, other]}[keep]:
                conn.execute("INSERT INTO review_actions(fact_id,action,entry_id,actor,note,created_at) VALUES (?,?,?,?,?,?)",
                             (fid, "reject", None, "user", "picked the other" if keep != "neither" else "skipped both", now()))
        self.nb.sync_mirror(fact["project_id"])
        winner = self.fact(fact_id if keep == "this" else other) if keep != "neither" else None
        if winner and winner["fine"]:
            return self.resolve(winner["id"], "accept", shown=winner["shown"])
        return winner or self.fact(fact_id)

    @staticmethod
    def _kind(conn, fact: dict) -> str:
        """A project has one status and one summary. Adding a second would replace the first, so it goes in as a note."""
        taken = fact["kind"] in SINGLETONS and conn.execute(
            "SELECT 1 FROM entries e WHERE project_id=? AND kind=? AND state != 'retracted' AND version="
            "(SELECT MAX(version) FROM entries WHERE entry_id=e.entry_id) LIMIT 1", (fact["project_id"], fact["kind"])).fetchone()
        return "note" if taken else fact["kind"]

    def accept_clean(self, import_id: str, ids: list[str] | None = None) -> int:
        """Add the claims of one import with nothing against them. With `ids`, only the ones the page listed."""
        return self._accept({import_id: ids})

    def accept_many(self, ids: list[str]) -> int:
        """Add claims that look fine, from any number of imports, judged once and written together."""
        wanted: dict[str, list[str]] = {}
        for fid in ids:
            wanted.setdefault(fid.rsplit("-", 1)[0], []).append(fid)
        return self._accept(wanted)

    def _accept(self, wanted: dict[str, list[str] | None]) -> int:
        touched, done = set(), 0
        with self.nb.read() as conn:
            known = {r["id"]: r["project_id"] for r in conn.execute("SELECT id, project_id FROM imports")}
        for project_id in {known[i] for i in wanted if i in known}:
            self._project(project_id)
        with self.nb.tx() as conn:  # holding the write lock, so the notebook cannot move under the check
            rows = [dict(f) for i, ids in wanted.items() if i in known for f in self._project(known[i])[i] if f["fine"] and (ids is None or f["id"] in ids)]
            for fact in rows:
                entry_id = self._apply(conn, fact, "accept", None, None)
                conn.execute("INSERT INTO review_actions(fact_id,action,entry_id,actor,note,created_at) "
                             "VALUES (?,?,?,?,?,?)", (fact["id"], "accept", entry_id, "user", None, now()))
                touched.add(fact["project_id"])
                done += 1
        for project_id in touched:
            self.nb.sync_mirror(project_id)
        return done

    def origin(self, entry_id: str) -> dict | None:
        """The imported fact an entry's latest imported version came from."""
        with self.nb.read() as conn:
            row = conn.execute("SELECT fact_id FROM review_actions WHERE entry_id=? AND action IN ('accept','use_import','use_date','keep_both') "
                               "ORDER BY row_id DESC LIMIT 1", (entry_id,)).fetchone()
        return self.fact(row["fact_id"]) if row else None
