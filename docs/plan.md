# The plan

**Goal:** break a small shop on purpose, have an AI agent find out why it broke, and measure how often it is right.

## The loop (same as local-llm and llm-serve)

1. **Question:** pick one thing to find out or change.
2. **Build:** the smallest code that answers it.
3. **Check:** prove it is correct before measuring it.
4. **Commit:** so every result has its exact code.
5. **Predict:** write the expected numbers in `JOURNAL.md` before running.
6. **Run:** same workload, same seeds, repeated to know the noise. Results go in `experiments/<name>/`.
7. **Journal:** result vs prediction, surprises, mistakes, lessons. Update `docs/documentary.md` and charts.
8. **Next:** keep the winner, commit locally, go to the next checkpoint. Push only when told to.

## Checkpoints

| # | Build | Question |
|---|---|---|
| 1 | Demo shop: orders, payments, Postgres, simulated customers | What does normal look like, and how noisy is it? |
| 2 | Logs, metrics and traces | Can one request be followed end to end, and what does watching cost? |
| 3 | Three switchable faults: slow database, bad deploy, payment outage | Does each fault leave its own fingerprint? |
| 4 | Alerts on error rate and response time | How fast is each fault noticed, and how many false alarms? |
| 5 | AI agent that queries the evidence and ranks causes | Can it name the cause, with every claim linked to evidence? |
| 6 | Dashboard: incidents, timeline, charts, diagnosis | Can a stranger understand an incident at a glance? |
| 7 | Repeated fault tests against a simple rule-based baseline | How often is the agent right, and does it beat plain rules? |
| 7b | Rules first, the AI when they are unsure | Are the two together better than either alone, on fresh incidents? |
| 8 | Automated tests, README, diagram, demo video, resume bullets | |

## Rules

- **Correctness first:** money must add up before anything is timed.
- **Fixed workload:** the same 2,000 requests, in the same order with the same gaps, for every comparison.
- **Noise first:** repeat the baseline; differences inside the spread don't count.
- **The agent only recommends.** It never changes the shop.
- **No peeking:** the agent never sees which fault was switched on.
- **Simple code:** a few flat files, settings at the top, no tool added before its checkpoint.
- **Local only:** ports are open to this Mac alone. Only the agent (checkpoint 5) needs an API key.
