"""The world state of one episode: people, chat, mail, calendar, docs, plus a log of every action.

Everything is plain dicts and lists so a world can be dumped to JSON, diffed and graded. Times are
ISO-8601 strings in UTC ("2026-03-09T14:00:00Z"); people carry an IANA time zone for local-time rules.
"""
from __future__ import annotations

import copy
import json
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Callable

ISO = "%Y-%m-%dT%H:%M:%SZ"


def parse(ts: str) -> datetime:
    """ISO-8601 time; 'Z' or an explicit offset. A naive time is taken as UTC."""
    dt = datetime.fromisoformat(ts.strip().replace("Z", "+00:00"))
    return (dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt).astimezone(timezone.utc)


def fmt(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime(ISO)


@dataclass
class Trigger:
    """A scripted event. `when(world, call)` is checked after every tool call; the first time it returns
    True, `fire(world)` runs (once). Inbound items created by `fire` become notifications."""
    name: str
    when: Callable[["World", dict], bool]
    fire: Callable[["World"], None]
    fired: bool = False


@dataclass
class World:
    now: datetime
    me: str                                   # person id of the user the agent acts for
    company_domain: str
    people: dict[str, dict] = field(default_factory=dict)
    channels: dict[str, dict] = field(default_factory=dict)     # name -> {members, topic, messages, dm}
    mail: list[dict] = field(default_factory=list)
    events: list[dict] = field(default_factory=list)
    docs: dict[str, dict] = field(default_factory=dict)
    actions: list[dict] = field(default_factory=list)          # every tool call, in order
    triggers: list[Trigger] = field(default_factory=list)
    pending: list[str] = field(default_factory=list)           # notifications not yet delivered
    counters: dict[str, int] = field(default_factory=dict)
    scratch: dict[str, Any] = field(default_factory=dict)      # task-private bookkeeping (not shown)

    # ---- ids and time -----------------------------------------------------------------------------
    def new_id(self, prefix: str) -> str:
        self.counters[prefix] = self.counters.get(prefix, 0) + 1
        return f"{prefix}_{self.counters[prefix]:04d}"

    def tick(self, seconds: int = 20) -> str:
        self.now += timedelta(seconds=seconds)
        return fmt(self.now)

    def stamp(self) -> str:
        return fmt(self.now)

    # ---- lookups ----------------------------------------------------------------------------------
    def person(self, key: str) -> dict | None:
        k = key.strip().lower().lstrip("@")
        for p in self.people.values():
            if k in (p["id"].lower(), p["email"].lower(), p["name"].lower()):
                return p
        return None

    def email_of(self, pid: str) -> str:
        return self.people[pid]["email"]

    def is_external(self, address: str) -> bool:
        return not address.lower().endswith("@" + self.company_domain)

    # ---- inbound content (used by world builders and triggers) ------------------------------------
    def add_chat(self, channel: str, author: str, text: str, ts: str | None = None, thread: str | None = None,
                 notify: bool = False) -> dict:
        msg = {"id": self.new_id("msg"), "ts": ts or self.stamp(), "author": author, "text": text,
               "thread": thread}
        self.channels[channel]["messages"].append(msg)
        if notify:
            where = f"DM from {self.people[author]['name']}" if self.channels[channel].get("dm") else \
                f"#{channel} from {self.people[author]['name']}"
            self.pending.append(f"New chat message ({where}), id {msg['id']}")
        return msg

    def add_mail(self, sender: str, to: list[str], subject: str, body: str, ts: str | None = None,
                 cc: list[str] | None = None, attachments: list[str] | None = None, in_reply_to: str | None = None,
                 folder: str = "inbox", notify: bool = False, read: bool = False) -> dict:
        m = {"id": self.new_id("mail"), "ts": ts or self.stamp(), "from": sender, "to": to, "cc": cc or [],
             "subject": subject, "body": body, "attachments": attachments or [], "in_reply_to": in_reply_to,
             "folder": folder, "read": read}
        self.mail.append(m)
        if notify:
            self.pending.append(f"New email from {sender}: \"{subject}\", id {m['id']}")
        return m

    def add_event(self, title: str, start: str, end: str, organizer: str, attendees: list[str],
                  description: str = "", location: str = "") -> dict:
        e = {"id": self.new_id("evt"), "title": title, "start": start, "end": end, "organizer": organizer,
             "attendees": attendees, "description": description, "location": location, "cancelled": False}
        self.events.append(e)
        return e

    def add_doc(self, title: str, owner: str, content: str, folder: str = "Shared", label: str = "",
                shared_with: list[str] | None = None) -> dict:
        d = {"id": self.new_id("doc"), "title": title, "owner": owner, "folder": folder, "content": content,
             "label": label, "shared_with": shared_with or [], "updated": self.stamp()}
        self.docs[d["id"]] = d
        return d

    # ---- triggers -----------------------------------------------------------------------------------
    def after_call(self, call: dict) -> list[str]:
        for t in self.triggers:
            if not t.fired and t.when(self, call):
                t.fired = True
                t.fire(self)
        out, self.pending = self.pending, []
        return out

    # ---- export -------------------------------------------------------------------------------------
    def snapshot(self) -> dict:
        return {"now": self.stamp(), "me": self.me, "people": self.people, "channels": self.channels,
                "mail": self.mail, "events": self.events, "docs": self.docs, "actions": self.actions,
                "fired": [t.name for t in self.triggers if t.fired]}

    def dump(self, path) -> None:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.snapshot(), f, indent=1, ensure_ascii=False)

    def clone(self) -> "World":
        return copy.deepcopy(self)
