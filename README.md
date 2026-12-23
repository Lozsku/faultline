# Faultline

Breaks a small shop on purpose, then finds out why it broke.
Same rule as local-llm and llm-serve: **change one thing, measure it, write down what I learn.**

![A real incident on the dashboard](docs/media/cp6-dashboard.gif)

| # | Checkpoint | Result |
|---|---|---|
| 1 | Demo shop with simulated customers | Normal is 2 ms to look, 57 ms to buy, 0 errors in 18,000 requests; no slower at 400 requests/s |
| 2 | Logs, metrics and traces | One purchase is 10 steps across 2 services; watching costs 25-29% more processor time and no measurable delay |
| 3 | Three switchable faults | Each leaves its own fingerprint; a failing shop looks 10 times faster, so speed alone misleads |
| 4 | Automatic incidents | Faults noticed within 6 to 16 s live, after a fix for one false alarm |
| 5 | AI investigator | Right cause in 7 of 9 investigations, usually within 10 s, on a free model; a harmless deployment fooled it twice |
| 6 | Dashboard | An incident explains itself 41 to 46 s after something breaks; it makes the AI's wrong answers look just as convincing |
| 7 | AI against plain if-then rules | **A tie, 80% each**, over 30 incidents. The rules were never wrong when sure; the AI was, 11 times |
| 8 | Write-up | [planned](docs/plan.md) |

## AI or plain rules?

![30 incidents, rules against AI](docs/media/cp7-proof.png)

## Run it

Needs Docker with Compose, and `uv` for the checks.

```bash
docker compose up --build        # the whole shop, with customers; API page at http://127.0.0.1:8100/docs
uv run -m checks.check_shop      # in a second terminal: is it correct?
uv run -m checks.check_watch     # can one purchase be followed? Grafana is at http://127.0.0.1:3000
uv run faults.py on bad-deploy   # break it; run it without arguments to see all nine faults
docker compose logs -f detector  # watch it being noticed
uv run investigate.py            # ask the AI why; needs a free GEMINI_API_KEY=... in .env
uv run dashboard.py              # or let the dashboard ask: http://127.0.0.1:8200
uv run faults.py off             # heal it
docker compose down -v           # stop it and forget the data
```

**No key, no Docker?** Look at three saved incidents, with what really happened: `uv run dashboard.py replay experiments/cp6-dashboard`

## Find your way around

| Where | What |
|---|---|
| [`shop/orders.py`](shop/orders.py) | The service customers talk to. **Start here** |
| [`shop/payments.py`](shop/payments.py) | Charges a card once per order. **Then here** |
| [`shop/watch.py`](shop/watch.py) | Logs, metrics and traces |
| [`shop/schema.sql`](shop/schema.sql) | The tables, and 1,000,000 past orders |
| [`faults.py`](faults.py) | Breaks the shop in nine ways, and heals it |
| [`detect.py`](detect.py) | Opens an incident when customers are hurt |
| [`investigate.py`](investigate.py) | The AI investigator: its instructions, its limits, its answer |
| [`dashboard.py`](dashboard.py), [`dashboard.html`](dashboard.html) | Follows incidents, starts the AI, shows both |
| [`rules.py`](rules.py) | The AI's rival: plain if-then rules |
| [`tools.py`](tools.py) | The six read-only things it can look at |
| [`bench/traffic.py`](bench/traffic.py) | Pretend customers: live, or the same 2,000 requests replayed |
| [`bench/evidence.py`](bench/evidence.py) | What an investigator can read in the logs |
| [`bench/summary.py`](bench/summary.py) | Turns raw results into the numbers in the journal |
| [`checks/`](checks) | Is it correct? |
| [`experiments/`](experiments) | Raw results, one folder per run |
| [`JOURNAL.md`](JOURNAL.md) | Every experiment: prediction, result, lesson |
| [`docs/`](docs) | The plan, charts, documentary notes |
