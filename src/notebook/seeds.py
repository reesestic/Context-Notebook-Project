"""Install the seeded workflow library. Running it twice adds nothing."""

from __future__ import annotations

import json
from pathlib import Path

from .store import Notebook
from .workflows import Workflows

SEED_DIR = Path(__file__).resolve().parents[2] / "seeds" / "workflows"


def install(nb: Notebook) -> int:
    wf = Workflows(nb)
    cards = wf.all()
    have = {c["workflow_id"] for c in cards if any(v["via"] == "seed-library" for v in c["versions"])}
    taken = {c["workflow_id"] for c in cards} - have  # a draft may have the name already. It must not block the library
    added = 0
    for path in sorted(SEED_DIR.glob("*.json")):
        card = json.loads(path.read_text(encoding="utf-8"))
        wid = f"{card['id']}-library" if card["id"] in taken else card["id"]
        if wid in have or card["id"] in have:
            continue
        before = len(wf.all())
        wf.save_approved(card, source="other", via="seed-library", workflow_id=wid, only_new=True)
        added += len(wf.all()) > before
    return added
