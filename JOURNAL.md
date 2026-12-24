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

**At a glance:** looking takes about 2 ms, buying about 57 ms, and nothing fails.

![Every dot is one customer](docs/media/cp1-normal.png)

**Results** (average of 3 repeats; range in brackets; raw data in `experiments/cp1-normal/`, code `98edc07`; print them with
`uv run -m bench.summary experiments/cp1-normal/rate*`):

| Load | Browse, median | My orders, median | Buy, median | Buy, slowest 1% | Errors |
|---|---|---|---|---|---|
| 50/s | 3.3 ms (3.0-3.9) | 3.5 ms (3.1-4.2) | 60.2 ms (58.8-62.0) | 153 ms (150-157) | 0 |
| 100/s | 2.2 ms (2.0-2.5) | 2.2 ms (2.1-2.5) | 57.1 ms (56.1-58.3) | 146 ms (145-147) | 0 |
| 400/s | 1.8 ms (1.8-1.9) | 1.9 ms (1.8-1.9) | 55.3 ms (55.0-55.5) | 145 ms (143-145) | 0 |

![8 times busier, and not slower](docs/media/cp1-load.png)

**Predictions:**

| Prediction | Result | Right? |
|---|---|---|
| 50/s and 100/s the same: browse 2 ms, buy 56 ms | Browse 3.3 and 2.2 ms, buy 60 and 57 ms | Half: the quieter shop was slower |
| 400/s is near the limit: browse 10 ms, buy 75 ms | Browse 1.8 ms, buy 55 ms | No: not close to the limit |
| Medians within 10% between repeats | Buy 5%, browse up to 26% | Half |
| Slowest 1% within 50% | Buy 5%, browse up to 56% | Mostly |
| No errors, 12 declined cards every time | Exactly that, 9 of 9 runs | Yes |

**What I learned:**
- **Buying is waiting for the bank.** The simulated bank alone has a median of 50 ms, so our own code adds about 5 to 10 ms.
- **The busier shop was faster.** Probably because processors and connections doze off between customers and take a moment to
  wake. The pretend customers were also sent later at 50/s (1.1 ms) than at 400/s (0.6 ms), which fits. Not tested further.
- **Percentages mislead on small numbers.** Browse varies by 26% between repeats, but that is under 1 ms. An alert that says
  "25% slower" would cry wolf, so checkpoint 4 needs limits in milliseconds as well.
- **Noise floor:** from now on a change counts only above 1 ms for browsing medians and 5 ms for buying medians.

**Limits of this test:** the real ceiling is unknown, only that it is above 400/s. Customers and shop share one laptop. Each load
sees only 312 orders per run, so "slowest 1%" means 3 or 4 orders.

**Mistakes on the way:**
- The first database never started: Docker's virtual machine can't see this folder, so it mounted an empty directory instead of the
  schema. Now everything is copied into the images and nothing is mounted.
- The first busy-machine check compared numbers as text, so 5% counted as more than 25%. Testing the check itself caught it.
- The first checks ran while another project was measuring on the same machine. The baseline waited until it was finished.

**Checkpoint 1 done.** Next: checkpoint 2, logs, metrics and traces.

## Checkpoint 2: Watching (2026-12-23)

**Question:** can one purchase be followed from start to end, and what does watching cost?

**What was built:** `shop/watch.py` times every request, every call between services and every database query, and sends that with
the logs to one extra container (Grafana's all-in-one image: Loki for logs, Prometheus for metrics, Tempo for traces). Every log
line carries the id of its trace. `WATCH_URL=` switches it all off.

**Checks before measuring** (`checks/check_watch.py`): 9 of 9 pass, and the 19 shop checks still do.
- One purchase is one tree of 10 steps across both services and the database. Both services' log lines lead to it.
- The metrics count exactly the requests that were made. Card tokens never reach the logs.
- With the watch container stopped, 20 of 20 orders still go through at normal speed.

**Predictions, written before running** (same 2,000 requests, watching on and off, 3 times each):
- **100/s:** browsing goes from about 2.2 to 3 ms, buying from 57 to 60 ms.
- **Processor time:** about 60% more in the orders service.
- **400/s:** that extra work brings one Python process close to its limit, so browsing rises from 1.8 to about 5 ms.
- **Errors:** none.

**At a glance:** one purchase, every step, both services.

![One purchase followed through both services](docs/media/cp2-purchase.gif)

*(A real purchase, replayed 100 times slower. Sharper version: [`cp2-purchase.mp4`](docs/media/cp2-purchase.mp4).)*

The same purchase in Grafana:

![The trace in Grafana](docs/media/cp2-grafana.png)

**Results** (average of 3 repeats; range in brackets; raw data in `experiments/cp2-cost/`, code `4c83f5b`):

| | Not watched | Watched | Difference |
|---|---|---|---|
| Browse, 100/s | 2.7 ms (2.4-2.9) | 2.7 ms (2.7-2.8) | inside the noise |
| Buy, 100/s | 58.9 ms (58.8-59.0) | 60.1 ms (59.4-61.4) | inside the noise |
| Browse, 400/s | 2.0 ms (1.9-2.0) | 2.0 ms (1.9-2.1) | inside the noise |
| Buy, 400/s | 57.1 ms (56.5-57.4) | 56.6 ms (55.7-58.0) | inside the noise |
| Processor time per request, 100/s | 1.49 ms (1.34-1.57) | 1.92 ms (1.87-2.01) | **+29%** |
| Processor time per request, 400/s | 0.85 ms (0.83-0.88) | 1.07 ms (1.02-1.17) | **+25%** |

![What watching costs](docs/media/cp2-cost.png)

**Predictions:**

| Prediction | Result | Right? |
|---|---|---|
| Browse +0.8 ms and buy +3 ms at 100/s | Too small to measure | No: too pessimistic |
| 60% more processor time in the orders service | About 25% more | No: less than half of that |
| Browse rises to 5 ms at 400/s | 2.0 ms, unchanged | No: still not near the limit |
| No errors | None in 24,000 requests | Yes |

**What I learned:**
- **Customers don't notice being watched.** The records are sent from a background thread, in batches, after the customer has gone.
- **It isn't free:** about a quarter more processor time. That would matter on a shop running flat out.
- **Cheap because it drops data? No.** A new check (`checks/check_lost.py`) sends 2,000 requests at 400/s, then looks up every
  purchase: 312 of 312 have both log lines and their whole trace, and the request counts match exactly.
- **The slowest requests are noisy on this laptop.** Browsing's slowest 1% ranged from 8 to 81 ms with watching *off*. An alert on the
  slowest 1% would be shaky here, so checkpoint 4 should prefer medians, the slowest 5% and error rates.
- **Bank time shows up as a gap:** inside "charge the card" nothing happens for about 38 ms. The trace shows where time goes, but
  not why. The agent will have to reason about gaps.

**Limits of this test:** the watch container ran in both cases, so its own appetite (about 690.1MiB of memory, plus some processor
time) is not in the difference. The buying numbers at 100/s lean 1 ms towards "watched is slower", which three repeats can't settle.

**Mistake on the way:** a line in the lost-data check was not valid Python. It failed at once, before sending anything.

**Checkpoint 2 done.** Next: checkpoint 3, three faults that can be switched on.

## Checkpoint 3: Breaking it (2026-12-23)

**Question:** does each fault leave its own fingerprint? If two look alike, no investigator could tell them apart.

**What was built:** `faults.py` switches three faults on and off:
- **slow-database:** the index behind "my orders" is dropped.
- **bad-deploy:** orders 1.1.0 goes live with a bulk discount that knows 1 and 2 of something, but not 3.
- **payment-outage:** the payments service stops.

**The first slow database was too gentle.** Without its index, "my orders" only went from 2 to 3.5 ms: Postgres walked through the
orders backwards using another index. So the shop now has 1,000,000 past orders instead of 200,000, and sorts them by date. Now it goes
from 1 to 12 ms. This changes the normal shop, so normal is measured again here.

**Checks before measuring** (`checks/check_faults.py`): 13 of 13 pass, and so do the earlier 19 shop and 9 watching checks.
- Each fault breaks what it should and nothing else, and heals completely.
- No log line contains the name of a fault, so an investigator can't cheat.

**Predictions, written before running** (the same 2,000 requests at 200/s; 312 purchases, 12 with a declined card):

| | Normal | slow-database | bad-deploy | payment-outage |
|---|---|---|---|---|
| Browse, median | 2 ms | 3 ms | 2 ms | 2 ms |
| My orders, median | 2 ms | 20 ms | 2 ms | 2 ms |
| Purchases that fail | 0% | 0% | about 60%, code 500 | 100%, code 502 |
| Purchases seen by payments | 312 | 312 | about 125 | 0 |

**At a glance:** three faults, three different pictures.

![One line per customer while the faults come and go](docs/media/cp3-seismograph.gif)

*(A real 40 second run at real speed. Sharper version: [`cp3-seismograph.mp4`](docs/media/cp3-seismograph.mp4). The red blocks
across all three rows are orders restarting for a deploy or a rollback.)*

![Six signals for normal and each fault](docs/media/cp3-fingerprints.png)

**Results** (average of 3 repeats; range in brackets; raw data in `experiments/cp3-faults/`, code `723529d`):

| | Normal | slow-database | bad-deploy | payment-outage |
|---|---|---|---|---|
| Browse, median | 2.3 ms (2.2-2.4) | 2.1 ms (2.1-2.2) | 2.3 ms (2.2-2.3) | 2.3 ms (2.3-2.3) |
| My orders, median | 2.4 ms (2.3-2.6) | **12.7 ms** (12.3-13.1) | 2.4 ms (2.3-2.5) | 2.4 ms (2.3-2.4) |
| Buy, median, failures included | 58 ms (56-61) | 57 ms (56-57) | **3.6 ms** (3.4-3.7) | **6.2 ms** (6.2-6.3) |
| Purchases that fail | 0% | 0% | **66%** (65-66), code 500 | **100%**, code 502 |
| Purchases seen by payments | 312 | 312 | **107** (107-108) | **0** |
| Error lines in orders | 0 | 0 | 201 (200-203) | 312 |
| New version in the logs | no | no | **orders 1.1.0** | no |

**Predictions:**

| Prediction | Result | Right? |
|---|---|---|
| slow-database: my orders 20 ms, browse 3 ms | 12.7 and 2.1 ms | Half: right place, less severe, browsing untouched |
| bad-deploy: 60% fail with code 500, payments sees 125 | 66%, 107 | Mostly |
| payment-outage: 100% fail with code 502, payments sees 0 | Exactly that | Yes |

**What I learned:**
- **The fingerprints don't overlap.** Slow and silent, crashing with a new version, or failing while payments goes quiet.
- **A broken shop looks fast.** During both failing faults, buying took 4 to 6 ms instead of 58, because failing is quick. An alert
  that only watches speed would see an improvement. Checkpoint 4 must watch errors and speed separately.
- **The slow database writes no errors at all.** Only the timings give it away, so the agent can't just read the error log.
- **Innocent bystanders.** In each bad-deploy run about 40 customers got no answer, most of them only looking around. When the code
  crashes, the web server drops that connection without saying so, and the next customer to reuse it gets nothing. Tested apart:
  after a crash, 100 of 100 next requests on the same connection failed; after a normal purchase, 0 of 100.
- **The shop can't see its bystanders.** They never reached it, so its own metrics don't count them. Only the customers know.

The crash in Grafana, with the exact error:

![Crash logs in Grafana](docs/media/cp3-grafana.png)

**Limits of this test:** these are three clear faults, one at a time, at full strength. Real incidents overlap, come and go, and
start small. The slow database is about 5 times slower, which hurts in a graph more than it would annoy a person.

**Mistakes on the way:** the first slow database was hardly slow. My check demanded 15 ms, a guess, and failed at 12; it now compares
with the healthy speed. And the crash details were missing from my evidence, because the logs keep them in a separate field.

**Checkpoint 3 done.** Next: checkpoint 4, noticing faults automatically.

## Checkpoint 4: Noticing (2026-12-23)

**Question:** how fast is each fault noticed, and how many false alarms does a healthy shop set off?

**What was built:** `detect.py` looks at the last seconds of metrics every 2 seconds and asks two separate things about each page:
how many requests fail, and how long does a typical one take? If either is wrong it opens an incident that says what hurts, never
why. It closes the incident when things are calm again.

**Checks before measuring:**
- The counting (`checks/check_detect_math.py`), 10 of 10: a restarted service starts from zero, the very first failures are seen at
  once, and quick failures can't hide slow successes.
- The running detector (`checks/check_detect.py`), 7 of 7: silent on a healthy shop, then for each fault it opens one incident with
  the right symptom and closes it after healing.

**The experiment** (`experiments/cp4-alerts/`): one 14 minute recording at 20 requests per second. Five healthy minutes, then each fault
3 times, 25 s broken and 30 s healed. Every rule is then tried on that same recording: is too much failing (more than 5%), or is the
typical / slowest 5% / slowest 1% slower than twice its normal plus 5 ms? Each with 10, 20, 30 and 60 s of history. The first
healthy minute teaches the speed rules what normal is; the other four count false alarms.

**Predictions, written before running:**
- **Failing rule:** notices both failing faults within 6 s with any amount of history, and never cries wolf.
- **Typical speed:** notices the slow database after about half its history plus 3 s: 8 s with 10 s of history, 13 s with 20,
  18 s with 30. With 60 s it misses it, because 25 s of trouble is less than half. No false alarms.
- **Slowest 5%:** notices faster, within 5 s, but with 1 to 5 false alarms.
- **Slowest 1%:** fastest and useless: more than 5 false alarms in 4 minutes.
- **Speed rules miss both failing faults** completely, or even see an improvement.

**At a glance:** the detector on the recording. It is never told what was broken.

![The detector opening incidents](docs/media/cp4-detector.gif)

*(A real recording, 4 times faster. Sharper version: [`cp4-detector.mp4`](docs/media/cp4-detector.mp4).)*

**Results** (raw data in `experiments/cp4-alerts/`, recorded with code `9308f62`; all 16 rules: `uv run -m bench.alerts`). Seconds until
noticed, 3 tries each, with 20 s of history:

| Rule | slow-database | bad-deploy | payment-outage | False alarms in 4 healthy minutes |
|---|---|---|---|---|
| More than 5% failing | never | **3.7, 4.5, 4.4** | **4.5, 4.4, 4.4** | 0 |
| Typical request slow | 13.7, 12.6, 12.4 | never | never | 0 |
| **Slowest 5% slow** | **3.7, 2.6, 7.4** | never | never | **0** |
| Slowest 1% slow | 3.7, 2.6, 2.4 | not reliably | not reliably | 2 (15 s in all) |

![Which speed should an alert watch, and with how much history](docs/media/cp4-alerts.png)

**Predictions:**

| Prediction | Result | Right? |
|---|---|---|
| Failing rule within 6 s with any history, no false alarms | 4 s up to 30 s of history, but 9.5 s with 60 | Mostly: long history waters the failures down |
| Typical speed: 8, 13 and 18 s, and missed with 60 s | 7.9, 12.9 and 17.9 s, and missed | Yes, all four |
| Slowest 5%: within 5 s, but 1 to 5 false alarms | 2.4 to 7.4 s, **no** false alarms | No, better than expected |
| Slowest 1%: more than 5 false alarms | 0 to 2 | No, but still the only rule that cried wolf |
| Speed rules miss both failing faults | They do | Yes |

**The winner, tried on fresh data.** The detector was built with the typical-request rule. It now watches the slowest 5%. Because that
rule was picked on this recording, it had to prove itself on something new: 7 healthy minutes of live traffic at a quarter of the
load gave **no false alarms**, and all 7 live checks pass again.

| Noticed live after | Typical request (first version) | Slowest 5% (now) |
|---|---|---|
| slow-database | 22 s | **2 s** |
| payment-outage (failing rule, unchanged) | 5 s | 5 s |
| bad-deploy (failing rule, unchanged) | 10 s | 4 s |

One try each, so the last two rows show how much luck there is in a single try.

**What I learned:**
- **Two alerts, not one.** Speed never sees the failing faults and failures never show the slow one.
- **The middle is a slow witness.** The typical request only moves when half the history is bad. The slowest 5% move almost at once.
- **Most of the 4 seconds is waiting for the metrics,** which are sent every 5 s. Sending more often is the way to be faster.
- **More history means later, not better,** at least here: beyond 20 s nothing improved except the slowest 1%.
- **The detector doesn't see bystanders either.** Restarts that cut off customers never showed up, as checkpoint 3 predicted.

**Limits of this test:** 11 healthy minutes in total is short. Real shops have rush hours, and limits fixed by hand would need to
move with them. The buckets are coarse too: everything under 5 ms looks the same, which hides small wobbles and helps the slowest 5%
look calm.

**Mistakes on the way:** my scoring counted some catches at 0.4 s. They were the previous fault, still inside the long history.
Now a rule that is already firing when a fault starts gets no credit.

**Checkpoint 4 done.** Next: checkpoint 5, the AI investigator.

## Checkpoint 5: The investigator (2026-12-23)

**Question:** can an AI agent name the cause of an incident, with every claim linked to evidence?

**What was built:** `investigate.py` gives a model an incident ("what customers notice") and six read-only tools (`tools.py`): the
numbers of every page, the logs, the time of every step inside real requests, recent deployments with their code, the state of the
database, and the state of the services. It has at most 8 turns, then must hand in ranked causes. Every line it sees has an id
such as E2.4. A diagnosis that cites no evidence, or an id that doesn't exist, is sent back.

**Keeping it honest:**
- Nothing it can see names the fault. The way it reaches the database is read-only.
- A harmless payments deployment is always in the history, so "something was deployed" is not proof.
- The last case is a healthy shop: a colleague asks what is wrong, and nothing is.

**The models:** both free. Gemini 3.5 Flash-Lite answers in seconds; Gemma 4 26B is slower but reportedly has a far higher daily limit.
The larger free models were overloaded or timed out when tried. Both investigate the same incident at the same time.

**Checks before measuring** (`checks/check_investigate.py`, with a scripted model, so free): 15 of 15 pass. The telling evidence is there
for each fault, and the rules hold.

**Predictions, written before running** (2 of each fault and 1 healthy shop, per model; right means the first cause names both
the right place and the right kind):
- **Flash-Lite:** 5 of 6 faults right, about 4 turns and 15 seconds each.
- **Gemma:** 6 of 6 right, but about a minute and a half each.
- **The slow database is the hardest:** no error anywhere, and the clue is something that isn't there.
- **The healthy shop:** at least one model invents a problem.

**First run:** Flash-Lite 5 of 6 faults right. It blamed the harmless deployment for one payment outage, 100% sure. On the healthy shop its
text said "no actual functional failure", but the form had no way to say so: my mistake. The form now has "nothing is wrong".
Nothing was changed to help it with the outage.

**Predictions for the second run** (Flash-Lite, 3 investigators on each of 2 outages and 1 healthy shop):
- Healthy: 3 of 3 say nothing is wrong.
- Outage: 4 of 6 right; the harmless deployment fools it now and then.

### Results

![Every investigation](docs/media/cp5-agent.png)

Counted only when the alarm named the right page: **Flash-Lite found the cause in 7 of 9 fault investigations**, and said "nothing is
wrong" 3 out of 3 times once the form allowed it. The 9 cover 7 separate incidents: three of the outage tries share one.

| Prediction | Result | Right? |
|---|---|---|
| Flash-Lite 5 of 6 in the first run, about 4 turns and 15 s | 5 of 6, 2 to 6 turns, 5 to 25 s | Yes |
| Gemma 6 of 6, about 90 s | 2 of 3, 88 to 211 s; the other 3 never ran, the model was too busy | No |
| The slow database is the hardest | Flash-Lite 2 of 2. The payment outage was the hardest | No |
| At least one model invents a problem in a healthy shop | Flash-Lite had to pick one, the form left no choice | Unclear |
| Second run, healthy: 3 of 3 | 3 of 3 | Yes |
| Second run, outage: 4 of 6 | 3 of 6, but 3 of those started from a wrong alarm | No |

**What I learned**
- **Real evidence does not make a conclusion true.** Both times it was fooled, every line it cited was real. It saw "deployed 5 minutes
  ago" and "exited 29 seconds ago" and joined them, though payments had worked fine in between.
- **Its confidence means nothing yet.** It was 100% sure when right and when wrong.
- **It believes the question.** In incident 9 it was asked about the wrong page. Two of three investigators cleared that page and
  stopped, with "35% failing" for purchases in the same answer.
- **Gemma** missed the slow database because it never looked at the database. On the outage it named the right cause, but still
  suggested rolling back the harmless deployment. It is too slow and too often unavailable to be the main model.

**Mistakes of mine**
- The form had no "nothing is wrong".
- **The detector gave its first false alarm** (incident 9), about 8 s before the outage began, in roughly 12 healthy minutes of waiting
  between faults. With so few customers, a couple of slow requests are enough to move the slowest 5%. Checkpoint 4's "no false alarms"
  was true for the minutes measured, but there were too few of them.

**Limits:** few tries, three simple faults, and the outage was tried more often because it went wrong. Checkpoint 7 is the real test.

**Decision:** keep Flash-Lite. The prompt was not tuned to the outage, so the weakness stays visible.

**Next:** fix the false alarm, then the dashboard.

## Fixing the false alarm (2026-12-23)

**Cause:** 2 slow requests out of 18 made up "the slowest 5%". A share means little when few customers are asked.

**Fix:** besides the share, at least 3 customers must be hurt (`HURT` in `detect.py`). Chosen by replaying the detector over two recordings
(`experiments/cp6-alarm/compare.py`): with 1 or 2 the false alarm stays; with 3, 4 or 5 it is gone and all nine recorded faults are
noticed as fast as before; with 6 a bad deploy takes twice as long and incidents break in two. The smallest that works wins.

**Price:** on a quiet shop, failures take a few seconds longer to add up. Live: 7, 11 and 10 s (single tries; up to 8 s before).
The value was picked on the evening that contains the false alarm, so only new healthy minutes can show that it holds.

## Checkpoint 6: The dashboard (2026-12-23)

**Question:** can a stranger understand an incident at a glance?

**What was built:** `dashboard.py` listens to the detector, starts the AI by itself for every new incident (at most 20 an hour), and saves
both. `dashboard.html` is one page without any library: what hurts, the likely cause, the evidence it cites, the charts, and everything the
AI looked at. It says that the AI's confidence can't be trusted, because checkpoint 5 showed that. `replay` shows saved incidents without a
key, Docker or the shop. The page can only read: nothing on it changes the shop.

**A mistake on the way:** the first version ran a `docker` command every 2 seconds, and right then the slowest 5% of page views went from
5 to 24-47 ms. The shop had also just been restarted, so that is not proven to be the cause. Without the command: 5.0 ms with the dashboard,
4.8 without (40 s each).

**Checks** (`checks/check_dashboard.py`, no shop needed): 12 of 12 pass.

**How it is tested:** each fault once, live. A real stranger is best, but the stand-in here is a model that sees one screenshot and nothing
else, and must say what is wrong, why, what to do, and whether it has been fixed already.

**Predictions:**
- From breaking to an answer on the screen: 40 to 50 s (10 to notice, 20 waiting for late traces, 5 to 20 for the AI).
- The AI is right on the bad deploy and the slow database. The payment outage is close to a coin flip: 3 of 5 so far.
- The stand-in gets "what", "why" and "what to do" right 3 of 3 times, and understands that nothing has been fixed 3 of 3 times.

### Results

| Fault | Noticed after | Answer on the screen after | AI's cause | Stand-in understood the page |
|---|---|---|---|---|
| Bad deploy | 16.0 s | 46.3 s | Right | Yes |
| Slow database | 5.8 s | 42.2 s | Right | Yes |
| Payment outage | 9.3 s | 40.8 s | **Wrong:** blamed the harmless deployment, 100% sure | Yes, so it repeated the wrong cause |

| Prediction | Result | Right? |
|---|---|---|
| 40 to 50 s from breaking to answer | 41 to 46 s | Yes |
| Right on the bad deploy and slow database, coin flip on the outage | Exactly so. With the right alarm, the outage is now 3 of 6 | Yes |
| Stand-in: what, why and what to do 3 of 3; not fixed yet 3 of 3 | It read the page correctly 3 of 3 times | Yes |

**What I learned**
- **A clear page spreads mistakes just as clearly.** The proof that the AI was wrong was on the screen: a change that only rewords a log
  line. The stand-in read it, and the warning, and still passed on the wrong cause.
- **A right cause can come with an invented detail.** For the slow database it said the table "grew to over one million rows". It
  always had that many.
- **Noticing got slower.** The bad deploy took 16 s, because three customers must now fail and few buy at any moment. No false alarm in this run.

**Limits:** one try per fault, and the stand-in is a model, not a person. Showing it to a friend is the real test.

**Next:** checkpoint 7: many faults, harder ones, and a simple rule-based baseline. The outage will show whether the AI beats plain rules.

## Checkpoint 7: Does the AI beat plain rules? (2026-12-23)

**Question:** how often is the AI right, and is it better than a simple if-then program?

**The rival:** `rules.py` reads exactly the same evidence lines and answers in the same form. It was committed before the harder faults
existed. On evidence saved in checkpoints 5 and 6 it is right whenever that evidence is complete, also where the AI fell for the decoy.

**Six harder faults** (`faults.py`), next to the three known ones and a healthy shop:

| Fault | Why it is hard |
|---|---|
| slow-release | Looks just like the missing index, but it is the new version |
| blocked-table | The errors point at payments; the cause sits in the database |
| slow-bank | Nothing records the bank. It can only be found by ruling out the rest |
| restarting | Payments may be up again by the time somebody looks |
| bad-prices | A price import in the wrong unit. Orders crashes, though no code changed. **No rule covers this** |
| two-at-once | Missing index and payments down. Only right when both are found |

**Fairness, for and against:** I already had ideas for harder faults when I wrote the rules, so the rules may be better than a stranger's
would be. What counts as right is fixed in `run.py` before running. The AI's instructions are unchanged since checkpoint 5.

**Found while testing the faults:**
- With a table locked, the database tool hung and lost everything, just when it mattered. Now each part fails on its own, for both rivals.
- Prices can't be negative, the database refuses. So the import multiplies by 100,000 instead.
- The first "restarting" was over in under a second and hurt only 3 customers a minute. Now payments is 4 s down, 5 s up.
- The first "slow-release" sorted the orders differently. Once the database had everything in memory it was too quick to be noticed. Now it
  compares the customer number as text, so the index is of no use.

**The run:** three rounds in random order, 30 incidents. Each is investigated by the rules once and by two independent AI investigators at the
same moment: 30 answers from the rules, 60 from the AI.

**Predictions** (I have seen the rules' answers to four of the harder faults while testing, not the AI's):
- **Rules:** all known faults right. Harder ones: about 14 of 18, always wrong on bad-prices, sometimes on restarting.
- **AI:** 75% on known faults, 55% on harder ones. It wins only bad-prices, and only sometimes.
- **Two at once:** the AI finds both in about half of the tries.
- **Overall the rules win.** At least 10 of the AI's answers are wrong while it is 80% sure or more.

### Results

![Every answer](docs/media/cp7-proof.png)

| | Rules | AI, scored by label (as planned) | AI, after reading its explanations |
|---|---|---|---|
| Three known faults | 9 of 9 | 18 of 18 | 18 of 18 |
| Six harder faults | 12 of 18 | 28 of 36 | 24 of 36 |
| Healthy shop | 3 of 3 | 6 of 6 | 6 of 6 |
| **All** | **24 of 30 (80%)** | 52 of 60 (87%) | **48 of 60 (80%)** |
| Wrong while at least 80% sure | 0 | 7 | 11 |
| Time per incident | 1 to 4 s | 4 to 53 s | |

**Why the AI's score changed:** I read all 60 answers. Six did not mean what their label said (`hand.json` has each reason). Five said "bad
data" for bad-prices, but none noticed the prices: they wanted a bigger database column, which would let customers be charged 100,000 times
too much. One blamed payments for the blocked table but explained the lock correctly, so it gained a point.

| Prediction | Result | Right? |
|---|---|---|
| Rules: known faults all right, harder ones about 14 of 18 | 9 of 9, and 12 of 18: always wrong on restarting, not sometimes | Partly |
| AI: 75% on known faults, 55% on harder ones | 100% and 67% | No, better |
| AI wins only bad-prices | By label yes. In truth it won only restarting | No |
| Two at once: about half | 4 of 6 | Roughly |
| The rules win overall | A tie | No |
| At least 10 wrong answers at 80% sure or more | 7 by label, 11 by hand | Yes, after reading |

**What I learned**
- **A right label can hide a wrong reason.** Scoring by label alone would have made the AI the winner.
- **The rules know what they don't know.** They were sure 24 times and right 24 times. Every one of their 6 misses came with 40% or less.
- **They fail in different places.** The rules look at one moment, so they never see a service that keeps restarting; the AI read it from the
  logs 6 out of 6 times. The AI overlooked locks and a second fault, which the rules never did.
- **So let them work together:** rules first, the AI only when they are unsure. On these results that gives 27 of 30 and asks the AI 6 times
  instead of 30. I thought of it after seeing the results, so it needs fresh incidents to prove it.

**What I can't explain:** the AI solved the payment outage 6 of 6 times, after 3 of 6 before, with the same decoy in view. Together 9 of 12.

**Limits**
- 30 incidents, three of each. Two AI tries on the same incident are not independent. A few points either way mean nothing.
- One free model and one small shop. I built the faults, wrote the rules and judged the answers.
- Nobody but me has checked the judgement. The answers are all in `experiments/cp7-proof`.

**Next:** prove "rules first" on fresh incidents, then the write-up.

## Checkpoint 7b: Rules first, the AI when they are unsure (2026-12-23)

**Question:** does the idea from checkpoint 7 hold on incidents it was not made from?

**What was built:** `detective.py`: the rules look first. Only when they are less than 50% sure is the AI asked. The rules, the 50% and the AI's
instructions are unchanged since checkpoint 7.

**Five new kinds of fault**, seen by neither the rules nor the AI: orders has a typing error in the address of payments (wrong-address), the
database is switched to read-only (read-only-db), a new payments version waits on every purchase (slow-payments), the database is stopped
(database-down), and **a trap built to break the idea** (wrong-suspect): the bad prices again, right after a harmless release of orders. The rules
trust a crash right after a release, so they should be sure and wrong.

**The run:** new faults three times each, the nine old ones and a healthy shop once each: 25 incidents in random order. Rules and AI both answer
every one, so all three ways are compared on the same incidents. What an explanation must say to count was written down first (`NEW` in `run.py`).

**Predictions, after judging by hand** (I have not seen anybody's answer to a new fault):
- **Rules:** 15 of 25. All of slow-payments and database-down, none of the other new ones, and 7 or 8 of the 10 old ones.
- **AI:** 17 of 25. It misses wrong-suspect every time and wrong-address at least once.
- **Together:** 19 of 25, better than either alone, but not the 90% that checkpoint 7 promised.
- **The rules are wrong while sure in all 3 wrong-suspects.** "Never wrong when sure" does not survive.

### Results

![Rules, AI and together](docs/media/cp7-together.png)

| | Rules | AI | Together |
|---|---|---|---|
| New faults | 6 of 15 | 10 of 15 | 10 of 15 |
| Old faults and healthy | 8 of 10 | 8 of 10 | 9 of 10 |
| **All, judged by hand** | **14 of 25 (56%)** | **18 of 25 (72%)** | **19 of 25 (76%)** |
| All, by label | 14 | 19 | 20 |
| AI investigations needed | 0 | 25 | 9 |

| Prediction | Result | Right? |
|---|---|---|
| Rules 15 of 25 | 14 | Nearly |
| AI 17 of 25, misses every wrong-suspect and at least one wrong-address | 18, exactly those misses | Yes |
| Together 19 of 25 | 19 | Yes |
| Rules sure and wrong in all 3 wrong-suspects | In 2 of 3. In the third they were unsure, and the AI was wrong as well | Mostly |

**What I learned**
- **The idea holds, for a smaller reason than I hoped.** Together is one incident better than the AI alone. That could be luck. What is not luck: it
  needed 64% fewer AI investigations and lost nothing.
- **The AI earns its place on new faults.** The rules found 6 of 15, the AI 10. It read "read-only transaction" and understood; no rule did.
- **The trap caught everybody.** A harmless release just before a crash fooled the rules and the AI all 3 times. In both cases the code
  change was on the screen and touched only a log line. This is the biggest weakness left.
- **90% was too good to be true.** Checkpoint 7 promised 27 of 30 because the idea was made from those results. On fresh ones it is 76%.

**Limits:** 25 incidents, one AI try each, the same small shop, and I judged the answers. The new faults were chosen by me, one of them to break the
idea, so the 76% belongs to this mix and nothing else.

**Decision:** the dashboard now asks the rules first.

## Checkpoint 8: Write-up (2026-12-23)

**Built:** the dashboard asks the rules first (`detective.py`), 67 tests that need no Docker or key, a new README, the architecture diagram and an
80-second video. Nothing here is a new measurement.

- **The tests guard the claims.** They recompute the README's scores from the raw answers. I broke the code in five ways in a scratch copy:
  the tests noticed all five.
- **Two live incidents were filmed.** A bad version: the rules answered after 27 s. A read-only database: the rules were unsure and the AI
  answered after 33 s. Both were right. 20 s of that is waiting for logs and traces to arrive. Two incidents are a demonstration, not a score.
- **One check failed, then passed.** After healing, the order history took 5.2 ms with a limit of 5, while the video was being rendered on the same machine. On
  a quiet machine it was 1.2 ms. Same lesson as in checkpoint 1: measure when nothing else runs.
- **The tracing server ran out of memory once**, in `check_lost`, which reads hundreds of traces at the same moment. It has a limit of 1.5 GB. The
  next run passed with 312 of 312 traces. The machine's log, which covers checkpoints 7 and 8, shows no other such kill, so those runs were not affected.
- **Not tested:** the GitHub workflow in `.github/`. It can only run once the project is on GitHub.

**If I continued:** teach both sides to doubt a release whose change has nothing to do with the crash. That trap fooled them 3 of 3 times.

**Correction (2026-12-23):** where checkpoints 7 and 7b say "I read" or "I judged", the reading was done by an AI assistant (Claude),
not by a person, and it knew which answers were the AI's and which were the rules'. No person has checked its verdicts yet.
All 85 answers are collected in `experiments/answers.md` for that.

## The paper (2026-12-23)

`paper/main.pdf`, 12 pages, in the form of the local-llm and llm-serve papers. Every number was computed again from the raw results. That turned up:
- **When the rules were less than 50% sure, they were never right:** 0 of 15. When surer: 38 of 40.
- **The check for invented evidence never fired** in 85 investigations. All 19 wrong answers cite real lines.
- **Four verdicts are generous** (three on read-only-db, one on wrong-address). Without them the AI has 14 of 25 and the combination 15, no better than the rules' 14.
- **A finished experiment had changed by itself.** `cp7-proof` took its cases from `faults.py`, so the five new faults would have joined a rerun. Now the
  list is written out and a test guards it. The saved results were never affected.
- **Others found the same at a larger scale in 2026:** good final answers hiding bad investigations, and simple rules matching published models.

## Checkpoint 9: Is the new release innocent? (2026-12-24)

**Question:** in checkpoint 7b a harmless release just before another fault fooled everybody. Can both sides learn to doubt a release, without
letting the guilty ones go?

**What was built**
- **Rules:** before they blame a release they compare the changed lines with what fails (`could_cause` in `rules.py`). Changed version numbers and log
  lines are innocent, a changed query can only hurt itself, and other lines must share a word with the crashed line or the failed query. A crash on a
  changed line is always guilty. When in doubt the release stays a suspect.
- **AI:** one more instruction (`DOUBT` in `investigate.py`): name the changed line and how it leads to the failing step, or look for another cause.
- **On the 55 old incidents** the new rule changes only the answers to the three wrong-suspects. It was written with those in view, so that proves nothing yet.

**The run:** 21 incidents in random order. Rules and AI answer each one twice, as they were and with the change, in the same minute.
- **12 with an innocent release:** wrong-suspect; a slow bank after a changed log line (innocent-log); a read-only database after a change to another page
  (innocent-page); and the same after a harmless change right next to the crash (innocent-nearby).
- **9 with a guilty release:** wrong-unit gives exactly the same error as wrong-suspect, but this time the release did it. bad-log-line changes only a log
  line, and that line crashes. Three of each, and the three old guilty releases once each.

A rule that always forgives would pass the first group, so both groups count. The AI's explanations are judged from a shuffled list that doesn't say
which AI wrote them. What they must say was fixed first (`run.py`).

**Predictions** (nobody has answered any of the new faults yet)
- **Rules, innocent releases blamed:** 12 of 12 before, 3 of 12 after. The three are innocent-nearby, which a comparison of words cannot see through.
- **Rules, guilty releases blamed:** 9 of 9, before and after.
- **AI, innocent releases blamed:** 6 of 12 before, 5 of 12 after. The instruction doesn't fix wrong-suspect: still at least 2 of 3.
- **AI, guilty releases blamed:** 9 of 9 before, 8 of 9 after.
- **Together, right cause with an innocent release:** 0 or 1 of 12 before, 6 of 12 after.

### Results

![Who blames an innocent release](docs/media/cp9-innocent.png)

| | Rules before | Rules after | AI before | AI after |
|---|---|---|---|---|
| Innocent releases blamed, of 12 (lower is better) | 12 | **3** | 10 | **10** |
| Guilty releases blamed, of 9 (higher is better) | 9 | 9 | 9 | 9 |
| Right cause next to an innocent release, of 12 | 0 | 3 | 0 | 2 |

Rules first and then the AI: 0 of 12 right before, 4 of 12 with both changes, 3 of 12 with only the rules changed.

| Prediction | Result | Right? |
|---|---|---|
| Rules blame 12 innocent releases before, 3 after, all three innocent-nearby | Exactly that | Yes |
| Rules still blame 9 of 9 guilty ones | 9 of 9 | Yes |
| AI blames 6 innocent ones before, 5 after; at least 2 of 3 wrong-suspects | 10 and 10; all 3 | The instruction doesn't help: yes. How bad it is: no |
| AI blames 9 guilty ones before, 8 after | 9 and 9 | Nearly |
| Together right: 0 or 1 of 12 before, 6 after | 0 and 4 | No, too hopeful |

**What I learned**
- **A comparison beats advice.** The rules check the changed lines because the program makes them. The AI was told to, and wrote a reason instead of
  checking. At least eight of its answers make up a change, for example that the release altered how long the bank takes (three times, when only a log line had changed) or
  that it made the database transaction read-only.
- **A release next to a fault costs the AI answers it can give.** It solved the read-only database 3 of 3 times in checkpoint 7b. With an innocent release
  beside it, 1 of 12 answers. It is the same error message.
- **Freeing the suspect is not finding the culprit.** The rules cleared 9 releases. In 3 they then found the slow bank. The other 6 went to the AI,
  which blamed the release after all in 5.
- **The hard case stays hard.** innocent-nearby changes the line next to the crash, and everybody blamed it, every time.
- **Forgiving did not cost anything here:** wrong-unit and wrong-suspect give the same error, and the rules told them apart 6 of 6 times.

**Decision:** the rules keep the comparison. The AI's instruction is not used: 2 right answers instead of 0 may be luck, and it blamed as many.

**Limits**
- I built the rule and the test cases, and knew which cases the rule would fail. Real changes are longer and touch many lines.
- The right cause had to be found next to a release; how the new rule does without one is only checked on the 55 old incidents, where nothing changed.
- The explanations were judged by an AI assistant (Claude) from a shuffled list without names. It could still guess from the text, and no person has checked.
- **The run was interrupted.** The free quota of 500 requests a day ran out after 15 incidents. The other 6 ran about an hour later, after the reset, with the same code.
  The interrupted incident was repeated and nothing of it was kept.

**If I continued:** tell the AI which releases the rules have already cleared, or don't show them at all.
