#!/bin/sh
# Put the demo data back to its starting state.
cd "$(dirname "$0")/.." && exec uv run --quiet notebook demo-reset
