"""
Break the shop on purpose. Nothing in the shop's logs, metrics or traces says which fault is on.

    uv run faults.py on slow-database     # the index behind "my orders" is gone
    uv run faults.py on bad-deploy        # orders 1.1.0 ships a bulk discount that crashes on 3 of anything
    uv run faults.py on payment-outage    # the payments service is down
    uv run faults.py off                  # heal everything
"""
import difflib
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

FOLDER = Path(__file__).parent
DEPLOYS = FOLDER / 'deploys.json'
INDEX = 'orders_by_customer ON orders (customer_id, created_at DESC)'

# the bad release, as (old code, new code) in shop/orders.py
RELEASE = [
    ("VERSION = '1.0.0'\n",
     "VERSION = '1.1.0'\nBULK_DISCOUNT = {1: 0, 2: 5}  # percent off when buying several of the same thing\n"),
    ("total = sum(prices[line.product_id] * line.quantity for line in order.lines)",
     "total = sum(prices[line.product_id] * line.quantity * (100 - BULK_DISCOUNT[line.quantity]) // 100 for line in order.lines)"),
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


def compose(*args):
    return subprocess.run(['docker', 'compose', *args], check=True, capture_output=True, text=True, cwd=FOLDER).stdout.strip()


def sql(query):
    return compose('exec', '-T', 'db', 'psql', '-U', 'postgres', '-d', 'shop', '-qAtc', query)


def slow_database():
    sql('DROP INDEX IF EXISTS orders_by_customer')


def bad_deploy():
    good = code = (FOLDER / 'shop/orders.py').read_text()
    for old, new in RELEASE:
        assert code.count(old) == 1, f'shop/orders.py changed, update RELEASE: {old}'
        code = code.replace(old, new)
    with tempfile.TemporaryDirectory() as folder:
        (Path(folder) / 'orders.py').write_text(code)
        compose('cp', f'{folder}/orders.py', 'orders:/app/shop/orders.py')
    diff = '\n'.join(difflib.unified_diff(good.splitlines(), code.splitlines(), 'shop/orders.py', 'shop/orders.py', n=1, lineterm=''))
    deployed({'at': time.time(), 'service': 'orders', 'version': '1.1.0', 'diff': diff})
    compose('restart', 'orders')
    compose('up', '-d', '--wait', '--no-recreate', 'orders')


def payment_outage():
    compose('stop', 'payments')


def off():
    deployed()
    sql(f'CREATE INDEX IF NOT EXISTS {INDEX}')
    compose('up', '-d', '--wait', 'payments')
    if "VERSION = '1.0.0'" not in compose('exec', '-T', 'orders', 'cat', '/app/shop/orders.py'):
        compose('up', '-d', '--wait', '--no-deps', '--force-recreate', 'orders')  # back to the code in the image


FAULTS = {'slow-database': slow_database, 'bad-deploy': bad_deploy, 'payment-outage': payment_outage}

if __name__ == '__main__':
    if sys.argv[1:] == ['off']:
        off()
    elif len(sys.argv) == 3 and sys.argv[1] == 'on' and sys.argv[2] in FAULTS:
        FAULTS[sys.argv[2]]()
    else:
        sys.exit(__doc__)
