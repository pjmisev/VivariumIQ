# Keeps each enclosure's stored status in sync with how recently it reported.
#
# A node is "active" while its newest reading is no older than
# NODE_OFFLINE_TIMEOUT_SECONDS; otherwise it is "offline". Enclosures that have
# never sent a reading keep whatever status they already have, because there is
# nothing to compare against and we do not want to flag an enclosure that was
# never up.
#
# This is the single source of truth for enclosure status: readings arriving
# over the broker (or the REST ingest endpoints) all land in weather_reading, so
# the watchdog reconciles status the same way regardless of how the data came
# in. Reading handlers still set last_seen, but they no longer need to decide
# whether a node is online.
#
# Runs as a background task started from the app lifespan, on the same event
# loop as the async database engine.

import asyncio
import os
from datetime import datetime

from sqlalchemy import func, select

import models
from database import SessionLocal

# a node is online while its newest reading is within this many seconds
NODE_OFFLINE_TIMEOUT_SECONDS = int(os.getenv("NODE_OFFLINE_TIMEOUT_SECONDS", "300"))
# how often the watchdog reconciles status
NODE_OFFLINE_CHECK_INTERVAL_SECONDS = int(
    os.getenv("NODE_OFFLINE_CHECK_INTERVAL_SECONDS", "30")
)

_task: asyncio.Task | None = None


async def _latest_reading_by_node(db) -> dict[int, datetime]:
    result = await db.execute(
        select(
            models.WeatherReading.node_id,
            func.max(models.WeatherReading.recorded_at),
        ).group_by(models.WeatherReading.node_id)
    )
    return {node_id: last_reading for node_id, last_reading in result.all()}


async def reconcile_node_statuses(db, timeout_seconds=None, now=None) -> int:
    """Set node.status from reading freshness. Returns the number changed.

    ``now`` is taken from the database clock by default so it lines up with
    recorded_at regardless of the timezone the server or container runs in.
    """
    timeout_seconds = (
        timeout_seconds if timeout_seconds is not None else NODE_OFFLINE_TIMEOUT_SECONDS
    )
    if now is None:
        now = await db.scalar(select(func.now()))

    latest = await _latest_reading_by_node(db)
    changed = 0

    result = await db.execute(select(models.Node))
    for node in result.scalars().all():
        last_reading = latest.get(node.node_id)
        if last_reading is None:
            continue  # never reported a reading; leave its status alone

        online = (now - last_reading).total_seconds() <= timeout_seconds
        desired = "active" if online else "offline"
        if node.status == desired:
            continue

        node.status = desired
        changed += 1

    if changed:
        await db.commit()
    return changed


async def _run() -> None:
    print(
        f"node watchdog started: online window={NODE_OFFLINE_TIMEOUT_SECONDS}s "
        f"interval={NODE_OFFLINE_CHECK_INTERVAL_SECONDS}s"
    )
    while True:
        try:
            async with SessionLocal() as db:
                changed = await reconcile_node_statuses(db)
            if changed:
                print(f"node watchdog: updated {changed} node status(es)")
        except Exception as error:
            # never let one bad pass kill the loop
            print(f"node watchdog error: {error}")
        await asyncio.sleep(NODE_OFFLINE_CHECK_INTERVAL_SECONDS)


def start_node_watchdog() -> None:
    global _task
    _task = asyncio.create_task(_run())


async def stop_node_watchdog() -> None:
    global _task
    if _task is not None:
        task, _task = _task, None
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
