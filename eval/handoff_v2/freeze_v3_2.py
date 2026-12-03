"""Freeze v3.2 after semantic correction of open-question grading."""

from pathlib import Path

import freeze_v3 as freezer

freezer.PACK_NAME = "v3_2"
freezer.PACK_VERSION = "3.2"
freezer.TASKS_SOURCE = freezer.EVAL / "tasks" / "v3_2"
freezer.GOLD_SOURCE = freezer.EVAL / "gold" / "v3_2"
freezer.TASKS_FROZEN = freezer.EVAL / "tasks" / "frozen_v3_2"
freezer.GOLD_FROZEN = freezer.EVAL / "gold" / "frozen_v3_2"

if __name__ == "__main__":
    print(freezer.freeze_pack())
