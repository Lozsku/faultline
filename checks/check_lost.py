"""
Is anything lost when the shop is busy? Sends the 2,000 requests at 400 per second, then looks up every single purchase:

    uv run -m checks.check_lost
"""
import json
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
import httpx
from checks.check_watch import LOKI, counted, spans, wait_for
from checks.tools import check, compose

compose('stop', 'traffic')
time.sleep(7)  # let the last numbers arrive
before, start = counted(), time.time_ns()
sent = subprocess.run(['docker', 'compose', 'run', '--rm', '--no-deps', '-T', 'traffic', 'python', '-m', 'bench.traffic', 'replay', '400'],
                      check=True, capture_output=True, text=True).stdout
rows = json.loads(sent)['rows']
buys = sum(kind == 'order' for kind, *_ in rows)
looks = len(rows) - buys + 20  # and 20 to warm up


def lines(service):
    found = httpx.get(f'{LOKI}/loki/api/v1/query_range', params={
        'query': f'{{service_name="{service}"}} | order_id != ""', 'start': start, 'limit': 5000}).json()['data']['result']
    return [s['stream']['trace_id'] for s in found for _ in s['values']]


wait_for(lambda: len(lines('orders')) >= buys and len(lines('payments')) >= buys)
traces = lines('orders')
check('one log line per purchase in each service', len(traces) == len(lines('payments')) == buys, buys)
new = lambda: {k: v - before.get(k, 0) for k, v in counted().items()}
wait_for(lambda: new().get(('payments', '200')) == buys and new().get(('orders', '200')) == looks)
check('every request counted', (new()['orders', '200'], new()['payments', '200']) == (looks, buys), (looks, buys))


def complete(trace_id):
    found = wait_for(lambda: len(steps := spans(trace_id)) >= 9 and steps, 15) or []
    names = [step[1] for step in found]
    return names.count('SELECT') == 2 and names.count('UPDATE') == 1 and {'POST /orders', 'POST', 'POST /payments'} <= set(names)


with ThreadPoolExecutor(8) as readers:
    whole = sum(readers.map(complete, traces))
check('every purchase has its whole trace', whole == buys, f'{whole} of {buys}')
compose('start', 'traffic')
