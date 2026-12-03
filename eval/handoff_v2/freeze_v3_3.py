"""Freeze v3.3 after answer-rubric and evidence-alignment corrections."""

import freeze_v3 as freezer

freezer.PACK_NAME = "v3_3"
freezer.PACK_VERSION = "3.3"
freezer.TASKS_SOURCE = freezer.EVAL / "tasks" / "v3_3"
freezer.GOLD_SOURCE = freezer.EVAL / "gold" / "v3_3"
freezer.TASKS_FROZEN = freezer.EVAL / "tasks" / "frozen_v3_3"
freezer.GOLD_FROZEN = freezer.EVAL / "gold" / "frozen_v3_3"

if __name__ == "__main__":
    print(freezer.freeze_pack())
