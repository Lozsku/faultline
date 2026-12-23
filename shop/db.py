"""The database connection pool, the same for both services."""
import os
from contextlib import asynccontextmanager
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool

pool = AsyncConnectionPool(
    os.environ.get('DATABASE_URL', 'postgresql://postgres@db/shop'),
    min_size=10, max_size=10, timeout=5,  # wait at most 5 s for a free connection
    kwargs={'row_factory': dict_row}, open=False)


@asynccontextmanager
async def lifespan(app):
    async with pool:
        yield
