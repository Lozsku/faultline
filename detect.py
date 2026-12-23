"""
Watches what customers experience and opens an incident when it goes wrong. It says what hurts, never why: that is the investigator's job.

    uv run detect.py        # or let docker compose run it: docker compose logs -f detector

Two questions for every page of the shop, over the last WINDOW seconds: how many requests fail, and how long do the slowest 5% take?
They are asked apart, because a failing shop answers quickly and would make the times look good.
"""
import json
import os
import time
from collections import defaultdict
import httpx

PROMETHEUS = os.environ.get('PROMETHEUS_URL', 'http://127.0.0.1:9090')
SERIES = 'http_server_request_duration_seconds_bucket{service_name="orders"}'
EVERY = 2            # seconds between looks
WINDOW = 20          # seconds of history in each look
FAILING = 0.05       # more than this share of requests failing is an incident
SLOW = {'/products': 15, '/customers/{customer_id}/orders': 15, '/orders': 320}  # milliseconds for the slowest 5%: twice normal, plus 5
ENOUGH = 5           # fewer requests than this say nothing
HURT = 3             # and at least this many customers must be hit: with few customers, 5% can be one unlucky request
CALM = 3             # this many looks without a symptom close the incident


def snapshot(at, series=SERIES):
    """{(page, status, bucket, process): requests counted so far} at one moment."""
    r = httpx.get(f'{PROMETHEUS}/api/v1/query', params={'query': series, 'time': at}, timeout=5).json()
    return {key(m['metric']): float(m['value'][1]) for m in r['data']['result']}


def key(labels):
    return (labels.get('http_route', '?'), int(labels.get('http_response_status_code', 0)), float(labels['le']), labels.get('instance'))


def compare(now, before):
    """What happened between two snapshots: {page: (requests, share failing, {bucket: successful requests})}"""
    asked, failed, times = defaultdict(float), defaultdict(float), defaultdict(lambda: defaultdict(float))
    for k, count in now.items():
        page, status, bucket, _ = k
        new = count - before.get(k, 0)  # a series that wasn't there before started at zero
        if bucket == float('inf'):
            asked[page] += new
            failed[page] += new if status >= 500 else 0
        if status < 500:
            times[page][bucket] += new
    return {page: (n, failed[page] / n, dict(times[page])) for page, n in asked.items() if n >= ENOUGH}


def quantile(times, q):
    """Milliseconds that a share q of the requests stayed under. The buckets only say 'between 10 and 25 ms', so this estimates."""
    total = max(times.values(), default=0)
    if total < ENOUGH:
        return None
    low, below = 0, 0
    for bucket in sorted(times):
        if times[bucket] >= q * total:
            if bucket == float('inf'):
                return low * 1000
            return (low + (bucket - low) * (q * total - below) / (times[bucket] - below)) * 1000
        low, below = bucket, times[bucket]


def slower(times, limit):
    """How many requests took longer than the last bucket edge below limit (in milliseconds)?"""
    return max(times.values(), default=0) - max((n for bucket, n in times.items() if bucket * 1000 <= limit), default=0)


def symptoms(now, before, hurt=HURT):
    found = {}
    for page, (n, failing, times) in compare(now, before).items():
        slowest = quantile(times, 0.95)
        limit = SLOW.get(page, 1000)
        if failing > FAILING and round(failing * n) >= hurt:
            found[f'{page} failing'] = f'{failing:.0%} of requests'
        if slowest and slowest > limit and slower(times, limit) >= hurt:
            found[f'{page} slow'] = f'slowest 5% take {slowest:.0f} ms or more, normally under {limit}'
    return found


def say(event, **details):
    print(json.dumps({'at': round(time.time(), 1), 'event': event, **details}), flush=True)


def main():
    known, calm, opened = {}, 0, None
    say('watching')
    while True:
        try:
            at = time.time()
            found = symptoms(snapshot(at), snapshot(at - WINDOW))
        except (httpx.HTTPError, ValueError, KeyError) as error:
            say('blind', error=repr(error))  # not being able to look is not the same as all being well
            time.sleep(EVERY)
            continue
        if found and not opened:
            opened, known = at, found
            say('incident opened', symptoms=found)
        elif found.keys() - known.keys():
            say('incident grew', symptoms={k: v for k, v in found.items() if k not in known})
            known = known | found
        calm = 0 if found else calm + 1
        if opened and calm == CALM:
            say('incident closed', lasted=round(at - opened), symptoms=list(known))
            opened, known = None, {}
        time.sleep(max(0, at + EVERY - time.time()))


if __name__ == '__main__':
    main()
