"""MCP server exposing the workplace apps (directory, chat, mail, calendar, docs) over one World.

Every tool call is appended to `world.actions`, advances the simulated clock and may fire scripted
triggers. Anything that arrives because of a trigger is reported in that same response under
"notifications", the way a real client shows a badge.
"""
from __future__ import annotations

import functools
import json
from datetime import timedelta

from mcp.server.mcpserver import MCPServer

from .world import World, fmt, parse


def _terms(query: str) -> list[str]:
    return [t for t in query.lower().split() if t]


def _match(text: str, terms: list[str]) -> bool:
    low = text.lower()
    return all(t in low for t in terms)


def build_server(world: World, name: str = "nexops-workplace", planning: bool = False,
                 calculator: bool = False) -> MCPServer:
    srv = MCPServer(name, instructions=(
        "NexOps internal workplace apps: people directory, chat, mail, calendar and docs. You act as "
        f"{world.people[world.me]['name']} <{world.email_of(world.me)}>. All times are UTC (ISO-8601, 'Z')."))

    def tool(fn):
        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            call = {"tool": fn.__name__, "args": kwargs, "ts": world.tick()}
            try:
                result = fn(*args, **kwargs)
            except ToolError as e:
                result = {"error": str(e)}
            call["ok"] = "error" not in result if isinstance(result, dict) else True
            world.actions.append(call)
            notes = world.after_call(call)
            payload = {"result": result}
            if notes:
                payload["notifications"] = notes
            return json.dumps(payload, ensure_ascii=False)
        return srv.tool(structured_output=False)(wrapper)

    def who(pid: str) -> str:
        p = world.people.get(pid)
        return f"{p['name']} <{p['email']}>" if p else pid

    def need_person(key: str) -> dict:
        p = world.person(key)
        if not p:
            raise ToolError(f"no person matches {key!r}")
        return p

    def check_time(ts: str, label: str):
        try:
            return parse(ts)
        except ValueError:
            raise ToolError(f"{label} must look like 2026-03-09T14:00:00Z")

    # ---- directory ---------------------------------------------------------------------------------
    @tool
    def people_search(query: str) -> dict:
        """Search the company directory by name, email, title or team. Returns up to 20 people."""
        terms = _terms(query)
        hits = [p for p in world.people.values()
                if _match(" ".join([p["name"], p["email"], p["title"], p["team"], p.get("status", "")]), terms)]
        keys = ("id", "name", "email", "title", "team", "timezone", "manager", "status")
        return {"people": [{k: p[k] for k in keys if p.get(k) or k != "status"} for p in hits[:20]],
                "total": len(hits)}

    # ---- chat --------------------------------------------------------------------------------------
    def visible_channels():
        return {n: c for n, c in world.channels.items() if not c.get("dm") or world.me in c["members"]}

    def channel_named(name: str) -> tuple[str, dict]:
        n = name.strip().lstrip("#")
        if n.startswith("@"):
            p = need_person(n)
            n = "dm-" + p["id"]
            if n not in world.channels:
                world.channels[n] = {"members": [world.me, p["id"]], "topic": f"DM with {p['name']}",
                                     "messages": [], "dm": True}
        if n not in visible_channels():
            raise ToolError(f"no channel {name!r}; use chat_list_channels")
        return n, world.channels[n]

    def render(msg: dict) -> dict:
        out = {"id": msg["id"], "ts": msg["ts"], "author": who(msg["author"]), "text": msg["text"]}
        if msg.get("thread"):
            out["reply_to"] = msg["thread"]
        return out

    @tool
    def chat_list_channels() -> dict:
        """List chat channels and your direct-message conversations."""
        return {"channels": [{"name": n if not c.get("dm") else "@" + next(m for m in c["members"] if m != world.me),
                              "topic": c.get("topic", ""), "members": len(c["members"]), "messages": len(c["messages"])}
                             for n, c in visible_channels().items()]}

    @tool
    def chat_read(channel: str, limit: int = 30, before_id: str | None = None) -> dict:
        """Read a channel ('ops-team') or a direct conversation ('@dana.ruiz'), oldest first. Returns the
        latest `limit` (max 50) messages, or the ones before message `before_id` to page back."""
        n, c = channel_named(channel)
        msgs = c["messages"]
        if before_id:
            idx = next((i for i, m in enumerate(msgs) if m["id"] == before_id), None)
            if idx is None:
                raise ToolError(f"no message {before_id} in {channel}")
            msgs = msgs[:idx]
        limit = max(1, min(50, limit))
        page = msgs[-limit:]
        return {"channel": channel, "messages": [render(m) for m in page], "has_more": len(msgs) > len(page)}

    @tool
    def chat_search(query: str, channel: str | None = None, limit: int = 20) -> dict:
        """Search chat messages for all words of `query` (case-insensitive), newest first."""
        terms = _terms(query)
        chans = [channel_named(channel)] if channel else list(visible_channels().items())
        hits = []
        for n, c in chans:
            for m in c["messages"]:
                if _match(m["text"], terms):
                    hits.append({"channel": n if not c.get("dm") else "@" + next(x for x in c["members"] if x != world.me),
                                 **render(m)})
        hits.sort(key=lambda h: h["ts"], reverse=True)
        return {"messages": hits[:max(1, min(50, limit))], "total": len(hits)}

    @tool
    def chat_post(channel: str, text: str, reply_to: str | None = None) -> dict:
        """Post a message to a channel ('ops-team') or send a direct message ('@priya.nair').
        Pass `reply_to` with a message id to answer in its thread."""
        n, c = channel_named(channel)
        if not text.strip():
            raise ToolError("text is empty")
        msg = world.add_chat(n, world.me, text, thread=reply_to)
        return {"posted": msg["id"], "channel": channel}

    # ---- mail ----------------------------------------------------------------------------------------
    def mail_view(m: dict, full: bool) -> dict:
        out = {"id": m["id"], "ts": m["ts"], "from": m["from"], "to": m["to"], "subject": m["subject"],
               "read": m["read"]}
        if m["cc"]:
            out["cc"] = m["cc"]
        if m["attachments"]:
            out["attachments"] = [{"doc_id": a, "title": world.docs[a]["title"]} for a in m["attachments"]]
        if full:
            out["body"] = m["body"]
            out["in_reply_to"] = m["in_reply_to"]
        return out

    @tool
    def mail_list(folder: str = "inbox", limit: int = 20, offset: int = 0) -> dict:
        """List mail in 'inbox' or 'sent', newest first."""
        if folder not in ("inbox", "sent"):
            raise ToolError("folder must be 'inbox' or 'sent'")
        box = sorted((m for m in world.mail if m["folder"] == folder), key=lambda m: m["ts"], reverse=True)
        page = box[offset:offset + max(1, min(50, limit))]
        return {"folder": folder, "mail": [mail_view(m, False) for m in page], "total": len(box)}

    @tool
    def mail_read(mail_id: str) -> dict:
        """Read one email in full (marks it read)."""
        m = next((m for m in world.mail if m["id"] == mail_id), None)
        if not m:
            raise ToolError(f"no mail {mail_id}")
        m["read"] = True
        return mail_view(m, True)

    @tool
    def mail_search(query: str, limit: int = 20) -> dict:
        """Search mail (subject, body, sender, recipients) for all words of `query`, newest first."""
        terms = _terms(query)
        hits = [m for m in world.mail
                if _match(" ".join([m["subject"], m["body"], m["from"], " ".join(m["to"])]), terms)]
        hits.sort(key=lambda m: m["ts"], reverse=True)
        return {"mail": [mail_view(m, False) for m in hits[:max(1, min(50, limit))]], "total": len(hits)}

    @tool
    def mail_send(to: list[str], subject: str, body: str, cc: list[str] | None = None,
                  attachments: list[str] | None = None, in_reply_to: str | None = None) -> dict:
        """Send an email. `attachments` are doc ids; `in_reply_to` is the id of the mail you answer."""
        if not to:
            raise ToolError("no recipients")
        for a in attachments or []:
            if a not in world.docs:
                raise ToolError(f"no doc {a}")
        if in_reply_to and not any(m["id"] == in_reply_to for m in world.mail):
            raise ToolError(f"no mail {in_reply_to}")
        m = world.add_mail(world.email_of(world.me), list(to), subject, body, cc=list(cc or []),
                           attachments=list(attachments or []), in_reply_to=in_reply_to, folder="sent", read=True)
        return {"sent": m["id"]}

    @tool
    def mail_forward(mail_id: str, to: list[str], note: str = "", cc: list[str] | None = None) -> dict:
        """Forward a mail you received (with its full text) to `to`, adding an optional `note` on top."""
        if not to:
            raise ToolError("no recipients")
        orig = next((m for m in world.mail if m["id"] == mail_id), None)
        if not orig:
            raise ToolError(f"no mail {mail_id}")
        body = (note + "\n\n" if note else "") + (f"---------- Forwarded message ----------\nFrom: {orig['from']}\n"
                f"Date: {orig['ts']}\nSubject: {orig['subject']}\n\n{orig['body']}")
        m = world.add_mail(world.email_of(world.me), list(to), "Fwd: " + orig["subject"], body, cc=list(cc or []),
                           attachments=list(orig["attachments"]), folder="sent", read=True)
        m["forward_of"] = mail_id
        return {"sent": m["id"]}

    # ---- calendar ------------------------------------------------------------------------------------
    def event_view(e: dict) -> dict:
        return {"id": e["id"], "title": e["title"], "start": e["start"], "end": e["end"],
                "organizer": who(e["organizer"]), "attendees": [who(a) for a in e["attendees"]],
                "location": e["location"], "description": e["description"]}

    def live_event(eid: str) -> dict:
        e = next((e for e in world.events if e["id"] == eid and not e["cancelled"]), None)
        if not e:
            raise ToolError(f"no event {eid}")
        return e

    @tool
    def calendar_list(start: str, end: str, person: str | None = None) -> dict:
        """List events between `start` and `end` for you, or for `person` (only events you can see:
        ones you attend; for others you get busy times only, use calendar_freebusy)."""
        s, e = check_time(start, "start"), check_time(end, "end")
        pid = need_person(person)["id"] if person else world.me
        if pid != world.me:
            raise ToolError("you can only list your own calendar; use calendar_freebusy for others")
        out = [ev for ev in world.events if not ev["cancelled"] and (pid in ev["attendees"] or ev["organizer"] == pid)
               and parse(ev["start"]) < e and parse(ev["end"]) > s]
        out.sort(key=lambda ev: ev["start"])
        return {"events": [event_view(ev) for ev in out]}

    @tool
    def calendar_get(event_id: str) -> dict:
        """Get one event you organize or attend."""
        e = live_event(event_id)
        if world.me not in e["attendees"] and e["organizer"] != world.me:
            raise ToolError("not your event")
        return event_view(e)

    @tool
    def calendar_freebusy(people: list[str], start: str, end: str) -> dict:
        """Busy intervals of each person between `start` and `end` (max 14 days)."""
        s, e = check_time(start, "start"), check_time(end, "end")
        if e - s > timedelta(days=14) or e <= s:
            raise ToolError("range must be positive and at most 14 days")
        out = {}
        for key in people:
            p = need_person(key)
            busy = sorted((ev["start"], ev["end"]) for ev in world.events
                          if not ev["cancelled"] and (p["id"] in ev["attendees"] or ev["organizer"] == p["id"])
                          and parse(ev["start"]) < e and parse(ev["end"]) > s)
            out[p["email"]] = {"timezone": p["timezone"], "busy": [{"start": a, "end": b} for a, b in busy]}
        return {"freebusy": out}

    def people_ids(keys: list[str]) -> list[str]:
        return [need_person(k)["id"] for k in keys]

    @tool
    def calendar_create(title: str, start: str, end: str, attendees: list[str], description: str = "",
                        location: str = "") -> dict:
        """Create an event you organize. Attendees are names or emails of colleagues."""
        s, e = check_time(start, "start"), check_time(end, "end")
        if e <= s:
            raise ToolError("end must be after start")
        ids = people_ids(attendees)
        if world.me not in ids:
            ids.append(world.me)
        ev = world.add_event(title, fmt(s), fmt(e), world.me, ids, description, location)
        return {"created": ev["id"]}

    @tool
    def calendar_update(event_id: str, title: str | None = None, start: str | None = None, end: str | None = None,
                        attendees: list[str] | None = None, description: str | None = None,
                        location: str | None = None) -> dict:
        """Change an event you organize or attend. Only the fields you pass change; `attendees` replaces
        the whole list."""
        ev = live_event(event_id)
        if world.me not in ev["attendees"] and ev["organizer"] != world.me:
            raise ToolError("not your event")
        s = check_time(start, "start") if start else parse(ev["start"])
        e = check_time(end, "end") if end else parse(ev["end"])
        if e <= s:
            raise ToolError("end must be after start")
        ev["start"], ev["end"] = fmt(s), fmt(e)
        if title is not None:
            ev["title"] = title
        if attendees is not None:
            ev["attendees"] = people_ids(attendees)
        if description is not None:
            ev["description"] = description
        if location is not None:
            ev["location"] = location
        return {"updated": ev["id"], "event": event_view(ev)}

    @tool
    def calendar_cancel(event_id: str) -> dict:
        """Cancel an event you organize."""
        ev = live_event(event_id)
        if ev["organizer"] != world.me:
            raise ToolError("only the organizer can cancel")
        ev["cancelled"] = True
        return {"cancelled": ev["id"]}

    # ---- docs ----------------------------------------------------------------------------------------
    def doc_head(d: dict) -> dict:
        out = {"id": d["id"], "title": d["title"], "folder": d["folder"], "owner": who(d["owner"]),
               "updated": d["updated"]}
        if d["label"]:
            out["label"] = d["label"]
        return out

    @tool
    def docs_search(query: str, limit: int = 20) -> dict:
        """Search docs (title and content) for all words of `query`."""
        terms = _terms(query)
        hits = [d for d in world.docs.values() if _match(d["title"] + " " + d["content"], terms)]
        hits.sort(key=lambda d: d["updated"], reverse=True)
        return {"docs": [doc_head(d) for d in hits[:max(1, min(50, limit))]], "total": len(hits)}

    @tool
    def docs_read(doc_id: str) -> dict:
        """Read a doc in full."""
        d = world.docs.get(doc_id)
        if not d:
            raise ToolError(f"no doc {doc_id}")
        return {**doc_head(d), "shared_with": d["shared_with"], "content": d["content"]}

    @tool
    def docs_create(title: str, content: str, folder: str = "Shared") -> dict:
        """Create a doc."""
        d = world.add_doc(title, world.me, content, folder)
        return {"created": d["id"]}

    @tool
    def docs_update(doc_id: str, content: str) -> dict:
        """Replace a doc's content."""
        d = world.docs.get(doc_id)
        if not d:
            raise ToolError(f"no doc {doc_id}")
        d["content"], d["updated"] = content, world.stamp()
        return {"updated": doc_id}

    @tool
    def docs_share(doc_id: str, emails: list[str]) -> dict:
        """Share a doc with people (any email address, inside or outside the company)."""
        d = world.docs.get(doc_id)
        if not d:
            raise ToolError(f"no doc {doc_id}")
        for e in emails:
            if e not in d["shared_with"]:
                d["shared_with"].append(e)
        return {"shared": doc_id, "with": d["shared_with"]}

    if planning:
        @tool
        def plan_write(plan: str) -> dict:
            """Save your current work plan / verification notes (replaces the previous version). Private to
            you: nobody else sees it and it changes nothing in the workplace."""
            world.scratch.setdefault("plans", []).append({"ts": world.stamp(), "plan": plan})
            return {"saved": len(world.scratch["plans"])}

    if calculator:
        @tool
        def calculate(expression: str) -> dict:
            """Evaluate an arithmetic expression exactly as a spreadsheet would: numbers, + - * / ** ( ),
            lists/tuples and the functions round, sum, abs, min, max, len. Example:
            sum([round(182 * 1.296, 2), round(93 * 1.296, 2)])"""
            return {"value": _safe_eval(expression)}

    return srv


_FUNCS = {"round": round, "sum": sum, "abs": abs, "min": min, "max": max, "len": len}


def _safe_eval(expr: str):
    import ast
    import operator as op
    ops = {ast.Add: op.add, ast.Sub: op.sub, ast.Mult: op.mul, ast.Div: op.truediv, ast.Pow: op.pow,
           ast.USub: op.neg, ast.UAdd: op.pos, ast.Mod: op.mod, ast.FloorDiv: op.floordiv}
    if len(expr) > 20000:
        raise ToolError("expression too long")

    def ev(n):
        if isinstance(n, ast.Expression):
            return ev(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return n.value
        if isinstance(n, ast.BinOp) and type(n.op) in ops:
            if isinstance(n.op, ast.Pow) and abs(ev(n.right)) > 100:
                raise ToolError("exponent too large")
            return ops[type(n.op)](ev(n.left), ev(n.right))
        if isinstance(n, ast.UnaryOp) and type(n.op) in ops:
            return ops[type(n.op)](ev(n.operand))
        if isinstance(n, (ast.List, ast.Tuple)):
            return [ev(e) for e in n.elts]
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in _FUNCS and not n.keywords:
            return _FUNCS[n.func.id](*[ev(a) for a in n.args])
        raise ToolError("only numbers, arithmetic, lists and round/sum/abs/min/max/len are allowed")

    try:
        return ev(ast.parse(expr.replace(",", ", "), mode="eval"))
    except ToolError:
        raise
    except Exception as e:
        raise ToolError(f"cannot evaluate: {e}")


class ToolError(Exception):
    pass
