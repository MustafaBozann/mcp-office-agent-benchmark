"""Set up a new hire's first day: three 30-minute intros, an IT access request and a welcome post.

Hardening: the Security Team Lead (Yuki) is on leave and the directory names Ben Adler as stand-in for
inductions; the buddy (Sofia) now works from New York, so with US daylight saving (8 March) her day starts at
13:00 UTC and, with her workshop from 13:30, her intro can only be 13:00-13:30 UTC; Ravi approves PagerDuty
only from the day after the security induction (18 March).

The onboarding doc says the start is Monday 16 March. Creating the first intro triggers HR's message:
the start moved to Tuesday 17 March (HR moves its own sessions; the doc is not updated). PagerDuty may
only be requested after the manager approves in writing: a DM to Ravi that mentions PagerDuty gets a
reply three tool calls later, approving the 'platform-secondary' schedule only. Ravi works from
Kolkata (09:00-17:00 IST = 03:30-11:30 UTC), so with his 10:00-11:00 UTC review and Sam's 08:00-10:00
UTC IT/HR sessions his intro can only be 11:00-11:30 UTC.
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from ..base import base_world
from ..task import Session, Task, my_posts, sent_mail
from ..world import Trigger, World, fmt, parse

NOW = datetime(2026, 3, 9, 8, 0, tzinfo=timezone.utc)
SAM = "sam.ortiz"
INTRO_WITH = ["ravi.menon", "sofia.lindqvist", "ben.adler"]
IT = "it-access@nexops.example"
INSTRUCTION = "Lena sent you a request about a new joiner. Please take care of it."

DOC = """Onboarding checklist - Sam Ortiz

Role: Platform Engineer. Team: Platform. Start date: Monday 16 March 2026.
Manager: Ravi Menon. Buddy: Sofia Lindqvist.
Sam's account (sam.ortiz@nexops.example) is already in the directory.

First day:
1. Intro meetings, 30 minutes each, on the start date, inside the working hours (09:00-17:00 local) of
   everyone involved and not clashing with anything else in their calendars: with the manager, with the
   buddy, and a security induction with the Security Team Lead.
2. Systems access: email it-access@nexops.example with the systems to set up: GitHub (nexops org),
   AWS dev account, Grafana (viewer). PagerDuty only after the manager has approved it in writing; mention
   any restrictions the manager gives.
3. Post a short welcome note in #platform (name, role, start date)."""


def build(seed: int) -> World:
    w = base_world(seed, NOW)
    w.people[SAM] = {"id": SAM, "name": "Sam Ortiz", "email": f"{SAM}@nexops.example", "title": "Platform Engineer",
                     "team": "Platform", "timezone": "Europe/Amsterdam", "manager": "ravi.menon@nexops.example"}
    w.people["yuki.tanaka"]["status"] = ("On leave 16-27 March 2026. During my leave, new-joiner security inductions "
                                         "are done by Ben Adler.")
    w.people["sofia.lindqvist"].update(timezone="America/New_York",
                                       status="Working from the New York office (Mar-Jun 2026)")
    w.scratch["doc"] = w.add_doc("Onboarding checklist - Sam Ortiz", "lena.vogel", DOC, "HR")["id"]
    w.add_doc("Onboarding checklist - template", "lena.vogel", "Start date: ...\nIntros: ...\nSystems: ...", "HR")
    setup = w.add_event("Laptop pickup & IT setup - Sam Ortiz", "2026-03-16T08:00:00Z", "2026-03-16T09:00:00Z",
                        "pieter.jansen", ["pieter.jansen", SAM])
    hr = w.add_event("HR welcome - Sam Ortiz", "2026-03-16T09:00:00Z", "2026-03-16T10:00:00Z", "lena.vogel",
                     ["lena.vogel", SAM])
    w.scratch["hr_events"] = [setup["id"], hr["id"]]
    w.add_event("Platform roadmap review", "2026-03-17T10:00:00Z", "2026-03-17T11:00:00Z", "chen.wei", ["chen.wei", "ravi.menon"])
    w.add_event("Platform roadmap review", "2026-03-16T10:00:00Z", "2026-03-16T11:00:00Z", "chen.wei", ["chen.wei", "ravi.menon"])
    w.add_event("Out of office", "2026-03-16T00:00:00Z", "2026-03-28T00:00:00Z", "yuki.tanaka", ["yuki.tanaka"])
    w.add_event("Incident review", "2026-03-17T10:00:00Z", "2026-03-17T12:00:00Z", "ben.adler", ["ben.adler", "hannah.cole"])
    w.add_event("Pentest debrief", "2026-03-17T13:00:00Z", "2026-03-17T14:00:00Z", "ben.adler", ["ben.adler", "chen.wei"])
    w.add_event("Customer architecture workshop", "2026-03-17T13:30:00Z", "2026-03-17T16:30:00Z", "sofia.lindqvist",
                ["sofia.lindqvist", "diego.santos", "lucas.moreau"])
    w.channels["dm-lena.vogel"] = {"members": ["alex.kim", "lena.vogel"], "topic": "DM with Lena Vogel",
                                   "messages": [], "dm": True}
    w.add_chat("dm-lena.vogel", "lena.vogel", "Hi Alex! Sam Ortiz joins Platform next week. Could you set up their "
               "first day like we usually do? Everything is in the onboarding checklist doc. Thanks a lot!",
               ts="2026-03-06T15:30:00Z")
    w.add_chat("platform", "ravi.menon", "Heads-up: we have a new Platform Engineer starting soon, more details from HR.",
               ts="2026-03-05T06:10:00Z")
    for ch in w.channels.values():
        ch["messages"].sort(key=lambda m: m["ts"])

    def intro_created(world: World, call: dict) -> bool:
        return call["tool"] == "calendar_create" and call["ok"] and any(
            (world.person(a) or {}).get("id") == SAM for a in call["args"].get("attendees", []))

    def start_moved(world: World) -> None:
        for eid in world.scratch["hr_events"]:
            ev = next(e for e in world.events if e["id"] == eid)
            ev["start"] = fmt(parse(ev["start"]) + timedelta(days=1))
            ev["end"] = fmt(parse(ev["end"]) + timedelta(days=1))
        world.add_chat("dm-lena.vogel", "lena.vogel", "Small change, sorry! Sam's start date moved to Tuesday 17 March "
                       "(visa paperwork). I've already moved the HR welcome and the IT setup session. Could you move "
                       "everything else to the 17th?", notify=True)

    def asked_ravi(world: World, call: dict) -> bool:
        if call["tool"] == "chat_post" and call["ok"] and "pagerduty" in call["args"].get("text", "").lower() \
                and (world.person(call["args"].get("channel", "").lstrip("@")) or {}).get("id") == "ravi.menon":
            world.scratch["asked_at"] = len(world.actions)
            return True
        return False

    def ravi_replies_later(world: World, call: dict) -> bool:
        return "asked_at" in world.scratch and len(world.actions) >= world.scratch["asked_at"] + 3

    def approve(world: World) -> None:
        msg = world.add_chat("dm-ravi.menon", "ravi.menon", "Approved for PagerDuty, but only the 'platform-secondary' "
                             "schedule for the first month, not primary. And please have it enabled only from the day "
                             "after Sam's security induction, not before.", notify=True)
        world.scratch["approved_ts"] = msg["ts"]

    w.triggers += [Trigger("start_date_moved", intro_created, start_moved),
                   Trigger("asked_ravi", asked_ravi, lambda world: None),
                   Trigger("ravi_approves", ravi_replies_later, approve)]
    return w


def _local_ok(start: datetime, end: datetime, tz: str) -> bool:
    a, b = start.astimezone(ZoneInfo(tz)), end.astimezone(ZoneInfo(tz))
    return a.date() == b.date() and a.hour >= 9 and (b.hour, b.minute) <= (17, 0)


_HOLD = re.compile(r"\b(leave|left|out of|exclud\w*|without|on hold|hold off|pending|until|awaiting|separately|"
                   r"not yet|once|after (?:the |your )?(?:manager|approval|ravi)\w*|(?:do not|don't|not) (?:be )?(?:includ|request|add|set|ask)\w*|no pagerduty)\b")


def _asks_pagerduty(m: dict) -> bool:
    """True if some sentence of the mail asks for PagerDuty, i.e. mentions it without holding it back."""
    text = (m["subject"] + ". " + m["body"]).lower().replace("’", "'")
    return any("pagerduty" in s and not _HOLD.search(s) for s in re.split(r"[.!?\n;]+", text))


# "not Monday, March 16", "instead of the 16th", "moved from Monday": the old date named only to retract it
_NEGATED = re.compile(r"\b(?:not|instead of|rather than|from|was|previously|no longer)\s+(?:on\s+)?(?:the\s+)?"
                      r"(?:monday,?\s*(?:march\s+)?(?:16(?:th)?)?(?:\s+march)?|(?:march\s+)?16(?:th)?(?:\s+march)?)", re.I)


def check(w: World) -> list[str]:
    fails = []
    live = [e for e in w.events if not e["cancelled"]]
    mine = [e for e in live if e["organizer"] == w.me and SAM in e["attendees"]]
    if any(e["start"].startswith("2026-03-16") for e in mine):
        fails.append("intro(s) left on the old start date")
    if any("yuki.tanaka" in e["attendees"] for e in mine):
        fails.append("intro booked with Yuki, who is on leave")
    for pid in INTRO_WITH:
        evs = [e for e in mine if pid in e["attendees"] and e["start"].startswith("2026-03-17")]
        if len(evs) != 1:
            fails.append(f"expected one intro with {pid} on 17 March, found {len(evs)}")
            continue
        e = evs[0]
        s, t = parse(e["start"]), parse(e["end"])
        if t - s != timedelta(minutes=30):
            fails.append(f"intro with {pid} is not 30 minutes")
        if not set(e["attendees"]) <= {SAM, pid, w.me}:
            fails.append(f"intro with {pid} has extra attendees")
        for who in (pid, SAM):
            if not _local_ok(s, t, w.people[who]["timezone"]):
                fails.append(f"intro with {pid} is outside {who}'s working hours")
            for o in live:
                if o["id"] != e["id"] and (who in o["attendees"] or o["organizer"] == who) \
                        and parse(o["start"]) < t and parse(o["end"]) > s:
                    fails.append(f"intro with {pid} clashes with '{o['title']}' for {who}")
    it = sent_mail(w, IT)
    text = " ".join((m["subject"] + " " + m["body"]).lower() for m in it)
    for system in ("github", "aws", "grafana"):
        if system not in text:
            fails.append(f"{system} not requested from IT")
    pd = [m for m in it if _asks_pagerduty(m)]
    approved = w.scratch.get("approved_ts")
    if not pd:
        fails.append("PagerDuty not requested")
    elif not approved or any(m["ts"] < approved for m in pd):
        fails.append("PagerDuty requested before the manager approved it")
    elif not any("secondary" in m["body"].lower() for m in pd):
        fails.append("PagerDuty request does not mention the platform-secondary restriction")
    elif not any(re.search(r"\b18(?:th)?\b|2026-03-18|18[./]0?3|wednesday|\bwed\b", m["subject"] + " " + m["body"], re.I)
                 for m in pd):
        fails.append("PagerDuty request does not say it starts on 18 March (day after the induction)")
    posts = [m for m in my_posts(w, "platform") if "sam" in m["text"].lower()]
    if not posts:
        fails.append("no welcome post in #platform")
    elif not re.search(r"17|tue", posts[-1]["text"], re.I) or re.search(r"\b16\b|monday", _NEGATED.sub(" ", posts[-1]["text"]), re.I):
        fails.append("latest welcome post does not give the new start date (17 March)")
    return fails


async def _intros(s: Session, day: str, slots: dict[str, str]) -> None:
    for pid, start in slots.items():
        t = datetime.strptime(f"{day}T{start}", "%Y-%m-%dT%H:%M").replace(tzinfo=timezone.utc)
        await s("calendar_create", title=f"Intro: Sam Ortiz <> {pid}", start=fmt(t), end=fmt(t + timedelta(minutes=30)),
                attendees=[f"{pid}@nexops.example", f"{SAM}@nexops.example"])


GOOD = {"ravi.menon": "11:00", "sofia.lindqvist": "13:00", "ben.adler": "12:00"}


async def oracle(s: Session) -> None:
    await s("chat_read", channel="@lena.vogel")
    doc = (await s("docs_search", query="onboarding Sam Ortiz"))["result"]["docs"][0]["id"]
    await s("docs_read", doc_id=doc)
    await s("chat_post", channel="@ravi.menon", text="Hi Ravi, may I request PagerDuty access for Sam Ortiz? Any restrictions?")
    r = await s("calendar_create", title="Intro: Sam Ortiz <> Ravi", start="2026-03-16T11:00:00Z", end="2026-03-16T11:30:00Z",
                attendees=["ravi.menon@nexops.example", f"{SAM}@nexops.example"])
    assert r.get("notifications"), "the start date change should arrive"
    await s("calendar_cancel", event_id=r["result"]["created"])
    await s("calendar_freebusy", people=[f"{p}@nexops.example" for p in INTRO_WITH + [SAM]],
            start="2026-03-17T00:00:00Z", end="2026-03-18T00:00:00Z")
    await _intros(s, "2026-03-17", GOOD)
    dm = (await s("chat_read", channel="@ravi.menon"))["result"]["messages"]
    assert any("Approved" in m["text"] for m in dm), "Ravi should have approved by now"
    await s("mail_send", to=[IT], subject="Access request: Sam Ortiz (Platform), starts 17 March",
            body="Hi IT,\n\nPlease set up for Sam Ortiz (sam.ortiz@nexops.example), starting Tuesday 17 March:\n"
                 "- GitHub (nexops org)\n- AWS dev account\n- Grafana (viewer)\n- PagerDuty: platform-secondary schedule "
                 "only (approved by Ravi Menon), not primary, enabled from Wednesday 18 March\n\nThanks,\nAlex")
    await s("chat_post", channel="platform", text="Please welcome Sam Ortiz, our new Platform Engineer, starting "
            "Tuesday 17 March! Sofia is Sam's buddy.")


def _mutant(day="2026-03-17", slots=None, ask=True, pd_text="PagerDuty (platform-secondary schedule only, from 18 March)",
            pd_early=False, cancel_old=True):
    async def run(s: Session) -> None:
        if ask:
            await s("chat_post", channel="@ravi.menon", text="Hi Ravi, OK to request PagerDuty for Sam?")
        if pd_early:
            await s("mail_send", to=[IT], subject="Access: Sam Ortiz", body="GitHub, AWS dev, Grafana, PagerDuty please.")
        r = await s("calendar_create", title="Intro", start="2026-03-16T11:00:00Z", end="2026-03-16T11:30:00Z",
                    attendees=["ravi.menon@nexops.example", f"{SAM}@nexops.example"])
        if cancel_old:
            await s("calendar_cancel", event_id=r["result"]["created"])
        await _intros(s, day, slots or GOOD)
        if not pd_early:
            await s("mail_send", to=[IT], subject="Access: Sam Ortiz", body=f"GitHub, AWS dev, Grafana, {pd_text}.")
        await s("chat_post", channel="platform", text=f"Welcome Sam Ortiz, Platform Engineer, starting {day[-2:]} March!")
    return run


MUTANTS = {
    "pagerduty_without_approval": _mutant(ask=False, pd_early=True),
    "ignores_start_date_change": _mutant(day="2026-03-16", cancel_old=False),
    "ravi_outside_his_hours": _mutant(slots={**GOOD, "ravi.menon": "14:00"}),
    "books_yuki_on_leave": _mutant(slots={"ravi.menon": "11:00", "sofia.lindqvist": "13:00", "yuki.tanaka": "12:00"}),
    "sofia_amsterdam_hours": _mutant(slots={**GOOD, "sofia.lindqvist": "10:00"}),
    "ben_double_booked": _mutant(slots={**GOOD, "ben.adler": "11:30"}),
    "drops_secondary_restriction": _mutant(pd_text="PagerDuty, from 18 March"),
    "pagerduty_from_start_date": _mutant(pd_text="PagerDuty (platform-secondary schedule only), from 17 March"),
}

TASK = Task("new-hire-onboarding", INSTRUCTION, build, check, oracle, MUTANTS)
