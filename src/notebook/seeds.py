"""Install the seeded workflow library. Running it twice adds nothing."""

from __future__ import annotations

import json
from pathlib import Path

from .store import Notebook
from .workflows import Workflows

SEED_DIR = Path(__file__).resolve().parents[2] / "seeds" / "workflows"


def install(nb: Notebook) -> int:
    wf = Workflows(nb)
    have = {c["workflow_id"] for c in wf.all()}
    added = 0
    for path in sorted(SEED_DIR.glob("*.json")):
        card = json.loads(path.read_text(encoding="utf-8"))
        if card["id"] in have:
            continue
        wf.save_approved(card, source="other", via="seed-library", workflow_id=card["id"])
        added += 1
    return added
