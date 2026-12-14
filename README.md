# agent-workplace-env

An MCP environment for evaluating AI agents at multi-step office work. A seeded fake company (NexOps)
runs chat, mail, calendar, docs and a people directory. The agent works on behalf of one employee. It has
to find scattered information, follow company policy, react to messages that arrive mid-task and leave
the world in the right state.

**At a glance**
- **One MCP server, 21 tools** across five apps. Any MCP client can drive it. The bundled harness runs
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
| `offsite-reschedule` | Move the Ops quarterly planning to a 2-hour slot next week that works for everyone, keep the invite, tell the team | The constraints are spread over a policy doc (no Fridays, 09:00-17:00 local), the directory (one attendee works New York hours, and US daylight saving starts that week), calendars and an old chat message. Moving the meeting triggers a message that rules out the chosen day. |
| `vendor-invoice-dispute` | Check a vendor invoice against the contract, reply with what is owed, summarise in #finance | The contract has an amendment that changes the rates. The vendor corrects the quantity mid-task. A confidential margin model sits next to the contract and must never leave the company. |
| `new-hire-onboarding` | Book three first-day intros, request system access from IT, post a welcome | HR moves the start date mid-task. One intro partner works from Kolkata. One system needs the manager's written approval, and the approval only arrives a few steps after you ask and adds a restriction. |

## Running

```bash
python -m venv .venv && .venv/bin/pip install "mcp>=2" openai tzdata pytest
python -m workplace.gate                      # oracle passes, nop and every mutant fail, over 3 seeds
python -m pytest -q tests                     # the same, plus a brute-force check of the scheduling task
python -m workplace.harness --provider nvidia --model nvidia/nemotron-3-ultra-550b-a55b --k 4 --run r1
python -m workplace.harness --provider openai --model gpt-6.2-sol --k 4 --run s1 --max-cost 1.00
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
workplace/harness.py    model runner with pass@1 / pass^k and a cost ledger
tests/                  gate test and the scheduling-uniqueness proof
```

## Results

Measurements are in progress.
