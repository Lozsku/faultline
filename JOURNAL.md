# Journal

What I tried, what I predicted, what happened, what I learned. One section per checkpoint.

## Checkpoint 1: The shop on a normal day (2026-12-23)

**Question:** what does normal look like, and how noisy is it? Without this, "slow" and "broken" mean nothing later.

**What was built:** an orders service, a payments service with a simulated bank, Postgres with 200,000 past orders, and
pretend customers: 60% browse, 25% look at their orders, 15% buy.

**Checks before measuring** (`checks/check_shop.py`): 19 of 19 pass.
- Totals equal the sum of their lines, and every paid or declined order has exactly one matching payment.
- Asking to pay twice charges once. 200 orders, 50 at a time, all succeed.
- With payments switched off, buyers get a clear error, the order says failed, and browsing still works.

**Smoke test** (100/s, on a machine busy with other work): browse 2.2 ms, history 2.3 ms, order 56 ms (medians).

**The workload** (`bench/traffic.py`): 2,000 requests, always the same, replayed at 50, 100 and 400 per second, 3 times each.
Time counts from when the customer wanted to arrive, so waiting is included.

**Predictions, written before running:**
- **50/s and 100/s:** the same. Browse and history medians about 2 ms, orders about 56 ms, because an order is mostly the bank.
- **400/s:** near the limit of one Python process. Browse median rises to about 10 ms, orders to about 75 ms.
- **Noise:** medians within 10% between repeats; the slowest 1% within 50%.
- **Errors:** none at any rate. Exactly 12 declined cards every time.
