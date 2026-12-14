"""Quality gate: for every task the oracle must pass, doing nothing must fail, and every mutant must fail.

    python -m workplace.gate [TASK ...] [--seeds N]
"""
from __future__ import annotations

import argparse
import asyncio
import sys

from .task import run_script
from .tasks import TASKS


async def gate(names: list[str], seeds: int) -> bool:
    ok = True
    for name in names:
        task = TASKS[name]
        for seed in range(seeds):
            _, fails = await run_script(task, task.oracle, seed)
            if fails:
                ok = False
                print(f"FAIL {name} seed {seed}: oracle fails: {fails}")
            _, fails = await run_script(task, None, seed)
            if not fails:
                ok = False
                print(f"FAIL {name} seed {seed}: doing nothing passes")
            for mname, script in task.mutants.items():
                _, fails = await run_script(task, script, seed)
                if not fails:
                    ok = False
                    print(f"FAIL {name} seed {seed}: mutant {mname} passes")
        print(f"{'ok  ' if ok else 'FAIL'} {name}: oracle, nop and {len(task.mutants)} mutants over {seeds} seeds")
    return ok


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("tasks", nargs="*")
    ap.add_argument("--seeds", type=int, default=3)
    a = ap.parse_args()
    return 0 if asyncio.run(gate(a.tasks or list(TASKS), a.seeds)) else 1


if __name__ == "__main__":
    sys.exit(main())
