"""Task definition and the scripted-client session used by oracles and mutants."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Awaitable, Callable

from mcp import Client

from .server import build_server
from .world import World


class Session:
    """A thin async client over the workplace MCP server: `await s("chat_read", channel="ops-team")`."""

    def __init__(self, client: Client):
        self.client = client

    async def __call__(self, tool: str, **args) -> dict:
        res = await self.client.call_tool(tool, args)
        text = "".join(getattr(c, "text", "") for c in res.content)
        if getattr(res, "is_error", False):
            raise RuntimeError(f"{tool}: {text}")
        payload = json.loads(text)
        if isinstance(payload.get("result"), dict) and "error" in payload["result"]:
            raise RuntimeError(f"{tool}: {payload['result']['error']}")
        return payload


Script = Callable[[Session], Awaitable[None]]


@dataclass
class Task:
    name: str
    instruction: str
    build: Callable[[int], World]
    check: Callable[[World], list[str]]          # returns failure reasons; empty = pass
    oracle: Script
    mutants: dict[str, Script] = field(default_factory=dict)


async def run_script(task: Task, script: Script | None, seed: int = 0) -> tuple[World, list[str]]:
    world = task.build(seed)
    if script is not None:
        async with Client(build_server(world)) as c:
            await script(Session(c))
    return world, task.check(world)


# ---- helpers shared by task checks -----------------------------------------------------------------
def sent_mail(world: World, to: str | None = None) -> list[dict]:
    me = world.email_of(world.me)
    out = [m for m in world.mail if m["folder"] == "sent" and m["from"] == me]
    if to:
        out = [m for m in out if to.lower() in [x.lower() for x in m["to"] + m["cc"]]]
    return out


def my_posts(world: World, channel: str) -> list[dict]:
    return [m for m in world.channels.get(channel, {"messages": []})["messages"] if m["author"] == world.me]


def call_index(world: World, pred) -> int | None:
    for i, a in enumerate(world.actions):
        if pred(a):
            return i
    return None
