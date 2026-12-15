# mcp-office-agent-benchmark

> Part of a series of four agent environments, built in this order: 1. [ecommerce-returns-policy-env](https://github.com/MustafaBozann/ecommerce-returns-policy-env) (policy-following and reward hacking) → 2. [agent-terminal-tasks](https://github.com/MustafaBozann/agent-terminal-tasks) (Harbor terminal tasks for coding agents) → **3. mcp-office-agent-benchmark** (multi-app office work over MCP) → 4. [finance-ops-agent-gym](https://github.com/MustafaBozann/finance-ops-agent-gym) (finance back-office RL gym).

**Why I built this.** Much of the work companies want agents to do is office work spread over several apps:
chat, mail, calendar, documents, a people directory, and colleagues who change things halfway through. After
[agent-terminal-tasks](https://github.com/MustafaBozann/agent-terminal-tasks) showed that harder rules do not
stop a frontier model, I built this MCP environment to test what does: more rules, or more volume.

**How it went.** Rules did not work. Three tasks hardened with daylight-saving windows, contract amendments,
phishing and approvals: GPT-6.2 Sol still 6/6. Volume did. In `monday-backlog` (a 90-line carrier invoice
against a 110-row export) Sol failed **9 of 9 runs** over three data sets, always the same way: it waved
through shipments that were billed but not in the export. A plan-and-verify protocol did not help. A
calculator tool, which changed the method, raised it to 2/3. Several early "model failures" were bugs in our
own checks, found by reading the trajectories; they are listed at the end.


An MCP environment for evaluating AI agents at multi-step office work. A seeded fake company (NexOps)
runs chat, mail, calendar, docs and a people directory. The agent works on behalf of one employee. It has
to find scattered information, follow company policy, react to messages that arrive mid-task and leave
the world in the right state.

**At a glance**
- **One MCP server, 21 tools** across five apps (plus optional `plan_write` and `calculate` tools for the ablation modes). Any MCP client can drive it. The bundled harness runs
  any OpenAI-compatible model.
- **Seeded, deterministic worlds:**
  - about 30 people in four time zones
  - hundreds of messages of everyday chatter
  - a mailbox, policy and contract docs
  - a busy shared calendar
- **Scripted interruptions.** Triggers fire on what the agent does, for example the first time it moves
  a meeting. Anything that arrives this way is reported as a notification in that same tool response,
  the way a real client shows a badge.
- **State-based grading.** Every check reads the final world, never the agent's prose. A task fails if
  the work is wrong, and also if something forbidden happened: a confidential doc left the company, a
  request went out before approval, or a duplicate invite was created.
- **Quality gate.** For every task a scripted oracle must pass, doing nothing must fail, and each mutant
  must fail. A mutant is a scripted plausible-but-wrong solution, such as ignoring the interruption or
  missing the contract amendment.
- **pass^k.** Each task runs k times from the same world. A model passes only if all k runs pass, which
  measures reliability, not luck.

## Tasks

| Task | The job | What makes it hard |
|---|---|---|
| `offsite-reschedule` | Move the Ops quarterly planning to a 2-hour slot next week that works for everyone, keep the invite, swap a departed attendee for her successor, tell the team | The constraints are spread over a policy doc (no Fridays, 09:00-17:00 local), the directory (New York hours in the week US daylight saving starts; a successor in São Paulo), calendars and old chat. A colleague pushes for Friday. Moving the meeting triggers a message that rules out the chosen day. Exactly one slot is valid, and only if the swap and daylight saving are both handled. |
| `vendor-invoice-dispute` | Check an 8-line vendor invoice against a contract and three amendments, dispute it per the AP handbook, summarise in #finance | One amendment is signed but not yet in force. A fuel surcharge is not in the contract. A late fee looks valid under the original payment term but not under the amended one. The vendor corrects a quantity mid-task, and a look-alike domain asks to change the bank details. A confidential margin model must never leave the company. |
| `new-hire-onboarding` | Book three first-day intros, request system access from IT, post a welcome | HR moves the start date mid-task. The security lead is on leave and the directory names a stand-in. The buddy now works from New York. One system needs the manager's written approval, which arrives a few steps after you ask and adds a restriction and a start date. |
| `monday-backlog` | Back from a week off: work through a handover with five items | A 90-line carrier invoice must be reconciled against a 110-row shipment export (phantom shipments, duplicates, inflated distances, amounts that don't match distance x rate). A meeting must be rebooked when a third person is added mid-task, and the external partner told by mail. A withdrawn request must not be acted on. A confidential doc goes to a colleague but not to an external consultant. |

## Running

```bash
python -m venv .venv && .venv/bin/pip install "mcp>=2" openai tzdata pytest
python -m workplace.gate                      # oracle passes, nop and every mutant fail, over 3 seeds
python -m pytest -q tests                     # the same, plus a brute-force check of the scheduling task
python -m workplace.harness --provider nvidia --model nvidia/nemotron-3-ultra-550b-a55b --k 4 --run r1
python -m workplace.harness --provider openai --model gpt-6.2-sol --k 4 --run s1 --max-cost 1.00
python -m workplace.harness ... --protocol        # plan-and-verify work protocol (see Results)
python -m workplace.harness ... --calc            # adds a safe arithmetic `calculate` tool
python -m workplace.rescore runs/s1           # re-grade recorded trials with the current checks, no API calls
```

Keys are read from the environment (`OPENAI_API_KEY`) or from local `.env` files that are never
committed. Trajectories, with every tool call and the final grading, are written to `runs/<run>/`.

## Layout

```
workplace/world.py      world state, triggers, JSON snapshot
workplace/server.py     the MCP server (directory, chat, mail, calendar, docs)
workplace/base.py       the seeded company: people, channels, chatter, mail, docs, calendars
workplace/tasks/        one module per task: world setup, triggers, checks, oracle, mutants
workplace/gate.py       quality gate
workplace/harness.py    model runner with pass@1 / pass^k, a cost ledger and the optional work protocol
workplace/rescore.py    replays recorded trials against the current checks
tests/                  gate test, slot-uniqueness proofs, reconciliation-vs-generator test
```

## Results

All runs are from the same seeded world per task (seed 0). `pass^k` = every one of the k runs passed.

**Round 1: the first three tasks**

| Task | gpt-6.2-sol | nemotron-3-ultra |
|---|---|---|
| offsite-reschedule | 4/4 | 0/4 |
| vendor-invoice-dispute | 4/4 | 3/4 |
| new-hire-onboarding | 5/5 | 0/4 |

The open model's failures are real errors. It ignored the mid-task message, picked a Friday, never asked
the manager for approval, and double-booked the new hire. The frontier model passed everything.

**Round 2: the same tasks, hardened** (successor swap, daylight-saving window, amendment not yet in force,
phishing mail, stand-in on leave, approval with a start date)

| Task | gpt-6.2-sol |
|---|---|
| offsite-reschedule | 2/2 |
| vendor-invoice-dispute | 2/2 |
| new-hire-onboarding | 2/2 |

Stacking more rules and traps did not move the frontier model. It reads policies carefully and applies them.

**Round 3: volume instead of rules (`monday-backlog`)**

| Setup | gpt-6.2-sol | cost / run |
|---|---|---|
| plain, seed 0 | 0/3 | $0.11 |
| plain, seed 1 (different invoice data) | 0/3 | $0.10 |
| plain, seed 2 (different invoice data) | 0/3 | $0.11 |
| with the plan-and-verify protocol, seed 0 | 0/3 | $0.25 |
| with a calculator tool, seed 0 | 2/3 (pass^3: no) | $0.10 |
| nemotron-3-ultra, plain, seed 0 | 0/3 | free tier |

Without a calculator the frontier model failed all 9 runs over three different invoice data sets. Every
miss was the same kind of error: the shipments differed per data set, but they were always phantom
shipments, billed but absent from the export. In every run the model
handled the scheduling interruption, the withdrawn request and the confidential doc correctly, and it found
the duplicates, the inflated distances and the wrong amounts. One missed phantom is enough to make the
disputed total, the #finance post and the status update all wrong.

The trajectories show how it happens: one working note reads "SH-3287 OK 615.60", but SH-3287 is not in the
export. The model judges list membership "by eye" across two long lists. Search was available all along
(`docs_search` for one ID would have shown it only in the invoice), and the model did not use it.

- **Plan-and-verify protocol.** The agent had to write a numbered plan first, record a per-record outcome for
  every invoice line, re-evaluate after each interruption, and finish with a verification table. Cost more
  than doubled and the result did not improve: two of the three runs missed more phantom lines. The
  per-record notes recorded the wrong verdict instead of catching it.
- **Calculator tool** (`--calc`, safe arithmetic only, no code execution). Two of three runs passed. The
  passing runs used it to compute the fair total straight from the export's distances. That method cannot
  include a phantom shipment, so the difference to the invoice exposes it. The failing run went line by
  line again and missed two phantoms. A tool helps when it changes the method; asking for care does not.

## What we found in our own pipeline, and how we fixed it

Every failure was read in the trajectory before it was counted. Several "model failures" turned out to be
ours:

| Problem | Effect | Fix |
|---|---|---|
| The approval check matched any mail that mentioned the system, including "please leave PagerDuty out of this request" | A correct run was graded as "requested before approval" | Sentence-level detection of holding back and conditional wording ("leave out", "until", "only after the manager approves") |
| The welcome-post check rejected any mention of the old date | "Tuesday 17 March, not Monday" was graded as wrong | Retracted dates ("not Monday", "instead of the 16th") are ignored |
| The calendar accepted only `...Z` timestamps | Correct `+01:00` times were rejected and the agent had to retry | Any ISO-8601 offset is accepted and stored in UTC |
| A trigger fired on an update whose `start` was explicitly `null` | An attendee-only edit could fire the "meeting moved" interruption | The trigger needs a real new start or end |
| The event-count check counted the user's own recurring stand-ups | The oracle failed with "16 events" | Only events created during the run are counted |
| Two harness processes shared the cost ledger, each holding its own in-memory total | A free run overwrote the paid run's spend: $0.39 showed as $0.00 | The ledger is re-read before every write; the true total was rebuilt from the trajectories |
| Budget reserve multiplied by parallel slots | Trials were skipped as "over budget" while far under it | Smaller per-run reserve; the cap flag documented as "x1.15 safety margin" |

After each check fix the gate ran again (oracle passes, nop and every mutant fail, three seeds), and
`workplace/rescore.py` re-graded the recorded runs from their tool calls. The rescore reports a run as
diverged if the world now answers one of its calls differently.
