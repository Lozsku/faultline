"""What the checks share."""
import subprocess
import httpx

shop = httpx.Client(base_url='http://127.0.0.1:8100', timeout=15)


def compose(*args):
    return subprocess.run(['docker', 'compose', *args], check=True, capture_output=True, text=True).stdout.strip()


def check(name, ok, note=''):
    print('PASS' if ok else 'FAIL', name, note)
    assert ok, name


def buy(card='ok-check', lines=((1, 2), (2, 1)), customer=1):
    return shop.post('/orders', json={'customer_id': customer, 'card': card,
                                      'lines': [{'product_id': p, 'quantity': q} for p, q in lines]})
