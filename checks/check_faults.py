"""
Does each fault break what it should, only that, and heal completely? Start the shop first, then:

    uv run -m checks.check_faults
"""
import statistics
import time
import faults
from bench.evidence import evidence, lines
from checks.tools import buy, check, compose, shop


def look():
    """Median milliseconds to browse and to see my orders, and the answers when buying 1 or 3 of something."""
    def ms(path):
        return statistics.median(shop.get(path).elapsed.total_seconds() * 1000 for _ in range(15))
    return ms('/products'), ms('/customers/77/orders'), buy(lines=[(1, 1)]).status_code, buy(lines=[(1, 3)]).status_code


def healthy(when):
    browse, history, one, three = look()
    check(f'{when}: healthy', history < 5 and browse < 5 and (one, three) == (201, 201), f'{browse:.1f} ms, {history:.1f} ms, {one}, {three}')
    return history


def break_it(name):
    start = time.time_ns()
    faults.FAULTS[name]()
    seen = look()
    time.sleep(3)  # let the logs arrive
    return *seen, evidence(start)


compose('stop', 'traffic')
begin = time.time_ns()
faults.off()
look()  # warm up
normal = healthy('before')

browse, history, one, three, logs = break_it('slow-database')
check('slow-database: only my orders is slow', history > 5 * normal and browse < 5, f'{browse:.1f} ms, {history:.1f} ms')
check('slow-database: buying works, no errors logged', (one, three) == (201, 201) and not logs['error_lines'])
faults.off()
healthy('slow-database healed')

browse, history, one, three, logs = break_it('bad-deploy')
check('bad-deploy: buying 3 crashes, buying 1 works', (one, three) == (201, 500))
check('bad-deploy: looking works', browse < 5 and history < 5)
check('bad-deploy: the crash and the new version are in the logs',
      'KeyError: 3' in logs['last_error'] and 'orders 1.1.0' in logs['versions'], logs['versions'])
faults.off()
healthy('bad-deploy healed')

browse, history, one, three, logs = break_it('payment-outage')
check('payment-outage: nobody can buy', (one, three) == (502, 502))
check('payment-outage: looking works', browse < 5 and history < 5)
check('payment-outage: orders complains, payments is silent', logs['error_lines'] == {'orders': 2}, logs['error_lines'])
faults.off()
healthy('payment-outage healed')

said = ' '.join(text for *_, text in lines('{service_name=~"orders|payments"}', begin)).lower()
check('no log line gives the fault away', not any(word in said for word in ('fault', 'slow-database', 'bad-deploy', 'outage')))
compose('start', 'traffic')
