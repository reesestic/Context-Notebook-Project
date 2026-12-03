"""Metric accounting helpers for the handoff-v2 evaluation.

These helpers do not contact providers or infer missing usage. A null input stays
unknown; callers retain coverage counts alongside any partial sum.
"""

from __future__ import annotations

import re
import math
from typing import Any, Mapping


_WORD = re.compile(r"\b[\w]+(?:['’][\w]+)*\b", flags=re.UNICODE)


def count_user_words(text: str) -> int:
    """Count Unicode word tokens; a hyphen joins two words only by punctuation."""
    return len(_WORD.findall(text))


def resumed_usage_delta(before: int | None, after: int | None, scope: str) -> int | None:
    """Return resumed usage without guessing about provider counter semantics."""
    if scope in ("per_turn", "per_session"):
        return after if isinstance(after, int) and not isinstance(after, bool) and after >= 0 else None
    if scope != "cumulative_session":
        return None
    if not all(isinstance(value, int) and not isinstance(value, bool) and value >= 0 for value in (before, after)):
        return None
    if after < before:  # provider reset or a different counter window
        return None
    return after - before


def known_sum(values: list[int | float | None]) -> dict[str, int | float | None]:
    """Return a partial sum plus coverage; null is never silently made a zero."""
    observed = [value for value in values if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)]
    return {
        "sum": sum(observed) if observed else None,
        "observed": len(observed),
        "missing": len(values) - len(observed),
        "complete": bool(values) and len(observed) == len(values),
    }


def token_totals(record: Mapping[str, Any]) -> dict[str, dict[str, int | float | None]]:
    """Aggregate source, target, and resumed deltas, including cache coverage."""
    tokens = record["tokens"]
    return {
        "input": known_sum([tokens.get("source_input"), tokens.get("target_input"), tokens.get("followup_input_delta")]),
        "cached_input": known_sum([tokens.get("source_cached_input"), tokens.get("target_cached_input"), tokens.get("followup_cached_input_delta")]),
        "output": known_sum([tokens.get("source_output"), tokens.get("target_output"), tokens.get("followup_output_delta")]),
    }


def strict_total(values: list[int | float | None]) -> float | None:
    """Return a comparable total only when every phase is measured."""
    if not values or any(value is None for value in values):
        return None
    return float(sum(values))


def estimate_session_cost(
    *, input_tokens: int, cached_input_tokens: int, output_tokens: int,
    rate_card: Mapping[str, Any],
) -> float:
    """Estimate USD from an explicit, dated card; cached input is a subset."""
    required = ("model", "price_date", "rate_card_id", "input_usd_per_million",
                "cached_input_usd_per_million", "output_usd_per_million")
    if any(key not in rate_card for key in required):
        raise ValueError("rate card must identify model/date/id and all three token rates")
    if not (0 <= cached_input_tokens <= input_tokens) or min(input_tokens, output_tokens) < 0:
        raise ValueError("token counts must be non-negative and cached input cannot exceed input")
    rates = [float(rate_card[key]) for key in ("input_usd_per_million", "cached_input_usd_per_million", "output_usd_per_million")]
    if any(rate < 0 or not math.isfinite(rate) for rate in rates):
        raise ValueError("rate card prices must be finite and non-negative")
    uncached = input_tokens - cached_input_tokens
    estimate = (
        uncached * rates[0]
        + cached_input_tokens * rates[1]
        + output_tokens * rates[2]
    ) / 1_000_000
    return estimate
