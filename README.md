# Faultline

When a website breaks, somebody has to find out why. Faultline breaks a small shop on purpose, notices, looks for the cause by itself, and
**measures how often it is right**.

![Two real incidents on the dashboard](docs/media/cp8-demo.gif)

- **It notices in 4 to 17 seconds** and shows a likely cause with its evidence, about half a minute after something broke. A person decides what to do.
- **Plain rules answer first, an AI agent only when they are unsure.** On 25 fresh incidents that found the cause 76% of the time. The AI alone
  reached 72%, the rules alone 56%, and it took 9 AI investigations instead of 25.
- **Every AI answer was read, not only scored.** Going by labels alone, the AI beat the rules 87% to 80%. After reading its reasons it was a tie.

[The paper](paper/main.pdf) · [watch the video](docs/media/cp8-demo.mp4) · [every experiment, prediction and mistake](JOURNAL.md)

## How it works

![Architecture](docs/media/architecture.svg)

The AI can only look, never change anything. Every line it sees has a number, and an answer that cites a line it never saw is sent back.

## Is the AI any good?

![Rules, AI and both together on 25 fresh incidents](docs/media/cp7-together.png)

- **It earns its place on faults nobody prepared for:** 10 of 15 right, the rules 6.
- **Its confidence means little.** It is often 100% sure and wrong.
- **A new release is its favourite suspect, even an innocent one.** Next to an unrelated fault it blamed the release 10 of 12 times, and telling it
  to check the changed lines first changed nothing: 10 of 12. The rules learned it: 3 of 12 instead of 12, and no guilty release went free.

![Who blames an innocent release](docs/media/cp9-innocent.png)

**What this does not show:** one small shop, one free model, and home-made faults and rules. The explanations were judged by an AI
assistant (Claude), not by a person. One incident
separates 76% from 72%, so that lead may be luck. The saving in AI investigations is not.

## Look at it in a minute

Needs only [`uv`](https://docs.astral.sh/uv/). No Docker, no key.

```bash
uv run dashboard.py replay experiments/cp8-demo   # two saved incidents, and what really happened: http://127.0.0.1:8200
uv run pytest                                     # the tests, which also recompute the numbers above from the raw results
```

## Run it for real

Needs Docker with Compose. The AI needs a free `GEMINI_API_KEY=...` in `.env`; the rules work without it.

```bash
docker compose up --build        # the whole shop, with customers; API page at http://127.0.0.1:8100/docs
uv run dashboard.py              # in a second terminal: http://127.0.0.1:8200
uv run faults.py on bad-deploy   # break it; run it without arguments to see all 19 faults
uv run faults.py off             # heal it
docker compose down -v           # stop it and forget the data
```

Grafana, with every log, metric and trace, is at http://127.0.0.1:3000.

## How it was built

One question at a time: predict, measure, write down what I learned, also when I was wrong.

| # | Checkpoint | Result |
|---|---|---|
| 1 | Demo shop with simulated customers | Normal is 2 ms to look, 57 ms to buy, 0 errors in 18,000 requests; no slower at 400 requests/s |
| 2 | Logs, metrics and traces | One purchase is 10 steps across 2 services; watching costs 25-29% more processor time and no measurable delay |
| 3 | Three switchable faults | Each leaves its own fingerprint; a failing shop looks 10 times faster, so speed alone misleads |
| 4 | Automatic incidents | Faults noticed within 6 to 16 s live, after a fix for one false alarm |
| 5 | AI investigator | Right cause in 7 of 9 investigations, usually within 10 s, on a free model; a harmless deployment fooled it twice |
| 6 | Dashboard | An incident explains itself 41 to 46 s after something breaks; it makes the AI's wrong answers look just as convincing |
| 7 | AI against plain if-then rules | **A tie, 80% each**, over 30 incidents. The rules were never wrong when sure; the AI was, 11 times |
| 7b | Rules first, the AI when they are unsure | 25 fresh incidents: **76%**, against 72% for the AI alone and 56% for the rules, with 64% fewer AI investigations |
| 9 | Is the new release innocent? | 21 fresh incidents: rules that compare the changed lines with the failure blame 3 of 12 innocent releases instead of 12. An extra instruction doesn't help the AI: 10 of 12 |

## Find your way around

| Where | What |
|---|---|
| [`shop/orders.py`](shop/orders.py) | The service customers talk to. **Start here** |
| [`shop/payments.py`](shop/payments.py) | Charges a card once per order. **Then here** |
| [`shop/watch.py`](shop/watch.py) | Logs, metrics and traces |
| [`shop/schema.sql`](shop/schema.sql) | The tables, and 1,000,000 past orders |
| [`faults.py`](faults.py) | Breaks the shop in 19 ways, and heals it |
| [`detect.py`](detect.py) | Opens an incident when customers are hurt |
| [`investigate.py`](investigate.py) | The AI investigator: its instructions, its limits, its answer |
| [`dashboard.py`](dashboard.py), [`dashboard.html`](dashboard.html) | Follows incidents, starts the search, shows both |
| [`rules.py`](rules.py) | Plain if-then rules: the AI's rival, then its partner |
| [`detective.py`](detective.py) | Rules first, the AI only when they are unsure |
| [`tools.py`](tools.py) | The six read-only things it can look at |
| [`bench/traffic.py`](bench/traffic.py) | Pretend customers: live, or the same 2,000 requests replayed |
| [`bench/evidence.py`](bench/evidence.py) | What an investigator can read in the logs |
| [`bench/summary.py`](bench/summary.py) | Turns raw results into the numbers in the journal |
| [`tests/`](tests) | Is it correct? In a second, without Docker or a key |
| [`checks/`](checks) | Is it correct? Against the running shop |
| [`experiments/`](experiments) | Raw results, one folder per run |
| [`paper/`](paper) | The write-up as a paper: `PYTHONPATH=. uv run paper/figures.py`, then `tectonic paper/main.tex` |
| [`experiments/answers.md`](experiments/answers.md) | Every AI answer next to what really happened |
| [`JOURNAL.md`](JOURNAL.md) | Every experiment: prediction, result, lesson |
| [`docs/`](docs) | The plan, charts, clips, documentary notes |
