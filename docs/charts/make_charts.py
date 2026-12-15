"""Regenerates the README figures: python docs/charts/make_charts.py (no dependencies)."""
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from chartlib import bar_chart, grid_chart, load_logos  # noqa: E402
load_logos(HERE)

bar_chart(HERE, "rules-vs-volume", "More rules didn't stop the frontier model. More work did.",
          "Runs passed. Rounds 1-2: three scheduling and policy tasks. Then one long invoice check (monday-backlog).",
          ["Round 1", "Round 2: more rules", "Volume task", "Volume + calculator"],
          [("GPT-6.2 Sol", "s1", "openai"), ("Nemotron-3 Ultra 550B", "s2", "nvidia")],
          [[(13/13, "13/13"), (6/6, "6/6"), (0, "0/9"), (2/3, "2/3")],
           [(3/12, "3/12"), None, (0, "0/3"), None]], width=820)
