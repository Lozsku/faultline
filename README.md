# Faultline

Breaks a small shop on purpose, then finds out why it broke.
Same rule as local-llm and llm-serve: **change one thing, measure it, write down what I learn.**

| # | Checkpoint | Status |
|---|---|---|
| 1 | Demo shop with simulated customers | in progress |
| 2-8 | Monitoring, faults, alerts, AI investigator, dashboard, evaluation, write-up | [planned](docs/plan.md) |

## Run it

Needs Docker with Compose, and `uv` for the checks.

```bash
docker compose up --build        # the whole shop, with customers; API page at http://127.0.0.1:8100/docs
uv run -m checks.check_shop      # in a second terminal: is it correct?
docker compose down              # stop it and forget the data
```

## Find your way around

| Where | What |
|---|---|
| [`shop/orders.py`](shop/orders.py) | The service customers talk to. **Start here** |
| [`shop/payments.py`](shop/payments.py) | Charges a card once per order. **Then here** |
| [`shop/schema.sql`](shop/schema.sql) | The tables, and 200,000 past orders |
| [`bench/traffic.py`](bench/traffic.py) | Pretend customers: live, or the same 2,000 requests replayed |
| [`checks/`](checks) | Is it correct? |
| [`experiments/`](experiments) | Raw results, one folder per run |
| [`JOURNAL.md`](JOURNAL.md) | Every experiment: prediction, result, lesson |
| [`docs/`](docs) | The plan, charts, documentary notes |
