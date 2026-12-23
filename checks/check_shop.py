"""
Is the shop correct? Start it first (docker compose up -d --build), then:

    uv run -m checks.check_shop

Stops the payments container for a moment, to see what customers get.
"""
import subprocess
from concurrent.futures import ThreadPoolExecutor
import httpx

shop = httpx.Client(base_url='http://127.0.0.1:8100', timeout=15)


def compose(*args):
    return subprocess.run(['docker', 'compose', *args], check=True, capture_output=True, text=True).stdout.strip()


def sql(query):
    return compose('exec', '-T', 'db', 'psql', '-U', 'postgres', '-d', 'shop', '-Atc', query)


def check(name, ok, note=''):
    print('PASS' if ok else 'FAIL', name, note)
    assert ok, name


def buy(card='ok-check', lines=((1, 2), (2, 1)), customer=1):
    return shop.post('/orders', json={'customer_id': customer, 'card': card,
                                      'lines': [{'product_id': p, 'quantity': q} for p, q in lines]})


compose('stop', 'traffic')  # nobody else in the shop while we look
last = int(sql('SELECT max(id) FROM orders'))
products = shop.get('/products').json()
price = {p['id']: p['price_cents'] for p in products}
check('50 products', len(products) == 50)

r = buy()
check('order is paid', r.status_code == 201 and r.json()['status'] == 'paid')
check('total is right', r.json()['total_cents'] == 2 * price[1] + price[2], r.json()['total_cents'])
check('order is first in the history', shop.get('/customers/1/orders').json()[0]['id'] == r.json()['id'])

r = buy(card='declined-check')
check('declined card gets 402', r.status_code == 402)
check('and the order says declined', shop.get('/customers/1/orders').json()[0]['status'] == 'declined')

before = sql('SELECT count(*) FROM orders')
check('unknown product gets 404', buy(lines=[(999, 1)]).status_code == 404)
check('zero items gets 422', buy(lines=[(1, 0)]).status_code == 422)
check('neither left an order behind', sql('SELECT count(*) FROM orders') == before)

paid = sql("SELECT order_id, amount_cents FROM payments WHERE status = 'paid' ORDER BY order_id DESC LIMIT 1").split('|')
again = ("import httpx; print(httpx.post('http://payments:8000/payments', "
         f"json={{'order_id': {paid[0]}, 'amount_cents': {paid[1]}, 'card': 'declined-again'}}).json()['status'])")
check('paying twice gives the first answer', compose('exec', '-T', 'orders', 'python', '-c', again) == 'paid')
check('and charges once', sql(f'SELECT count(*) FROM payments WHERE order_id = {paid[0]}') == '1')

with ThreadPoolExecutor(50) as people:
    codes = list(people.map(lambda i: buy(customer=i + 1).status_code, range(200)))
check('200 orders, 50 at a time, all paid', codes == [201] * 200)

try:
    compose('stop', 'payments')
    r = buy()
    check('payments down gets 502', r.status_code == 502)
    check('and the order says failed', shop.get('/customers/1/orders').json()[0]['status'] == 'failed')
    check('browsing still works', shop.get('/products').status_code == 200)
finally:
    compose('up', '-d', '--wait', 'payments')
check('payments back, orders work again', buy().status_code == 201)

new = f'o.id > {last}'
check('every total equals its lines', sql(
    f'SELECT count(*) FROM orders o WHERE {new} AND total_cents <> '
    '(SELECT sum(quantity * price_cents) FROM order_lines WHERE order_id = o.id)') == '0')
check('every paid or declined order has one matching payment', sql(
    f"SELECT count(*) FROM orders o LEFT JOIN payments p ON p.order_id = o.id WHERE {new} AND o.status IN ('paid', 'declined') "
    'AND (p.status, p.amount_cents) IS DISTINCT FROM (o.status, o.total_cents)') == '0')
check('nothing stuck as pending', sql(f"SELECT count(*) FROM orders o WHERE {new} AND status = 'pending'") == '0')
compose('start', 'traffic')
