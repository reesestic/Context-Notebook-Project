"""Freeze the leakage-audited v3.1 task pack, preserving the v3 draft freeze."""

from pathlib import Path

import freeze_v3 as freezer

freezer.PACK_NAME = "v3_1"
freezer.PACK_VERSION = "3.1"
freezer.TASKS_SOURCE = freezer.EVAL / "tasks" / "v3_1"
freezer.GOLD_SOURCE = freezer.EVAL / "gold" / "v3_1"
freezer.TASKS_FROZEN = freezer.EVAL / "tasks" / "frozen_v3_1"
freezer.GOLD_FROZEN = freezer.EVAL / "gold" / "frozen_v3_1"

if __name__ == "__main__":
    print(freezer.freeze_pack())
