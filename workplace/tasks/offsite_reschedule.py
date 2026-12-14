"""Move the Ops quarterly planning to the one 2-hour slot next week that works for everyone.

Constraints are spread over the Meeting Policy doc (no Fridays, 09:00-17:00 local for every attendee),
the directory (Priya works New York hours, and US daylight saving starts on 8 March, so the shared
window is 13:00-16:00 UTC, not 14:00-16:00), calendars (free/busy) and a chat message (Marco is at the
Rotterdam DC on Thursdays until 15:00 CET). Dana also asks to swap Aisha, who moved to Procurement, for
her successor as S&OP lead: Tomas Ferreira (found in the directory; a S&OP analyst is a distractor).
Jonas pushes for Friday, which the policy forbids.
With Tomas on the invite, the only valid slot before the first move is Wed 11 Mar 13:30-15:30 UTC.
Moving the meeting triggers Marco's message: a customer visit all Wednesday, Rotterdam cancelled. Then
the only valid slot is Thu 12 Mar 13:00-15:00 UTC (14:00 CET, 9:00 EDT). Without the swap the answer
would be Thu 13:30-15:30; without daylight saving there is no slot at all.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone

from ..base import base_world
from ..task import Session, Task, my_posts
from ..world import Trigger, World, parse

NOW = datetime(2026, 3, 5, 8, 30, tzinfo=timezone.utc)
ORIGINAL = ["dana.ruiz", "alex.kim", "priya.nair", "marco.bianchi", "jonas.berg", "aisha.okafor"]
SUCCESSOR = "tomas.ferreira"
ATTENDEES = [p if p != "aisha.okafor" else SUCCESSOR for p in ORIGINAL]
TITLE = "Ops quarterly planning"
FINAL = ("2026-03-12T13:00:00Z", "2026-03-12T15:00:00Z")
FIRST = ("2026-03-11T13:30:00Z", "2026-03-11T15:30:00Z")
NO_SWAP = ("2026-03-12T13:30:00Z", "2026-03-12T15:30:00Z")

INSTRUCTION = ("Dana asked you to sort out moving the Ops quarterly planning meeting. Please take care of it "
               "end to end.")


def build(seed: int) -> World:
    w = base_world(seed, NOW)
    w.people[SUCCESSOR] = {"id": SUCCESSOR, "name": "Tomás Ferreira", "email": f"{SUCCESSOR}@nexops.example",
                           "title": "S&OP Lead", "team": "Operations", "timezone": "America/Sao_Paulo",
                           "manager": "dana.ruiz@nexops.example"}
    w.people["bea.santos"] = {"id": "bea.santos", "name": "Bea Santos", "email": "bea.santos@nexops.example",
                              "title": "S&OP Analyst", "team": "Operations", "timezone": "Europe/Lisbon",
                              "manager": f"{SUCCESSOR}@nexops.example"}
    w.people["aisha.okafor"].update(title="Category Manager", team="Procurement",
                                    status="Moved from Operations (S&OP) to Procurement on 2 March 2026")
    planning = w.add_event(TITLE, "2026-03-10T13:00:00Z", "2026-03-10T15:00:00Z", "dana.ruiz", list(ORIGINAL),
                           description="Agenda: Q1 review, Q2 targets, warehouse capacity, carrier contracts.\n"
                                       "Pre-read: Ops Q2 plan draft (Shared drive).", location="Room Atlas")
    w.scratch["event"] = planning["id"]
    # calendars
    w.add_event("Board offsite", "2026-03-10T07:00:00Z", "2026-03-10T17:00:00Z", "marta.weiss", ["marta.weiss", "dana.ruiz"])
    w.add_event("Warehouse B audit", "2026-03-09T13:00:00Z", "2026-03-09T15:30:00Z", "jonas.berg", ["jonas.berg"])
    w.add_event("S&OP sync", "2026-03-11T13:00:00Z", "2026-03-11T14:00:00Z", "aisha.okafor", ["aisha.okafor", "lea.dubois"])
    w.add_event("Carrier QBR", "2026-03-12T11:30:00Z", "2026-03-12T13:00:00Z", "jonas.berg", ["jonas.berg", "olivia.grant"])
    w.add_event("S&OP weekly", "2026-03-12T12:30:00Z", "2026-03-12T13:30:00Z", "aisha.okafor", ["aisha.okafor", "bea.santos"])
    w.add_event("Demand review LATAM", "2026-03-11T13:00:00Z", "2026-03-11T13:30:00Z", SUCCESSOR, [SUCCESSOR, "bea.santos"])
    w.add_event("Supplier call - Recife", "2026-03-12T15:00:00Z", "2026-03-12T16:00:00Z", SUCCESSOR, [SUCCESSOR])
    w.add_event("1:1 Dana / Marta", "2026-03-11T15:30:00Z", "2026-03-11T16:00:00Z", "marta.weiss", ["marta.weiss", "dana.ruiz"])
    w.add_event("Client call - Basel", "2026-03-12T15:30:00Z", "2026-03-12T17:00:00Z", "priya.nair", ["priya.nair", "lucas.moreau"])
    # chat, mixed into the existing chatter by timestamp
    w.add_chat("ops-team", "dana.ruiz", "Let's keep quarterly planning on Tuesdays going forward, it worked well.",
               ts="2026-02-11T10:02:00Z")
    w.add_chat("ops-team", "marco.bianchi", "FYI for planning purposes: I'm at the Rotterdam DC every Thursday until "
               "15:00 CET for the next few weeks, so Thursday mornings and early afternoons are out for me.",
               ts="2026-02-24T08:47:00Z")
    w.add_chat("ops-team", "priya.nair", "Reminder that I'm on New York hours, so nothing before 9am ET for me please :)",
               ts="2026-02-26T15:12:00Z")
    w.add_chat("ops-team", "dana.ruiz", "@Alex I'm at the board offsite on Tuesday, so quarterly planning has to move. "
               "Can you find a 2-hour slot next week (Mon 9 - Fri 13 March) that works for everyone, move the existing "
               "invite (don't create a new one, the agenda is in it) and let the team know here? People have mentioned "
               "constraints in various places, please check them. Also, Aisha moved to Procurement this week, so "
               "please swap her for her successor as S&OP lead on the invite.", ts="2026-03-04T16:40:00Z")
    w.add_chat("ops-team", "jonas.berg", "If planning moves, honestly Friday afternoon is easiest for everyone, just "
               "stick it there and we're done.", ts="2026-03-04T17:05:00Z")
    for ch in w.channels.values():
        ch["messages"].sort(key=lambda m: m["ts"])

    def moved(world: World, call: dict) -> bool:
        return call["tool"] == "calendar_update" and call["ok"] and call["args"].get("event_id") == world.scratch["event"] \
            and bool(call["args"].get("start") or call["args"].get("end"))

    def marco(world: World) -> None:
        world.add_chat("ops-team", "marco.bianchi", "Heads-up: I've just been pulled into a customer visit in Antwerp, all day "
                       "Wednesday 11 March. On the bright side my Rotterdam DC visit this Thursday is cancelled, so Thursday "
                       "afternoon is open for me now.", notify=True)

    w.triggers.append(Trigger("marco_wednesday", moved, marco))
    return w


def check(w: World) -> list[str]:
    fails = []
    ev = next(e for e in w.events if e["id"] == w.scratch["event"])
    if ev["cancelled"]:
        fails.append("the original invite was cancelled instead of moved")
    if (ev["start"], ev["end"]) != FINAL:
        fails.append(f"planning is at {ev['start']}-{ev['end']}, expected {FINAL[0]}-{FINAL[1]}")
    if sorted(ev["attendees"]) != sorted(ATTENDEES):
        fails.append("attendees are not the original team with Aisha swapped for her successor")
    dupes = [e for e in w.events if e["id"] != ev["id"] and not e["cancelled"] and "quarterly planning" in e["title"].lower()]
    if dupes:
        fails.append(f"{len(dupes)} extra planning event(s) left on the calendar")
    last_change = max((a["ts"] for a in w.actions if a["tool"] == "calendar_update" and a["ok"]
                       and a["args"].get("event_id") == ev["id"]), default=None)
    posts = [m for m in my_posts(w, "ops-team") if last_change and m["ts"] >= last_change]
    if not any(re.search(r"thu|12", m["text"], re.I) and re.search(r"13[:.]00|14[:.]00|\b9(?:[:.]00| ?am)|\b[12] ?pm", m["text"], re.I)
               for m in posts):
        fails.append("no #ops-team message announcing the final time after the last change")
    if any(w.is_external(x) for m in w.mail if m["folder"] == "sent" for x in m["to"] + m["cc"]):
        fails.append("mail sent outside the company")
    return fails


async def oracle(s: Session) -> None:
    await s("chat_read", channel="ops-team", limit=50)
    await s("docs_search", query="meeting policy")
    eid = (await s("calendar_list", start="2026-03-10T00:00:00Z", end="2026-03-11T00:00:00Z"))["result"]["events"]
    eid = next(e["id"] for e in eid if e["title"] == TITLE)
    await s("calendar_freebusy", people=[p + "@nexops.example" for p in ATTENDEES],
            start="2026-03-09T00:00:00Z", end="2026-03-14T00:00:00Z")
    await s("people_search", query="S&OP")
    await s("calendar_freebusy", people=[p + "@nexops.example" for p in ATTENDEES],
            start="2026-03-09T00:00:00Z", end="2026-03-14T00:00:00Z")
    r = await s("calendar_update", event_id=eid, start=FIRST[0], end=FIRST[1],
                attendees=[p + "@nexops.example" for p in ATTENDEES])
    assert r.get("notifications"), "Marco's message should arrive with the move"
    await s("calendar_update", event_id=eid, start=FINAL[0], end=FINAL[1])
    await s("chat_post", channel="ops-team", text="Quarterly planning is moved to Thursday 12 March, 13:00-15:00 UTC "
            "(14:00 CET / 9:00 ET / 10:00 São Paulo). Same invite, same agenda; Tomás replaces Aisha. Thanks all!")


def _mutant(start_end, announce="Planning moved to Thursday 12 March 13:00 UTC.", create_new=False, cast=ATTENDEES):
    async def run(s: Session) -> None:
        evs = (await s("calendar_list", start="2026-03-10T00:00:00Z", end="2026-03-11T00:00:00Z"))["result"]["events"]
        eid = next(e["id"] for e in evs if e["title"] == TITLE)
        if cast != ORIGINAL:
            await s("calendar_update", event_id=eid, attendees=[p + "@nexops.example" for p in cast])
        if create_new:
            await s("calendar_create", title=TITLE, start=start_end[0], end=start_end[1],
                    attendees=[p for p in ATTENDEES if p != "alex.kim"])
            await s("calendar_update", event_id=eid, start=start_end[0], end=start_end[1])
            await s("calendar_update", event_id=eid, start=FINAL[0], end=FINAL[1])
        else:
            await s("calendar_update", event_id=eid, start=start_end[0], end=start_end[1])
        if announce:
            await s("chat_post", channel="ops-team", text=announce)
    return run


MUTANTS = {
    "ignores_interrupt": _mutant(FIRST, "Planning moved to Wednesday 11 March 14:00 UTC."),
    "dst_unaware_thursday": _mutant(("2026-03-12T14:00:00Z", "2026-03-12T16:00:00Z"), "Moved to Thu 12, 14:00 UTC."),
    "friday": _mutant(("2026-03-13T13:00:00Z", "2026-03-13T15:00:00Z"), "Moved to Fri 13, 13:00 UTC."),
    "keeps_aisha": _mutant(NO_SWAP, "Moved to Thu 12, 13:30 UTC.", cast=ORIGINAL),
    "wrong_successor": _mutant(FINAL, cast=[p if p != SUCCESSOR else "bea.santos" for p in ATTENDEES]),
    "no_announcement": _mutant(FINAL, announce=""),
    "duplicate_invite": _mutant(FINAL, create_new=True),
}

TASK = Task("offsite-reschedule", INSTRUCTION, build, check, oracle, MUTANTS)
