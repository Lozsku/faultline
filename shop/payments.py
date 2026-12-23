"""The payments service: charges a card once per order. The bank is simulated."""
import asyncio
import logging
import random
from pathlib import Path
from fastapi import FastAPI
from pydantic import BaseModel, Field
from shop import watch
from shop.db import lifespan, pool

VERSION = '1.0.0'
BANK_SECONDS = 0.05  # typical time the bank takes to answer
BANK_TROUBLE = Path('/tmp/bank')  # the bank is outside our control: a number in this file makes it that many times slower
log = logging.getLogger('payments')

app = FastAPI(title='payments', lifespan=lifespan)
watch.start(app, 'payments', VERSION)


class Charge(BaseModel):
    order_id: int
    amount_cents: int = Field(gt=0)
    card: str  # a made-up token, never a real card number


async def bank(card):
    """Mostly about 50 ms, sometimes much longer. The same card always takes the same time, so runs can be repeated."""
    slower = float(BANK_TROUBLE.read_text()) if BANK_TROUBLE.exists() else 1
    await asyncio.sleep(slower * BANK_SECONDS * random.Random(card).lognormvariate(0, 0.4))
    return 'declined' if card.startswith('declined') else 'paid'


@app.post('/payments')
async def pay(charge: Charge):
    status = await bank(charge.card)
    async with pool.connection() as db:
        await db.execute('INSERT INTO payments (order_id, amount_cents, status) VALUES (%s, %s, %s) ON CONFLICT DO NOTHING',
                         (charge.order_id, charge.amount_cents, status))
        # read it back: if this order was already charged, the first answer stands
        row = await (await db.execute('SELECT status FROM payments WHERE order_id = %s', (charge.order_id,))).fetchone()
    log.info('order %s: bank said %s', charge.order_id, status, extra={'order_id': charge.order_id, 'status': status})
    return row


@app.get('/health')
async def health():
    return {'status': 'ok'}
