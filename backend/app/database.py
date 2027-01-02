"""Saving form entries to Postgres."""

import asyncio
import hashlib
import json
import time

from psycopg import sql
from psycopg_pool import AsyncConnectionPool

REPEAT_WINDOW_SECONDS = 600
# Well under the 15 seconds that the form page waits for an answer.
SAVE_SECONDS = 8
HEALTH_SECONDS = 3

abandoned: set[asyncio.Task] = set()


def create_pool() -> AsyncConnectionPool:
    """The address and login come from libpq's PGHOST, PGDATABASE, PGUSER and PGPASSWORD."""
    return AsyncConnectionPool(
        min_size=1,
        max_size=5,
        timeout=5,
        open=False,
        check=AsyncConnectionPool.check_connection,
        kwargs={"connect_timeout": 5, "options": "-c statement_timeout=5000"},
    )


async def within(seconds: float, work):
    """The result of the work, or TimeoutError once the time is up.

    A frozen database does not answer a request to cancel either, so this cancels
    the work and leaves without waiting for it to stop.
    """
    task = asyncio.create_task(work)
    done, _ = await asyncio.wait({task}, timeout=seconds)
    if done:
        return task.result()
    abandoned.add(task)
    task.add_done_callback(forget)
    task.cancel()
    raise TimeoutError


def forget(task: asyncio.Task) -> None:
    abandoned.discard(task)
    if not task.cancelled():
        task.exception()  # marks it as seen, so that asyncio does not log it


def submission_key(entry: dict, now: float) -> str:
    """The same for identical entries sent within one ten-minute window."""
    window = int(now // REPEAT_WINDOW_SECONDS)
    content = json.dumps([window, entry], sort_keys=True)
    return hashlib.sha256(content.encode()).hexdigest()


async def save_entry(pool: AsyncConnectionPool, table: str, entry: dict) -> None:
    """Insert one entry. A repeat of the same entry is accepted but not saved twice."""
    row = {**entry, "submission_key": submission_key(entry, time.time())}
    query = sql.SQL("INSERT INTO {} ({}) VALUES ({}) ON CONFLICT DO NOTHING").format(
        sql.Identifier("forms", table),
        sql.SQL(", ").join(map(sql.Identifier, row)),
        sql.SQL(", ").join(map(sql.Placeholder, row)),
    )
    await within(SAVE_SECONDS, run(pool, query, row))


async def check_available(pool: AsyncConnectionPool) -> None:
    await within(HEALTH_SECONDS, run(pool, sql.SQL("SELECT 1")))


async def run(pool: AsyncConnectionPool, query: sql.Composable, values: dict | None = None) -> None:
    async with pool.connection() as connection:
        await connection.execute(query, values)
