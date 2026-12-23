"""The payments service: charges a card once per order. The bank is simulated."""
import asyncio
import random
from fastapi import FastAPI
from pydantic import BaseModel, Field
from shop.db import lifespan, pool

BANK_SECONDS = 0.05  # typical time the bank takes to answer

app = FastAPI(title='payments', lifespan=lifespan)


class Charge(BaseModel):
    order_id: int
    amount_cents: int = Field(gt=0)
    card: str  # a made-up token, never a real card number


async def bank(card):
    """Mostly about 50 ms, sometimes much longer. The same card always takes the same time, so runs can be repeated."""
    await asyncio.sleep(BANK_SECONDS * random.Random(card).lognormvariate(0, 0.4))
    return 'declined' if card.startswith('declined') else 'paid'


@app.post('/payments')
async def pay(charge: Charge):
    status = await bank(charge.card)
    async with pool.connection() as db:
        await db.execute('INSERT INTO payments (order_id, amount_cents, status) VALUES (%s, %s, %s) ON CONFLICT DO NOTHING',
                         (charge.order_id, charge.amount_cents, status))
        # read it back: if this order was already charged, the first answer stands
        row = await (await db.execute('SELECT status FROM payments WHERE order_id = %s', (charge.order_id,))).fetchone()
    return row


@app.get('/health')
async def health():
    return {'status': 'ok'}
