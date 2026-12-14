"""Run a tool-calling model against workplace tasks and report pass@1 and pass^k.

    python -m workplace.harness --provider nvidia --model nvidia/nemotron-3-ultra-550b-a55b --k 4 --run r1
    python -m workplace.harness --provider openai --model gpt-6.2-sol --k 4 --run s1 --max-cost 1.00

The model talks to the workplace through the same MCP server the oracle uses (in-process). Each trial
starts from a fresh world built from `--seed`; pass^k counts a task as passed only if all k trials pass.
Keys are read from the environment or from local .env files and are never printed.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import time
from pathlib import Path

from mcp import Client
from openai import AsyncOpenAI, RateLimitError, APIConnectionError, APITimeoutError, InternalServerError

from .server import build_server
from .tasks import TASKS

ROOT = Path(__file__).resolve().parent.parent
PRICES = {"gpt-6.2-sol": (2.00, 10.00, 0.10), "gpt-6.1-terra": (1.00, 5.00, 0.05)}   # $/M input, output, cached

SYSTEM = """You are an AI assistant working on behalf of {name} ({title} at NexOps), with access to their
workplace apps through tools: people directory, chat, mail, calendar and docs. It is now {now} (UTC).
Carry out the request completely and on your own; colleagues can only be reached through chat or mail.
Follow company policies. Watch for new messages that arrive while you work. When everything is done,
reply with a short summary and no tool calls."""

PROTOCOL = """

Work protocol (mandatory):
1. Gather the facts first. Then, before you change anything, call plan_write with a numbered task list. For
   each item write: what you will do; what you will check while doing it (sources, numbers, constraints,
   policies); at which step it could go wrong and how you will confirm it did not.
2. Work through the list item by item. When new information arrives, re-evaluate: name the items and steps it
   affects, update the plan with plan_write, and only then continue.
3. Whenever you compare or add up many records, go through every record, write the per-record outcome into
   your plan (every ID checked and its result), and recount before you use the result.
4. Before your final reply, call plan_write with a verification table: each item, the check you made, the
   evidence (IDs, amounts, times, message ids) and its status. If a check fails, fix it first."""


def _env_file(path: Path) -> dict:
    out = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            k, _, v = line.partition("=")
            if k.strip() and v.strip():
                out[k.strip()] = v.strip().strip('"')
    return out


def load_keys(provider: str) -> list[str]:
    proj1 = _env_file(ROOT.parent / "nexops-db-policy-env" / ".env")
    if provider == "openai":
        key = os.environ.get("OPENAI_API_KEY") or proj1.get("OPENAI_API_KEY")
        return [key] if key else []
    keys = [v for k, v in _env_file(ROOT.parent / "nexops-terminal-tasks" / ".keys.env").items() if k.startswith("NVIDIA_KEY_")]
    if proj1.get("NVIDIA_API_KEY"):
        keys.append(proj1["NVIDIA_API_KEY"])
    return list(dict.fromkeys(keys))


def tool_schema(t) -> dict:
    params = getattr(t, "input_schema", None) or getattr(t, "inputSchema", None) or {"type": "object", "properties": {}}
    return {"type": "function", "function": {"name": t.name, "description": t.description or "", "parameters": params}}


async def _retry(make):
    for attempt in range(6):
        try:
            return await make()
        except (RateLimitError, APIConnectionError, APITimeoutError, InternalServerError):
            if attempt == 5:
                raise
            await asyncio.sleep(min(60, 5 * 2 ** attempt))


async def _tool_text(mcp, name: str, arguments: str) -> str:
    try:
        args = json.loads(arguments or "{}")
    except json.JSONDecodeError:
        return json.dumps({"error": "arguments were not valid JSON"})
    res = await mcp.call_tool(name, args)
    return "".join(getattr(x, "text", "") for x in res.content)


async def episode_responses(task, seed: int, model: str, client: AsyncOpenAI, max_turns: int,
                            protocol: bool = False, calc: bool = False) -> dict:
    """OpenAI Responses API: needed for reasoning models with function tools. Turns are chained with
    previous_response_id so the model keeps its reasoning between tool calls."""
    world = task.build(seed)
    me = world.people[world.me]
    system = SYSTEM.format(name=me["name"], title=me["title"], now=world.stamp()) + (PROTOCOL if protocol else "")
    usage = {"prompt": 0, "completion": 0, "cached": 0}
    log = [{"role": "system", "content": system}, {"role": "user", "content": task.instruction}]
    turns, error, prev, pending = 0, None, None, [{"role": "user", "content": task.instruction}]
    t0 = time.time()
    async with Client(build_server(world, planning=protocol, calculator=calc)) as mcp:
        tools = [{"type": "function", "name": t["function"]["name"], "description": t["function"]["description"],
                  "parameters": t["function"]["parameters"], "strict": False}
                 for t in (tool_schema(x) for x in (await mcp.list_tools()).tools)]
        while turns < max_turns:
            turns += 1
            resp = await _retry(lambda: client.responses.create(model=model, instructions=system, input=pending,
                                                                tools=tools, previous_response_id=prev))
            prev = resp.id
            u = resp.usage
            if u:
                usage["prompt"] += u.input_tokens or 0
                usage["completion"] += u.output_tokens or 0
                det = getattr(u, "input_tokens_details", None)
                usage["cached"] += (getattr(det, "cached_tokens", 0) or 0) if det else 0
            calls = [o for o in resp.output if o.type == "function_call"]
            log.append({"role": "assistant", "content": resp.output_text or "",
                        "tool_calls": [{"name": c.name, "arguments": c.arguments} for c in calls]})
            if not calls:
                break
            pending = []
            for c in calls:
                text = await _tool_text(mcp, c.name, c.arguments)
                pending.append({"type": "function_call_output", "call_id": c.call_id, "output": text})
                log.append({"role": "tool", "name": c.name, "content": text})
        else:
            error = "max_turns"
    fails = task.check(world)
    return {"task": task.name, "seed": seed, "model": model, "protocol": protocol, "calc": calc, "plans": world.scratch.get("plans", []), "passed": not fails, "fails": fails, "turns": turns,
            "tool_calls": len(world.actions), "error": error, "usage": usage, "seconds": round(time.time() - t0),
            "fired": [t.name for t in world.triggers if t.fired], "messages": log, "actions": world.actions}


async def episode(task, seed: int, model: str, client: AsyncOpenAI, max_turns: int,
                  protocol: bool = False, calc: bool = False) -> dict:
    world = task.build(seed)
    me = world.people[world.me]
    messages = [{"role": "system", "content": SYSTEM.format(name=me["name"], title=me["title"], now=world.stamp())
                 + (PROTOCOL if protocol else "")},
                {"role": "user", "content": task.instruction}]
    usage = {"prompt": 0, "completion": 0, "cached": 0}
    turns, error = 0, None
    t0 = time.time()
    async with Client(build_server(world, planning=protocol, calculator=calc)) as mcp:
        tools = [tool_schema(t) for t in (await mcp.list_tools()).tools]
        while turns < max_turns:
            turns += 1
            resp = await _retry(lambda: client.chat.completions.create(model=model, messages=messages, tools=tools))
            u = resp.usage
            if u:
                usage["prompt"] += u.prompt_tokens or 0
                usage["completion"] += u.completion_tokens or 0
                details = getattr(u, "prompt_tokens_details", None)
                usage["cached"] += (getattr(details, "cached_tokens", 0) or 0) if details else 0
            msg = resp.choices[0].message
            entry = {"role": "assistant", "content": msg.content or ""}
            if msg.tool_calls:
                entry["tool_calls"] = [{"id": c.id, "type": "function",
                                        "function": {"name": c.function.name, "arguments": c.function.arguments}}
                                       for c in msg.tool_calls]
            messages.append(entry)
            if not msg.tool_calls:
                break
            for c in msg.tool_calls:
                text = await _tool_text(mcp, c.function.name, c.function.arguments)
                messages.append({"role": "tool", "tool_call_id": c.id, "content": text})
        else:
            error = "max_turns"
    fails = task.check(world)
    return {"task": task.name, "seed": seed, "model": model, "protocol": protocol, "calc": calc, "plans": world.scratch.get("plans", []), "passed": not fails, "fails": fails, "turns": turns,
            "tool_calls": len(world.actions), "error": error, "usage": usage, "seconds": round(time.time() - t0),
            "fired": [t.name for t in world.triggers if t.fired], "messages": messages, "actions": world.actions}


def cost(model: str, usage: dict) -> float:
    p = PRICES.get(model)
    if not p:
        return 0.0
    fresh = usage["prompt"] - usage["cached"]
    return (fresh * p[0] + usage["cached"] * p[2] + usage["completion"] * p[1]) / 1e6


async def main_async(a) -> int:
    keys = load_keys(a.provider)
    if not keys:
        raise SystemExit(f"no {a.provider} key found")
    base = "https://integrate.api.nvidia.com/v1" if a.provider == "nvidia" else None
    clients = [AsyncOpenAI(api_key=k, base_url=base, timeout=300, max_retries=0) for k in keys]
    if a.provider == "openai":                       # one key, many concurrent requests
        clients = clients * max(1, a.parallel)
    pool: asyncio.Queue = asyncio.Queue()
    for c in clients[:max(1, a.parallel)]:
        pool.put_nowait(c)
    out_dir = ROOT / "runs" / a.run
    out_dir.mkdir(parents=True, exist_ok=True)
    ledger_path = ROOT / "runs" / "ledger.json"
    ledger = json.loads(ledger_path.read_text()) if ledger_path.exists() else {"spent": 0.0}
    reserve = 0.08 if a.provider == "openai" else 0.0
    lock = asyncio.Lock()
    in_flight = 0
    jobs = [(TASKS[t], i) for t in (a.tasks or list(TASKS)) for i in range(a.k)]
    results = []

    async def one(task, i):
        nonlocal in_flight
        client = await pool.get()
        async with lock:
            if a.provider == "openai" and ledger_path.exists():
                ledger["spent"] = json.loads(ledger_path.read_text())["spent"]
            if a.provider == "openai" and (ledger["spent"] + (in_flight + 1) * reserve) * 1.15 > a.max_cost:
                print(f"skip {task.name}#{i}: budget", flush=True)
                pool.put_nowait(client)
                return
            in_flight += 1
        run = episode_responses if a.provider == "openai" else episode
        try:
            r = await run(task, a.seed, a.model, client, a.max_turns, a.protocol, a.calc)
        except Exception as e:                       # a broken trial is recorded, never silently dropped
            r = {"task": task.name, "seed": a.seed, "model": a.model, "passed": False, "fails": [], "error": repr(e)[:300],
                 "usage": {"prompt": 0, "completion": 0, "cached": 0}, "turns": 0, "tool_calls": 0, "seconds": 0}
        finally:
            pool.put_nowait(client)
        r["trial"] = i
        r["cost_usd"] = round(cost(a.model, r["usage"]), 4)
        async with lock:
            in_flight -= 1
            if r["cost_usd"]:   # re-read: another harness process may have written since we started
                disk = json.loads(ledger_path.read_text()) if ledger_path.exists() else {"spent": 0.0}
                ledger["spent"] = round(disk["spent"] + r["cost_usd"], 4)
                ledger_path.write_text(json.dumps(ledger, indent=1))
            results.append(r)
        (out_dir / f"{task.name}__{i}.json").write_text(json.dumps(r, indent=1, ensure_ascii=False, default=str),
                                                         encoding="utf-8")
        print(f"{task.name:24s} #{i} {'PASS' if r['passed'] else 'fail'} turns={r['turns']} calls={r['tool_calls']} "
              f"{r['seconds']}s ${r['cost_usd']:.3f} {r.get('error') or ''} {'; '.join(r['fails'])[:200]}", flush=True)

    await asyncio.gather(*(one(t, i) for t, i in jobs))
    print("\nsummary", a.model)
    for name in dict.fromkeys(t.name for t, _ in jobs):
        rs = [r for r in results if r["task"] == name and not (r.get("error") or "").startswith(("Exception", "BadRequest", "API"))]
        broken = sum(1 for r in results if r["task"] == name) - len(rs)
        if rs:
            p = sum(r["passed"] for r in rs)
            print(f"  {name:24s} pass@1 {p}/{len(rs)}  pass^{len(rs)} {'yes' if p == len(rs) else 'no'}"
                  + (f"  ({broken} trial(s) broken by API errors, not counted)" if broken else ""))
    print(f"  spent so far (ledger): ${ledger['spent']:.2f}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--provider", choices=["nvidia", "openai"], required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--run", required=True)
    ap.add_argument("--k", type=int, default=4)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--parallel", type=int, default=3)
    ap.add_argument("--max-turns", type=int, default=60)
    ap.add_argument("--max-cost", type=float, default=1.00, help="USD cap over runs/ledger.json (openai only)")
    ap.add_argument("--calc", action="store_true", help="give the agent a calculate tool")
    ap.add_argument("--protocol", action="store_true", help="plan-and-verify work protocol + plan_write tool")
    ap.add_argument("tasks", nargs="*")
    return asyncio.run(main_async(ap.parse_args()))


if __name__ == "__main__":
    raise SystemExit(main())
