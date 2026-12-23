"""
What the investigator can look at. Six questions, all read-only: nothing here can change the shop.

Every line of every answer gets an id such as E2.4, so a diagnosis can point at exactly what it is based on.
"Before" is a healthy stretch well ahead of the incident; "during" runs from just before it was noticed until now.
"""
import json
import re
import subprocess
import time
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from statistics import median
import httpx
from detect import compare, quantile, snapshot

LOKI, TEMPO = 'http://127.0.0.1:3100', 'http://127.0.0.1:3200'
FOLDER = Path(__file__).parent
DEPLOYS = FOLDER / 'deploys.json'   # written by whoever deploys
SERVICES = ('orders', 'payments', 'db')
TRACES = 60                         # how many requests to look inside, per period


class Tools:
    def __init__(self, noticed, now=None):
        now = now or time.time()
        self.before, self.during = (noticed - 60, noticed - 15), (noticed - 6, now)
        self.lines = {}  # every piece of evidence shown so far: {id: text}
        self.asked = 0

    def answer(self, name, arguments):
        """Run one tool and number its lines."""
        self.asked += 1
        try:
            found = getattr(self, name)(**arguments) if name in SPECS else [f'there is no tool called {name}']
        except (httpx.HTTPError, subprocess.SubprocessError, ValueError, KeyError, TypeError) as error:
            found = [f'this tool failed: {type(error).__name__}']
        numbered = {f'E{self.asked}.{i}': line for i, line in enumerate(found or ['nothing found'], 1)}
        self.lines |= numbered
        return '\n'.join(f'{k}  {v}' for k, v in numbered.items())

    def page_numbers(self):
        out = []
        for service in ('orders', 'payments'):
            series = f'http_server_request_duration_seconds_bucket{{service_name="{service}"}}'
            stats = {period: (compare(snapshot(end, series), snapshot(start, series)), end - start)
                     for period, (start, end) in (('before', self.before), ('during', self.during))}
            pages = sorted(set(stats['before'][0]) | set(stats['during'][0]))
            for page in pages:
                def tell(period):
                    pages, seconds = stats[period]
                    if page not in pages:
                        return 'almost no requests'
                    n, failing, times = pages[page]
                    ms = [quantile(times, q) for q in (0.5, 0.95)]
                    speed = f'typical {ms[0]:.0f} ms, slowest 5% over {ms[1]:.0f} ms' if ms[0] else 'too few successes to time'
                    return f'{n / seconds:.1f} requests/s, {failing:.0%} failing, {speed}'
                out.append(f"{service} {page} | before: {tell('before')} | during: {tell('during')}")
        return out

    def search_logs(self, service='', level='', contains=''):
        query = f'{{service_name=~"{service if service in SERVICES else "orders|payments"}"}}'
        if level.upper() in ('INFO', 'WARNING', 'ERROR'):
            query += f' | severity_text="{level.upper()}"'
        kinds = defaultdict(lambda: {'before': 0, 'during': 0, 'example': ''})
        for period, (start, end) in (('before', self.before), ('during', self.during)):
            r = httpx.get(f'{LOKI}/loki/api/v1/query_range', timeout=15, params={
                'query': query, 'start': int(start * 1e9), 'end': int(end * 1e9), 'limit': 5000}).json()
            for s in r['data']['result']:
                labels = s['stream']
                stack = labels.get('exception_stacktrace', '').strip().splitlines()
                for _, text in s['values']:
                    text = text.strip() + (' | ' + ' / '.join(x.strip() for x in stack[-4:] if x.strip(' ~^')) if stack else '')
                    if contains.lower() not in text.lower():
                        continue
                    kind = (labels['service_name'], labels.get('service_version'), labels.get('severity_text'), re.sub(r'\d+', 'N', text))
                    kinds[kind][period] += 1
                    kinds[kind]['example'] = text
        ranked = sorted(kinds.items(), key=lambda k: (k[0][2] != 'ERROR', -k[1]['during']))[:15]
        return [f"{service} {version} {level} | before: {k['before']} times, during: {k['during']} times | for example: {k['example'][:600]}"
                for (service, version, level, _), k in ranked]

    def step_times(self):
        """Look inside real requests: how long did each step take, before and during?"""
        steps = defaultdict(lambda: {'before': [], 'during': [], 'errors': 0, 'trace': ''})
        with httpx.Client(base_url=TEMPO, timeout=15) as tempo:
            for period, (start, end) in (('before', self.before), ('during', self.during)):
                found = tempo.get('/api/search', params={'q': '{resource.service.name="orders" && kind=server}', 'limit': TRACES,
                                                         'start': int(start), 'end': int(end) + 1}).json()
                for trace in found.get('traces', []):
                    batches = tempo.get(f"/api/traces/{trace['traceID']}").json()['batches']
                    spans = [(self._service(b), s, self._attributes(s)) for b in batches for sc in b['scopeSpans'] for s in sc['spans']]
                    root = next((a.get('http.route') for service, s, a in spans if service == 'orders' and a.get('http.route')), '?')
                    for service, s, a in spans:
                        step = steps[root, service, a.get('db.statement') or s['name']]
                        step[period].append((int(s['endTimeUnixNano']) - int(s['startTimeUnixNano'])) / 1e6)
                        step['errors'] += period == 'during' and s.get('status', {}).get('code') == 'STATUS_CODE_ERROR'
                        step['trace'] = trace['traceID']
        if not any(s['during'] for s in steps.values()):
            return ['no requests from the incident are recorded yet: they arrive about 12 seconds late']
        tell = lambda t: f'{median(t):.1f} ms typical in {len(t)}' if t else 'never happened'
        return [f"{root} > {service}: {name} | before: {tell(s['before'])} | during: {tell(s['during'])}, {s['errors']} with errors | trace {s['trace']}"
                for (root, service, name), s in sorted(steps.items())]

    @staticmethod
    def _service(batch):
        return next(a['value']['stringValue'] for a in batch['resource']['attributes'] if a['key'] == 'service.name')

    @staticmethod
    def _attributes(span):
        return {a['key']: next(iter(a['value'].values())) for a in span.get('attributes', [])}

    def recent_changes(self):
        clock = lambda t: f'{(self.during[0] + 6 - t) / 60:.1f} minutes before the incident was noticed'
        return [f"{d['service']} {d['version']} deployed {clock(d['at'])}. Code change:\n{d['diff']}"
                for d in json.loads(DEPLOYS.read_text())] if DEPLOYS.exists() else []

    def database_state(self):
        def ask(label, query):
            """Each question on its own: when a table is locked one of them may hang, and the others still matter."""
            try:
                out = subprocess.run(
                    ['docker', 'compose', 'exec', '-T', '-e', 'PGOPTIONS=-c default_transaction_read_only=on -c statement_timeout=3000', 'db',
                     'psql', '-U', 'postgres', '-d', 'shop', '-Atc', query], check=True, capture_output=True, text=True, cwd=FOLDER).stdout
                return [f'{label} {x}' for x in out.splitlines()]
            except subprocess.CalledProcessError as error:
                return [f'{label} could not be read: {error.stderr.strip().splitlines()[-1] if error.stderr.strip() else "no answer"}']
        return (ask('table', "SELECT relname || ', about ' || n_live_tup || ' rows, indexes: ' || coalesce((SELECT "
                             "string_agg(regexp_replace(indexdef, '^.* USING ', ''), '; ') FROM pg_indexes WHERE tablename = relname), 'none') "
                             "FROM pg_stat_user_tables ORDER BY relname")
                + ask('connections:', "SELECT count(*) || ' ' || coalesce(state, 'background') FROM pg_stat_activity WHERE datname = 'shop' GROUP BY state")
                + ask('waiting for a lock:', 'SELECT count(*) FROM pg_locks WHERE NOT granted'))

    def service_state(self):
        out = subprocess.run(['docker', 'compose', 'ps', '-a', '--format', 'json'], check=True, capture_output=True, text=True, cwd=FOLDER).stdout
        found = {s['Service']: s for s in map(json.loads, out.splitlines())}
        return [f"{name}: {found[name]['State']}, {found[name]['Status']}" if name in found else f'{name}: does not exist' for name in SERVICES]


def spec(description, **properties):
    return {'description': description, 'parameters': {'type': 'OBJECT', 'properties': properties}} if properties else {'description': description}


SPECS = {
    'page_numbers': spec('Requests per second, share failing and speed of every page of both services, before and during the incident.'),
    'search_logs': spec('Log lines before and during the incident. Lines that differ only in numbers are counted together. Crashes include the end of the stack trace.',
                        service={'type': 'STRING', 'description': 'orders or payments; leave out for both'},
                        level={'type': 'STRING', 'description': 'INFO, WARNING or ERROR; leave out for all'},
                        contains={'type': 'STRING', 'description': 'only lines containing this text'}),
    'step_times': spec('Looks inside real requests: how long each step took (database queries, calls to other services), before and during the incident.'),
    'recent_changes': spec('Recent deployments, with the code that changed.'),
    'database_state': spec('Tables with their size and indexes, open connections, and waits for locks, as they are now.'),
    'service_state': spec('Whether each service and the database is running now, and since when.'),
}
