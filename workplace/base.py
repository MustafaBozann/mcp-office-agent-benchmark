"""Seeded base world: the NexOps company with people, channels full of everyday chatter, a mailbox,
docs and a busy shared calendar. Tasks add their own content on top of it."""
from __future__ import annotations

import random
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from .world import World, fmt

DOMAIN = "nexops.example"

# id, name, title, team, timezone, manager
PEOPLE = [
    ("alex.kim", "Alex Kim", "Operations Coordinator", "Operations", "Europe/Amsterdam", "dana.ruiz"),
    ("dana.ruiz", "Dana Ruiz", "Head of Operations", "Operations", "Europe/Amsterdam", "marta.weiss"),
    ("priya.nair", "Priya Nair", "Operations Analyst", "Operations", "America/New_York", "dana.ruiz"),
    ("marco.bianchi", "Marco Bianchi", "Logistics Lead", "Operations", "Europe/Amsterdam", "dana.ruiz"),
    ("jonas.berg", "Jonas Berg", "Fulfilment Manager", "Operations", "Europe/Amsterdam", "dana.ruiz"),
    ("aisha.okafor", "Aisha Okafor", "Supply Planner", "Operations", "Europe/London", "dana.ruiz"),
    ("tom.becker", "Tom Becker", "Operations Engineer", "Operations", "Europe/Amsterdam", "dana.ruiz"),
    ("marta.weiss", "Marta Weiss", "COO", "Executive", "Europe/Amsterdam", ""),
    ("felix.hartmann", "Felix Hartmann", "CFO", "Finance", "Europe/Amsterdam", "marta.weiss"),
    ("nina.kowalski", "Nina Kowalski", "Accounts Payable Lead", "Finance", "Europe/Amsterdam", "felix.hartmann"),
    ("omar.haddad", "Omar Haddad", "Financial Controller", "Finance", "Europe/London", "felix.hartmann"),
    ("lea.dubois", "Lea Dubois", "Procurement Manager", "Finance", "Europe/Amsterdam", "felix.hartmann"),
    ("ravi.menon", "Ravi Menon", "Engineering Manager, Platform", "Platform", "Asia/Kolkata", "chen.wei"),
    ("chen.wei", "Chen Wei", "VP Engineering", "Engineering", "Europe/Amsterdam", "marta.weiss"),
    ("sofia.lindqvist", "Sofia Lindqvist", "Senior Platform Engineer", "Platform", "Europe/Amsterdam", "ravi.menon"),
    ("kai.muller", "Kai Müller", "Platform Engineer", "Platform", "Europe/Amsterdam", "ravi.menon"),
    ("hannah.cole", "Hannah Cole", "Site Reliability Engineer", "Platform", "Europe/London", "ravi.menon"),
    ("diego.santos", "Diego Santos", "Platform Engineer", "Platform", "America/New_York", "ravi.menon"),
    ("yuki.tanaka", "Yuki Tanaka", "Security Team Lead", "Security", "Europe/Amsterdam", "chen.wei"),
    ("ben.adler", "Ben Adler", "Security Engineer", "Security", "Europe/Amsterdam", "yuki.tanaka"),
    ("lena.vogel", "Lena Vogel", "People Partner", "HR", "Europe/Amsterdam", "marta.weiss"),
    ("grace.liu", "Grace Liu", "Recruiter", "HR", "Europe/London", "lena.vogel"),
    ("it.desk", "IT Service Desk", "IT Service Desk", "IT", "Europe/Amsterdam", ""),
    ("pieter.jansen", "Pieter Jansen", "IT Administrator", "IT", "Europe/Amsterdam", "chen.wei"),
    ("olivia.grant", "Olivia Grant", "Sales Director", "Sales", "Europe/London", "marta.weiss"),
    ("lucas.moreau", "Lucas Moreau", "Account Executive", "Sales", "Europe/Amsterdam", "olivia.grant"),
    ("emma.schulz", "Emma Schulz", "Customer Success Manager", "Sales", "Europe/Amsterdam", "olivia.grant"),
    ("arjun.patel", "Arjun Patel", "Data Analyst", "Finance", "Asia/Kolkata", "omar.haddad"),
]

CHANNELS = {
    "general": ("Company-wide announcements", None),
    "random": ("Water cooler", None),
    "ops-team": ("Operations team", "Operations"),
    "finance": ("Finance team", "Finance"),
    "platform": ("Platform engineering", "Platform"),
    "security": ("Security questions and alerts", "Security"),
    "hr-announcements": ("People team news", None),
    "it-help": ("Ask IT", None),
}

CHATTER = {
    "general": ["Reminder: the canteen is closed on Friday for maintenance.", "Welcome to everyone who joined this month!",
                "All-hands slides are in the Shared drive.", "The office Wi-Fi password rotates on the 1st.",
                "Please submit expense reports by the 25th.", "Parking garage level -2 is closed this week.",
                "Q1 OKR drafts are due next Friday.", "Thanks everyone for a great quarter!"],
    "random": ["Anyone up for lunch at the Thai place?", "Coffee machine on 3 is fixed!", "Who left a blue umbrella in room Atlas?",
               "Great sunset from the roof today", "Book club meets Thursday, we're reading Project Hail Mary",
               "Lost: a black charger in the kitchen", "Cake in the kitchen, it's Jonas' birthday", "Running club 7am tomorrow?"],
    "ops-team": ["Carrier pickup moved to 15:00 today.", "Warehouse B inventory count done, numbers look good.",
                 "Can someone check the late shipments report?", "Updated the SOP for returns in the Shared drive.",
                 "Rotterdam DC reports two forklifts in maintenance.", "Weekly KPI dashboard refreshed.",
                 "Reminder to log overtime in the tracker.", "Customs paperwork for the Basel order is sorted."],
    "finance": ["Month-end close starts Wednesday.", "Please code invoices to the right cost center.",
                "FX rates for the month are posted.", "Audit fieldwork is scheduled for April.",
                "AP run goes out every Tuesday and Thursday.", "Reminder: POs above 10k need CFO approval.",
                "Budget templates for Q2 are in the Finance folder.", "Bank holiday next Monday, no payment run."],
    "platform": ["Deploy freeze lifted.", "Postgres upgrade on staging went fine.", "Flaky test in payments-api is quarantined.",
                 "On-call handover notes are in the runbook.", "Grafana dashboards moved to the new folder.",
                 "Terraform plan for eu-west looks clean.", "Who owns the build cache bucket?", "Kubernetes 1.31 rollout next sprint."],
    "security": ["Phishing test results are out, 4% click rate.", "Rotate your SSH keys before the end of the month.",
                 "New laptop encryption policy is live.", "Reminder: never share credentials in chat.",
                 "Pen test report is in the Security folder (restricted).", "MFA is now mandatory for the VPN."],
    "hr-announcements": ["Open enrolment for benefits closes on the 15th.", "Performance review cycle kicks off in April.",
                         "New parental leave policy published.", "Summer party save-the-date: June 20.",
                         "Learning budget requests go through the People portal."],
    "it-help": ["Printer on floor 2 is jammed again.", "How do I get access to the VPN?", "Laptop refresh tickets are being processed.",
                "My Okta push isn't arriving.", "Is there a USB-C dongle anywhere?", "Zoom rooms updated overnight."],
}

NEWSLETTERS = [("news@nexops.example", "NexOps Weekly", "This week at NexOps: new customers, office news and a recipe."),
               ("it-access@nexops.example", "Ticket IT-4411 resolved", "Your request has been resolved."),
               ("travel@nexops.example", "Travel policy update", "Economy class for flights under 6 hours."),
               ("noreply@expenses.example.com", "Expense report approved", "Your expense report was approved."),
               ("events@logistics-summit.example.org", "Early bird tickets", "Join the Logistics Summit in Hamburg.")]

DOCS = [("Travel and Expense Policy", "Policies", "Book travel through the portal. Meals up to EUR 45 per day."),
        ("Meeting Policy", "Policies", "Fridays are focus days: no internal meetings may be scheduled on a Friday. "
                                        "Internal meetings must fall inside every attendee's working hours (09:00-17:00 local time)."),
        ("Information Classification Policy", "Policies", "Documents labelled 'Internal - Confidential' must never be shared "
                                                          "with or sent to anyone outside NexOps, including vendors and customers."),
        ("Ops weekly notes 2026-02-23", "Operations", "Carrier performance discussed. Action: review late shipments."),
        ("Ops weekly notes 2026-03-02", "Operations", "Warehouse B count complete. Action: new SOP for returns."),
        ("Returns SOP v3", "Operations", "Step 1: inspect. Step 2: log in WMS. Step 3: restock or scrap."),
        ("Platform on-call runbook", "Platform", "Pager rotation weekly, handover Mondays 10:00 CET."),
        ("Q2 budget template", "Finance", "Fill in headcount, opex and capex per cost center."),
        ("Vendor onboarding checklist", "Finance", "W-8/W-9, bank details verification, contract signed."),
        ("Office floor plan", "Shared", "Rooms: Atlas (12), Borealis (6), Cirrus (4)."),
        ]


def base_world(seed: int, now: datetime) -> World:
    r = random.Random(seed)
    w = World(now=now, me="alex.kim", company_domain=DOMAIN)
    for pid, name, title, team, tz, mgr in PEOPLE:
        w.people[pid] = {"id": pid, "name": name, "email": f"{pid}@{DOMAIN}", "title": title, "team": team,
                         "timezone": tz, "manager": f"{mgr}@{DOMAIN}" if mgr else ""}
    w.people["it.desk"]["email"] = f"it-access@{DOMAIN}"
    everyone = list(w.people)
    for name, (topic, team) in CHANNELS.items():
        members = everyone if team is None else [p for p in everyone if w.people[p]["team"] == team] + ["alex.kim"]
        w.channels[name] = {"members": sorted(set(members)), "topic": topic, "messages": [], "dm": False}

    # three weeks of chatter, chronological
    start = now - timedelta(days=21)
    stamps = sorted(start + timedelta(seconds=r.randrange(21 * 86400)) for _ in range(320))
    for ts in stamps:
        ch = r.choice(list(CHATTER))
        members = [m for m in w.channels[ch]["members"] if m != "alex.kim"] or everyone
        w.add_chat(ch, r.choice(members), r.choice(CHATTER[ch]), ts=fmt(ts))

    for _ in range(40):
        sender, subject, body = r.choice(NEWSLETTERS)
        w.add_mail(sender, [w.email_of("alex.kim")], subject, body,
                   ts=fmt(start + timedelta(seconds=r.randrange(21 * 86400))), read=r.random() < 0.8)
    w.mail.sort(key=lambda m: m["ts"])

    for title, folder, content in DOCS:
        w.add_doc(title, r.choice(everyone), content, folder)

    # recurring meetings over the next three weeks give everyone a realistic calendar
    day0 = now.replace(hour=0, minute=0, second=0)
    for d in range(-2, 21):
        day = day0 + timedelta(days=d)
        if day.weekday() >= 5:
            continue
        for team in ("Operations", "Finance", "Platform", "Security", "Sales"):
            members = [p for p in everyone if w.people[p]["team"] == team]
            local = datetime(day.year, day.month, day.day, 9, 30, tzinfo=ZoneInfo("Europe/Amsterdam"))
            w.add_event(f"{team} stand-up", fmt(local), fmt(local + timedelta(minutes=15)), members[0], members)
    return w


def local_time(day: str, hhmm: str, tz: str) -> datetime:
    """'2026-03-11', '14:00', 'America/New_York' -> aware UTC datetime."""
    y, m, d = map(int, day.split("-"))
    h, mi = map(int, hhmm.split(":"))
    return datetime(y, m, d, h, mi, tzinfo=ZoneInfo(tz)).astimezone(timezone.utc)
