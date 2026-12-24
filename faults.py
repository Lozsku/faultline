"""
Break the shop on purpose. Nothing in the shop's logs, metrics or traces says which fault is on.

    uv run faults.py on slow-database     # the index behind "my orders" is gone
    uv run faults.py on bad-deploy        # orders 1.1.0 ships a bulk discount that crashes on 3 of anything
    uv run faults.py on payment-outage    # the payments service is down
    uv run faults.py on slow-release      # orders 1.1.0 looks up "my orders" in a way the index can't help with
    uv run faults.py on blocked-table     # somebody locks the payments table and goes for lunch
    uv run faults.py on slow-bank         # the bank takes 10 times as long
    uv run faults.py on restarting        # the payments service stops and starts, over and over
    uv run faults.py on bad-prices        # a price import in the wrong unit: everything costs 100,000 times too much
    uv run faults.py on two-at-once       # slow-database and payment-outage together
    uv run faults.py on wrong-address     # orders was restarted with a typing error in the address of payments
    uv run faults.py on read-only-db      # the database was switched to read-only: looking works, buying doesn't
    uv run faults.py on slow-payments     # payments 1.1.0 waits for a fraud check on every purchase
    uv run faults.py on database-down     # the database is stopped
    uv run faults.py on wrong-suspect     # bad-prices, right after a harmless release of orders
    uv run faults.py on innocent-log      # slow-bank, right after a release of payments that changes a log line
    uv run faults.py on innocent-page     # read-only-db, right after a release of orders that changes another page
    uv run faults.py on innocent-nearby   # read-only-db, right after a release of orders that changes a harmless line next to the crash
    uv run faults.py on wrong-unit        # orders 1.1.0 counts in the wrong unit: the same error as bad-prices, but the release did it
    uv run faults.py on bad-log-line      # orders 1.1.0 changes only a log line, and that line crashes
    uv run faults.py off                  # heal everything
"""
import difflib
import json
import os
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

FOLDER = Path(__file__).parent
DEPLOYS = FOLDER / 'deploys.json'
RESTARTER = FOLDER / '.restarter'  # the process that keeps restarting payments
INDEX = 'orders_by_customer ON orders (customer_id, created_at DESC)'

# the releases, as (old code, new code)
RELEASE = [
    ("VERSION = '1.0.0'\n",
     "VERSION = '1.1.0'\nBULK_DISCOUNT = {1: 0, 2: 5}  # percent off when buying several of the same thing\n"),
    ("total = sum(prices[line.product_id] * line.quantity for line in order.lines)",
     "total = sum(prices[line.product_id] * line.quantity * (100 - BULK_DISCOUNT[line.quantity]) // 100 for line in order.lines)"),
]
SLOW_RELEASE = [
    ("VERSION = '1.0.0'\n", "VERSION = '1.1.0'\n"),
    ('WHERE customer_id = %s ORDER BY', 'WHERE customer_id::text = %s::text ORDER BY'),  # as text, so the index is no use
]
HARMLESS_RELEASE = [
    ("VERSION = '1.0.0'\n", "VERSION = '1.1.0'\n"),
    ("log.info('order %s %s, %s cents'", "log.info('order %s is %s, %s cents'"),
]
PAGE_RELEASE = [
    ("VERSION = '1.0.0'\n", "VERSION = '1.1.0'\n"),
    ('ORDER BY created_at DESC LIMIT 20', 'ORDER BY created_at DESC LIMIT 25'),
]
NEARBY_RELEASE = [
    ("VERSION = '1.0.0'\n", "VERSION = '1.1.0'\n"),
    ('total = sum(prices[line.product_id] * line.quantity for line in order.lines)',
     'total = sum(line.quantity * prices[line.product_id] for line in order.lines)'),
]
WRONG_UNIT = [
    ("VERSION = '1.0.0'\n", "VERSION = '1.1.0'\n"),
    ('total = sum(prices[line.product_id] * line.quantity for line in order.lines)',
     'total = sum(prices[line.product_id] * line.quantity * 100_000 for line in order.lines)'),
]
BAD_LOG_LINE = [
    ("VERSION = '1.0.0'\n", "VERSION = '1.1.0'\n"),
    ("log.info('order %s %s, %s cents', order_id, status, total,",
     "log.info('order %s %s, %s cents, also bought %s', order_id, status, total, order.lines[1].product_id,"),
]
HARMLESS_PAYMENTS = [
    ("VERSION = '1.0.0'\n", "VERSION = '1.1.0'\n"),
    ("log.info('order %s: bank said %s'", "log.info('order %s: the bank said %s'"),
]
SLOW_PAYMENTS = [
    ("VERSION = '1.0.0'\n", "VERSION = '1.1.0'\n"),
    ("    status = await bank(charge.card)\n", "    await asyncio.sleep(0.5)  # give the fraud check time to finish\n    status = await bank(charge.card)\n"),
]


# a harmless deployment that is always in the history, so that "something was deployed" is never proof by itself
HARMLESS = {'service': 'payments', 'version': '1.0.0', 'diff': '''--- shop/payments.py
+++ shop/payments.py
@@
-    log.info('order %s: bank answered %s', charge.order_id, status, extra={'order_id': charge.order_id, 'status': status})
+    log.info('order %s: bank said %s', charge.order_id, status, extra={'order_id': charge.order_id, 'status': status})'''}


def deployed(*changes):
    """What a deployment tool would remember."""
    DEPLOYS.write_text(json.dumps([{'at': time.time() - 240, **HARMLESS}, *changes], indent=1))


def compose(*args, **settings):
    return subprocess.run(['docker', 'compose', *args], env=os.environ | settings, check=True, capture_output=True, text=True, cwd=FOLDER).stdout.strip()


def sql(query):
    return compose('exec', '-T', 'db', 'psql', '-U', 'postgres', '-d', 'shop', '-qAtc', query)


def slow_database():
    sql('DROP INDEX IF EXISTS orders_by_customer')


def release(changes, service='orders'):
    good = code = (FOLDER / f'shop/{service}.py').read_text()
    for old, new in changes:
        assert code.count(old) == 1, f'shop/{service}.py changed, update the releases: {old}'
        code = code.replace(old, new)
    with tempfile.TemporaryDirectory() as folder:
        (Path(folder) / 'new.py').write_text(code)
        compose('cp', f'{folder}/new.py', f'{service}:/app/shop/{service}.py')
    diff = '\n'.join(difflib.unified_diff(good.splitlines(), code.splitlines(), f'shop/{service}.py', f'shop/{service}.py', n=1, lineterm=''))
    deployed({'at': time.time(), 'service': service, 'version': '1.1.0', 'diff': diff})
    compose('restart', service)
    compose('up', '-d', '--wait', '--no-deps', '--no-recreate', service)


def bad_deploy():
    release(RELEASE)


def slow_release():
    release(SLOW_RELEASE)


def payment_outage():
    compose('stop', 'payments')


def blocked_table():
    compose('exec', '-d', 'db', 'psql', '-U', 'postgres', '-d', 'shop', '-c', 'BEGIN', '-c', 'LOCK TABLE payments', '-c', 'SELECT pg_sleep(900)')


def slow_bank():
    compose('exec', '-T', 'payments', 'sh', '-c', 'echo 10 > /tmp/bank')


def restarting():
    keep = subprocess.Popen([sys.executable, __file__, 'keep-restarting'], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    RESTARTER.write_text(str(keep.pid))


def keep_restarting():
    while True:
        compose('stop', '-t', '1', 'payments')
        time.sleep(4)
        compose('start', 'payments')
        time.sleep(5)


def bad_prices():
    sql('UPDATE products SET price_cents = price_cents * 100000 WHERE price_cents < 100000')


def two_at_once():
    slow_database()
    payment_outage()


def wrong_address():
    compose('up', '-d', '--wait', '--no-deps', 'orders', PAYMENTS_URL='http://payment:8000')


def read_only_db():
    sql('ALTER SYSTEM SET default_transaction_read_only = on')
    sql('SELECT pg_reload_conf()')


def slow_payments():
    release(SLOW_PAYMENTS, 'payments')


def database_down():
    compose('stop', 'db')


def wrong_suspect():
    release(HARMLESS_RELEASE)
    bad_prices()


def innocent_log():
    release(HARMLESS_PAYMENTS, 'payments')
    slow_bank()


def innocent_page():
    release(PAGE_RELEASE)
    read_only_db()


def innocent_nearby():
    release(NEARBY_RELEASE)
    read_only_db()


def wrong_unit():
    release(WRONG_UNIT)


def bad_log_line():
    release(BAD_LOG_LINE)


def off():
    deployed()
    if RESTARTER.exists():
        try:
            os.killpg(int(RESTARTER.read_text()), signal.SIGTERM)  # it leads its own group, so a running docker command goes too
        except ProcessLookupError:
            pass
        RESTARTER.unlink()
    if 'db' not in compose('ps', '--services', '--status', 'running').splitlines():
        compose('up', '-d', '--wait', 'db')
        compose('restart', 'orders', 'payments')  # left alone they wait longer and longer before they try the database again
        compose('up', '-d', '--wait', '--no-deps', '--no-recreate', 'orders', 'payments')
    if sql('SHOW default_transaction_read_only') == 'on':
        sql('ALTER SYSTEM RESET default_transaction_read_only')
        sql('SELECT pg_reload_conf()')
        time.sleep(1)
    sql("SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE query LIKE 'SELECT pg_sleep%' AND pid <> pg_backend_pid()")
    sql('UPDATE products SET price_cents = price_cents / 100000 WHERE price_cents > 100000')
    sql(f'CREATE INDEX IF NOT EXISTS {INDEX}')
    compose('up', '-d', '--wait', 'payments')
    compose('exec', '-T', 'payments', 'rm', '-f', '/tmp/bank')
    for service in ('payments', 'orders'):
        if "VERSION = '1.0.0'" not in compose('exec', '-T', service, 'cat', f'/app/shop/{service}.py'):
            compose('up', '-d', '--wait', '--no-deps', '--force-recreate', service)  # back to the code in the image
    compose('up', '-d', '--wait', '--no-deps', 'orders')  # back to its normal settings, if they were changed


FAULTS = {'slow-database': slow_database, 'bad-deploy': bad_deploy, 'payment-outage': payment_outage, 'slow-release': slow_release,
          'blocked-table': blocked_table, 'slow-bank': slow_bank, 'restarting': restarting, 'bad-prices': bad_prices, 'two-at-once': two_at_once,
          'wrong-address': wrong_address, 'read-only-db': read_only_db, 'slow-payments': slow_payments, 'database-down': database_down,
          'wrong-suspect': wrong_suspect, 'innocent-log': innocent_log, 'innocent-page': innocent_page, 'innocent-nearby': innocent_nearby,
          'wrong-unit': wrong_unit, 'bad-log-line': bad_log_line}

if __name__ == '__main__':
    if sys.argv[1:] == ['off']:
        off()
    elif len(sys.argv) == 3 and sys.argv[1] == 'on' and sys.argv[2] in FAULTS:
        FAULTS[sys.argv[2]]()
    elif sys.argv[1:] == ['keep-restarting']:
        keep_restarting()
    else:
        sys.exit(__doc__)
