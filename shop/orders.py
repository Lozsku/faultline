"""The orders service: what customers talk to. Start reading here."""
import logging
import os
from contextlib import asynccontextmanager
import httpx
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from shop import db, watch
from shop.db import pool

VERSION = '1.0.0'
PAYMENTS_URL = os.environ.get('PAYMENTS_URL', 'http://payments:8000')
PAYMENT_TIMEOUT = 2.0  # seconds
log = logging.getLogger('orders')


@asynccontextmanager
async def lifespan(app):
    async with db.lifespan(app), httpx.AsyncClient(base_url=PAYMENTS_URL, timeout=PAYMENT_TIMEOUT) as app.state.payments:
        yield


app = FastAPI(title='orders', lifespan=lifespan)
watch.start(app, 'orders', VERSION)


class Line(BaseModel):
    product_id: int
    quantity: int = Field(ge=1, le=100)


class NewOrder(BaseModel):
    customer_id: int
    card: str
    lines: list[Line] = Field(min_length=1, max_length=20)


@app.get('/products')
async def products():
    async with pool.connection() as db:
        return await (await db.execute('SELECT * FROM products ORDER BY id')).fetchall()


@app.get('/customers/{customer_id}/orders')
async def history(customer_id: int):
    async with pool.connection() as db:
        return await (await db.execute(
            'SELECT * FROM orders WHERE customer_id = %s ORDER BY created_at DESC LIMIT 20', (customer_id,))).fetchall()


@app.post('/orders', status_code=201)
async def place_order(order: NewOrder):
    # 1. write the order down as pending
    async with pool.connection() as db:
        rows = await (await db.execute('SELECT id, price_cents FROM products WHERE id = ANY(%s)',
                                       ([line.product_id for line in order.lines],))).fetchall()
        prices = {row['id']: row['price_cents'] for row in rows}
        if any(line.product_id not in prices for line in order.lines):
            raise HTTPException(404, 'no such product')
        total = sum(prices[line.product_id] * line.quantity for line in order.lines)
        order_id = (await (await db.execute(
            "INSERT INTO orders (customer_id, total_cents, status) VALUES (%s, %s, 'pending') RETURNING id",
            (order.customer_id, total))).fetchone())['id']
        for line in order.lines:
            await db.execute('INSERT INTO order_lines VALUES (%s, %s, %s, %s)',
                             (order_id, line.product_id, line.quantity, prices[line.product_id]))
    # 2. ask for the money, holding no database connection while we wait
    try:
        answer = await app.state.payments.post(
            '/payments', json={'order_id': order_id, 'amount_cents': total, 'card': order.card})
        answer.raise_for_status()
        status = answer.json()['status']
    except httpx.HTTPError as error:
        status = 'failed'
        log.error('order %s: payments did not answer: %r', order_id, error, extra={'order_id': order_id})
    # 3. write down how it ended
    async with pool.connection() as db:
        await db.execute('UPDATE orders SET status = %s WHERE id = %s', (status, order_id))
    log.info('order %s %s, %s cents', order_id, status, total, extra={'order_id': order_id, 'status': status})
    if status == 'failed':
        raise HTTPException(502, f'order {order_id}: payments did not answer')
    if status == 'declined':
        raise HTTPException(402, f'order {order_id}: card declined')
    return {'id': order_id, 'status': status, 'total_cents': total}


@app.get('/health')
async def health():
    return {'status': 'ok'}
