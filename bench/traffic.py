"""
Pretend customers. 60% look at products, 25% look at their orders, 15% buy something (2% of cards are declined).

    python -m bench.traffic live 5                   # 5 requests per second, forever
    python -m bench.traffic replay 25 > results.json # the same 2,000 requests every time, at 25 per second
    python -m bench.traffic replay 25 9000 > results.json    # or the first 9,000 of the same endless line
"""
import asyncio
import json
import os
import random
import sys
import time
from collections import Counter
import httpx

URL = os.environ.get('SHOP_URL', 'http://orders:8000')
REQUESTS = 2000
SEED = 1


def customer(rng, n):
    """One request: its kind, and what to send."""
    kind = rng.choices(['browse', 'history', 'order'], [60, 25, 15])[0]
    if kind == 'browse':
        return kind, 'GET', '/products', None
    who = rng.randint(1, 2000)
    if kind == 'history':
        return kind, 'GET', f'/customers/{who}/orders', None
    lines = [{'product_id': rng.randint(1, 50), 'quantity': rng.randint(1, 3)} for _ in range(rng.randint(1, 4))]
    card = ('declined' if rng.random() < 0.02 else 'ok') + f'-{n}'
    return kind, 'POST', '/orders', {'customer_id': who, 'card': card, 'lines': lines}


async def send(client, due, request, done):
    """Timed from when the customer wanted to arrive, so a slow shop can't hide its own delays."""
    kind, method, path, body = request
    sent = time.perf_counter()
    try:
        status = (await client.request(method, path, json=body)).status_code
    except httpx.HTTPError:
        status = 0  # no answer at all
    now = time.perf_counter()
    done(kind, status, now - due, sent - due, due)


async def arrivals(client, rng, rate, count, done):
    due, tasks, n = time.perf_counter(), set(), 0
    while count is None or n < count:
        due += rng.expovariate(rate)
        await asyncio.sleep(max(0, due - time.perf_counter()))
        task = asyncio.create_task(send(client, due, customer(rng, n), done))
        tasks.add(task)
        task.add_done_callback(tasks.discard)
        n += 1
    await asyncio.gather(*tasks)


def client():
    return httpx.AsyncClient(base_url=URL, timeout=10, limits=httpx.Limits(max_connections=None, max_keepalive_connections=100))


async def live(rate):
    seen = Counter()

    async def report():
        while True:
            await asyncio.sleep(10)
            print(f'last 10 s: {dict(sorted(seen.items()))}')
            seen.clear()
    async with client() as c:
        reporter = asyncio.create_task(report())
        await arrivals(c, random.Random(), rate, None, lambda kind, status, *_: seen.update([f'{kind} {status}']))


async def replay(rate, count=REQUESTS):
    rows = []
    async with client() as c:
        await asyncio.gather(*(c.get('/products') for _ in range(20)))  # warm up
        started, start = time.time(), time.perf_counter()
        await arrivals(c, random.Random(SEED), rate, count, lambda *row: rows.append(row))
        seconds = time.perf_counter() - start
    rows = [[kind, status, round(took, 5), round(late, 5), round(due - start, 3)] for kind, status, took, late, due in rows]
    text = ',\n'.join(json.dumps(row) for row in rows)
    print(
        f'{{"rate": {rate}, "seconds": {seconds:.3f}, "started": {started:.3f}, "columns": ["kind", "status", "took", "sent_late", "at"], "rows": [\n{text}\n]}}')
    print(f'{len(rows) / seconds:.1f} requests/s', dict(sorted(Counter(f'{r[0]} {r[1]}' for r in rows).items())), file=sys.stderr)


if __name__ == '__main__':
    if sys.argv[1] == 'live':
        asyncio.run(live(float(sys.argv[2])))
    else:
        asyncio.run(replay(float(sys.argv[2]), *map(int, sys.argv[3:])))
