import json

from notebook import seeds
from notebook.workflows import Workflows, clean_card


def test_install_is_repeatable(nb):
    assert seeds.install(nb) == 6
    assert seeds.install(nb) == 0
    cards = Workflows(nb).list()
    assert len(cards) == 6 and all(c["state"] == "active" for c in cards)


def test_every_seed_has_a_citation_and_support():
    for path in seeds.SEED_DIR.glob("*.json"):
        card = json.loads(path.read_text())
        clean = clean_card(card)
        assert clean["source_type"] == "research" and clean["citation_url"].startswith("https://")
        for step in card["steps"]:
            assert step["done_when"] and len(step["support"].split()) <= 15
