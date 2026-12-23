# Faultline

Breaks a small shop on purpose, then finds out why it broke.
Same rule as local-llm and llm-serve: **change one thing, measure it, write down what I learn.**

![The detector opening incidents by itself](docs/media/cp4-detector.gif)

| # | Checkpoint | Result |
|---|---|---|
| 1 | Demo shop with simulated customers | Normal is 2 ms to look, 57 ms to buy, 0 errors in 18,000 requests; no slower at 400 requests/s |
| 2 | Logs, metrics and traces | One purchase is 10 steps across 2 services; watching costs 25-29% more processor time and no measurable delay |
| 3 | Three switchable faults | Each leaves its own fingerprint; a failing shop looks 10 times faster, so speed alone misleads |
| 4 | Automatic incidents | Every fault noticed within 8 s; no false alarms in 11 healthy minutes |
| 5-8 | AI investigator, dashboard, evaluation, write-up | [planned](docs/plan.md) |

## Run it

Needs Docker with Compose, and `uv` for the checks.

```bash
docker compose up --build        # the whole shop, with customers; API page at http://127.0.0.1:8100/docs
uv run -m checks.check_shop      # in a second terminal: is it correct?
uv run -m checks.check_watch     # can one purchase be followed? Grafana is at http://127.0.0.1:3000
uv run faults.py on bad-deploy   # break it: slow-database, bad-deploy or payment-outage
docker compose logs -f detector  # watch it being noticed
uv run faults.py off             # heal it
docker compose down -v           # stop it and forget the data
```

## Find your way around

| Where | What |
|---|---|
| [`shop/orders.py`](shop/orders.py) | The service customers talk to. **Start here** |
| [`shop/payments.py`](shop/payments.py) | Charges a card once per order. **Then here** |
| [`shop/watch.py`](shop/watch.py) | Logs, metrics and traces |
| [`shop/schema.sql`](shop/schema.sql) | The tables, and 1,000,000 past orders |
| [`faults.py`](faults.py) | Breaks the shop in three ways, and heals it |
| [`detect.py`](detect.py) | Opens an incident when customers are hurt |
| [`bench/traffic.py`](bench/traffic.py) | Pretend customers: live, or the same 2,000 requests replayed |
| [`bench/evidence.py`](bench/evidence.py) | What an investigator can read in the logs |
| [`bench/summary.py`](bench/summary.py) | Turns raw results into the numbers in the journal |
| [`checks/`](checks) | Is it correct? |
| [`experiments/`](experiments) | Raw results, one folder per run |
| [`JOURNAL.md`](JOURNAL.md) | Every experiment: prediction, result, lesson |
| [`docs/`](docs) | The plan, charts, documentary notes |
