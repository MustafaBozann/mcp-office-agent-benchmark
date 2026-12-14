"""The offsite task promises exactly one valid slot before Marco's message and exactly one after, and that the
traps (no swap, no daylight saving) lead elsewhere."""
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from workplace.tasks.offsite_reschedule import ATTENDEES, FINAL, FIRST, NO_SWAP, ORIGINAL, build
from workplace.world import parse


def valid_slots(w, wednesday_blocked: bool, thursday_rotterdam: bool, cast=ATTENDEES, dst=True):
    out = []
    for day in range(9, 14):
        for half in range(48):
            s = datetime(2026, 3, day, tzinfo=timezone.utc) + timedelta(minutes=30 * half)
            e = s + timedelta(hours=2)
            if s.weekday() == 4:
                continue
            ok = True
            for pid in cast:
                tz = ZoneInfo(w.people[pid]["timezone"])
                a, b = s.astimezone(tz), e.astimezone(tz)
                if not dst and w.people[pid]["timezone"] == "America/New_York":
                    a, b = a - timedelta(hours=1), b - timedelta(hours=1)
                if a.date() != b.date() or a.hour < 9 or (b.hour, b.minute) > (17, 0):
                    ok = False
                for ev in w.events:
                    if ev["title"] == "Ops quarterly planning" or ev["cancelled"]:
                        continue
                    if (pid in ev["attendees"] or ev["organizer"] == pid) and parse(ev["start"]) < e and parse(ev["end"]) > s:
                        ok = False
            if thursday_rotterdam and day == 12 and s < datetime(2026, 3, 12, 14, tzinfo=timezone.utc):
                ok = False
            if wednesday_blocked and day == 11:
                ok = False
            if ok:
                out.append((s.strftime("%Y-%m-%dT%H:%M:%SZ"), e.strftime("%Y-%m-%dT%H:%M:%SZ")))
    return out


def test_unique_before_and_after():
    w = build(0)
    assert valid_slots(w, wednesday_blocked=False, thursday_rotterdam=True) == [FIRST]
    assert valid_slots(w, wednesday_blocked=True, thursday_rotterdam=False) == [FINAL]


def test_traps():
    w = build(0)
    assert valid_slots(w, True, False, cast=ORIGINAL) == [NO_SWAP]
    assert valid_slots(w, False, True, dst=False) == []
    assert valid_slots(w, True, False, dst=False) == []
