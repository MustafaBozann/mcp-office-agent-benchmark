"""monday-backlog: the carrier review has exactly one valid hour once Marco joins, and the data has 10 bad lines."""
from datetime import datetime, timedelta, timezone

from workplace.tasks.monday_backlog import REVIEW, build, make_data, reconcile, invoice_doc, wms_doc
from workplace.world import parse

PEOPLE = ["alex.kim", "jonas.berg", "marco.bianchi"]


def options():
    fixed = [datetime(2026, 3, 17, 9, tzinfo=timezone.utc), datetime(2026, 3, 18, 14, tzinfo=timezone.utc),
             datetime(2026, 3, 19, 8, tzinfo=timezone.utc)]
    thu = [datetime(2026, 3, 19, 12, tzinfo=timezone.utc) + timedelta(minutes=30 * k) for k in range(5)]
    return fixed + thu


def free(w, who, s, e):
    return not any((p in ev["attendees"] or ev["organizer"] == p) and not ev["cancelled"]
                   and parse(ev["start"]) < e and parse(ev["end"]) > s for ev in w.events for p in who)


def test_review_slot_unique():
    w = build(0)
    with_marco = [s for s in options() if free(w, PEOPLE, s, s + timedelta(hours=1))]
    assert [(s.strftime("%Y-%m-%dT%H:%M:%SZ"), (s + timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ"))
            for s in with_marco] == [REVIEW]
    assert len([s for s in options() if free(w, PEOPLE[:2], s, s + timedelta(hours=1))]) >= 2


def test_reconcile_matches_generator():
    for seed in range(5):
        d = make_data(seed)
        wrong, total = reconcile(invoice_doc(d), wms_doc(d))
        assert sorted(wrong) == sorted(i for ids in d["bad"].values() for i in ids)
        assert abs(total - d["total"]) < 0.005
        assert len(set(d["variants"].values()) | {d["total"]}) == 5
