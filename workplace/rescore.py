"""Re-grade recorded trials with the current check by replaying their tool calls into a fresh world.

    python -m workplace.rescore runs/s1 runs/s2

Replay is exact while the world's behaviour is unchanged; a trial whose calls now get different answers
(for example a call that used to be rejected) is flagged as 'diverged'.
"""
from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

from mcp import Client

from .server import build_server
from .tasks import TASKS


async def replay(path: Path) -> tuple[str, bool, list[str], bool]:
    rec = json.loads(path.read_text(encoding="utf-8"))
    task = TASKS[rec["task"]]
    world = task.build(rec.get("seed", 0))
    async with Client(build_server(world)) as c:
        for a in rec["actions"]:
            await c.call_tool(a["tool"], a["args"])
    diverged = [a.get("ok") for a in rec["actions"]] != [a.get("ok") for a in world.actions]
    fails = task.check(world)
    return rec["task"], not fails, fails, diverged


async def main(dirs: list[str]) -> None:
    for d in dirs:
        for p in sorted(Path(d).glob("*__*.json")):
            rec = json.loads(p.read_text(encoding="utf-8"))
            if rec.get("error"):
                print(f"{p}: api error, skipped")
                continue
            name, ok, fails, div = await replay(p)
            was = "PASS" if rec.get("passed") else "fail"
            now = "PASS" if ok else "fail"
            print(f"{str(p):45} {was} -> {now}{'  (diverged)' if div else ''}  {'; '.join(fails)}")


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1:] or ["runs"]))
