"""
What the logs say about the time since a moment (in nanoseconds): uv run -m bench.evidence 1766480000000000000
This is what an investigator can see. It never includes which fault was on.
"""
import json
import sys
from collections import Counter
import httpx

LOKI = 'http://127.0.0.1:3100'


def lines(query, start):
    """[(service, version, level, text, with the stack trace if there is one)]"""
    r = httpx.get(f'{LOKI}/loki/api/v1/query_range', params={'query': query, 'start': start, 'limit': 5000}).json()
    return [(s['stream']['service_name'], s['stream'].get('service_version'), s['stream'].get('severity_text'),
             text + s['stream'].get('exception_stacktrace', ''))
            for s in r['data']['result'] for _, text in s['values']]


def evidence(start):
    found = lines('{service_name=~"orders|payments"}', start)
    return {'lines': Counter(service for service, *_ in found),
            'error_lines': Counter(service for service, _, level, _ in found if level == 'ERROR'),
            'versions': sorted({f'{service} {version}' for service, version, *_ in found}),
            'last_error': next((text[-300:] for *_, level, text in found if level == 'ERROR'), None)}


if __name__ == '__main__':
    print(json.dumps(evidence(int(sys.argv[1])), indent=1))
