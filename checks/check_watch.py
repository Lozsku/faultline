"""
Can one purchase be followed from log line to trace to database? Do the numbers match what happened?
Start the shop first (docker compose up -d --build --wait), then:

    uv run -m checks.check_watch

Stops the watch container for a moment, to prove the shop doesn't need it.
"""
import time
import httpx
from checks.tools import buy, check, compose, shop

LOKI, PROMETHEUS, TEMPO = 'http://127.0.0.1:3100', 'http://127.0.0.1:9090', 'http://127.0.0.1:3200'


def wait_for(ask, seconds=40):
    """Logs, metrics and traces arrive a few seconds late: ask until there is an answer."""
    end = time.time() + seconds
    while True:
        answer = ask()
        if answer or time.time() > end:
            return answer
        time.sleep(1)


def logs(order_id):
    found = httpx.get(f'{LOKI}/loki/api/v1/query_range', params={
        'query': f'{{service_name=~"orders|payments"}} | order_id="{order_id}"', 'since': '10m'}).json()['data']['result']
    return [(s['stream']['service_name'], s['stream']['trace_id'], text) for s in found for _, text in s['values']]


def spans(trace_id):
    """[(service, name, id, parent id, start ns, end ns)] in the order they started."""
    r = httpx.get(f'{TEMPO}/api/traces/{trace_id}')
    if r.status_code != 200:
        return []
    found = []
    for batch in r.json()['batches']:
        service = next(a['value']['stringValue'] for a in batch['resource']['attributes'] if a['key'] == 'service.name')
        for s in (s for scope in batch['scopeSpans'] for s in scope['spans']):
            found.append((service, s['name'], s['spanId'], s.get('parentSpanId'), int(s['startTimeUnixNano']), int(s['endTimeUnixNano'])))
    return sorted(found, key=lambda s: s[4])


def counted():
    """{(service, status): requests} so far, according to the metrics."""
    found = httpx.get(f'{PROMETHEUS}/api/v1/query', params={
        'query': 'sum by (service_name, http_response_status_code) (http_server_request_duration_seconds_count)'}).json()['data']['result']
    return {(m['metric']['service_name'], m['metric']['http_response_status_code']): int(float(m['value'][1])) for m in found}


def main():
    compose('stop', 'traffic')
    time.sleep(12)  # let the last numbers arrive
    before = counted()

    order_id = buy().json()['id']
    lines = wait_for(lambda: len(found := logs(order_id)) >= 2 and found)
    check('both services logged the order', {service for service, *_ in lines} == {'orders', 'payments'})
    check('with the same trace id', len({trace for _, trace, _ in lines}) == 1, lines[0][1])
    check('and no card in the logs', not any('ok-check' in text for *_, text in lines))

    tree = wait_for(lambda: len(found := spans(lines[0][1])) >= 8 and found)
    for service, name, *_, start, end in tree:
        print(f'       {service:9}{(start - tree[0][4]) / 1e6:7.1f} ms  +{(end - start) / 1e6:6.1f} ms  {name}')
    ids = {s[2] for s in tree}
    check('the trace covers both services', {s[0] for s in tree} == {'orders', 'payments'})
    check('one tree: one root, no lost steps', [s[3] in ids for s in tree].count(False) == 1)
    check('the database steps are in it', {s[0] for s in tree if s[1].startswith(('INSERT', 'SELECT', 'UPDATE'))} == {'orders', 'payments'})
    check('steps fit inside the request', all(tree[0][4] <= s[4] and s[5] <= tree[0][5] for s in tree))

    for _ in range(30):
        shop.get('/products')
    for _ in range(3):
        buy(card='declined-check')
    expected = {('orders', '200'): 30, ('orders', '201'): 1, ('orders', '402'): 3, ('payments', '200'): 4}
    new = lambda: {k: v - before.get(k, 0) for k, v in counted().items() if v != before.get(k, 0)}
    wait_for(lambda: new() == expected)
    check('the metrics count every request, and nothing else', new() == expected, new())

    try:
        compose('stop', 'watch')
        took = [buy().elapsed.total_seconds() for _ in range(20)]
        check('watch down, shop fine', max(took) < 0.5, f'slowest of 20 orders: {max(took) * 1000:.0f} ms')
    finally:
        compose('up', '-d', '--wait', 'watch')
        compose('start', 'traffic')


if __name__ == '__main__':
    main()
