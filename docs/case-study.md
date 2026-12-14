# Where a frontier agent still fails at office work, and why

**Short version:** a frontier model (gpt-6.2-sol) solved every rule-heavy office task I built for it.
Then I gave it one task built on volume, and it failed 9 runs out of 9, across three data sets. Every miss
was the same kind of error. Asking it to plan and verify more carefully did not help. A calculator helped,
because it changed the method.

## The environment

`mcp-office-agent-benchmark` is an MCP server for a seeded fake company. It has a people directory, chat, mail,
calendar and docs. The agent acts for one employee. It is graded only on the final state of the world, for
example which invites exist, what was mailed and to whom, and what was shared, never on what it says. Every
task passes a gate before any model runs on it: a scripted oracle must pass, doing nothing must fail, and
every scripted "plausible but wrong" solution (a mutant) must fail for its intended reason.

## What did not make the tasks hard

I made three tasks progressively harder:
- constraints spread over policy docs, chat and calendars
- a daylight-saving gap between New York and Amsterdam
- contract amendments, including one that is signed but not yet in force
- a phishing mail asking to change bank details
- a colleague on leave with a stand-in named only in the directory
- approvals that arrive later and add conditions
- messages that land mid-task and invalidate the plan

The open model failed most of these. The frontier model passed **19 of 19** runs.

## What did

`monday-backlog` is a handover after a week off, with five items. One of them is reconciling a 90-line
carrier invoice against a 110-row shipment export. Ten lines are wrong:
- 3 phantom shipments
- 2 duplicates
- 3 inflated distances
- 2 amounts that don't match distance × rate

The model got everything else right in every run: the rebooking interruption, the withdrawn request, the
confidential doc. It also found the duplicates, distances and wrong amounts. It still failed **9 of 9**
runs, because it marked phantom shipments as present. One working note reads "SH-3287 OK 615.60", but SH-3287
does not exist in the export. A single search for that ID would have shown this, and the model never ran one.

| Setup | Passed |
|---|---|
| plain, 3 data sets | 0/9 |
| plan-and-verify protocol (numbered plan, per-record notes, verification table) | 0/3, at 2.3× the cost |
| safe calculator tool | 2/3 |

The protocol made the model write down its wrong verdicts instead of catching them. The calculator runs that
passed computed the fair total straight from the export, a method a phantom line cannot survive.

## Takeaways for anyone building agent evals

1. **Read the trajectory before you count a failure.** My first "frontier failures" were bugs in my own
   checks: "leave PagerDuty out of this request" was graded as a request. The repo lists every pipeline bug
   I found and how I fixed it.
2. **Rule-stacking measures diligence, and frontier models are diligent.** Volume and exhaustive matching
   still separate them.
3. **Prompted carefulness is not a substitute for a better method.** Test the scaffold and the tool
   separately. They behave differently.
