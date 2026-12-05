from datetime import datetime, timedelta

import pytest_asyncio
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

import models
from database import Base
from node_watchdog import reconcile_node_statuses


@pytest_asyncio.fixture
async def db_session():
    engine = create_async_engine(
        "sqlite+aiosqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as session:
        yield session
    await engine.dispose()


async def _seed_node(db, *, recorded_at=None, status="inactive"):
    user = models.User(username="pijus", email="pijus@example.com", password_hash="x")
    db.add(user)
    await db.flush()

    node = models.Node(user_id=user.user_id, node_name="Pi 5", status=status)
    db.add(node)
    await db.flush()

    if recorded_at is not None:
        db.add(
            models.WeatherReading(
                node_id=node.node_id, temperature=21.5, recorded_at=recorded_at
            )
        )
    await db.commit()
    return node


async def test_stale_reading_marks_node_offline(db_session):
    recorded = datetime(2026, 12, 8, 9, 0, 0)
    node = await _seed_node(db_session, recorded_at=recorded, status="active")

    changed = await reconcile_node_statuses(
        db_session, timeout_seconds=300, now=recorded + timedelta(seconds=301)
    )

    assert changed == 1
    await db_session.refresh(node)
    assert node.status == "offline"


async def test_recent_reading_keeps_node_active(db_session):
    recorded = datetime(2026, 12, 8, 9, 0, 0)
    node = await _seed_node(db_session, recorded_at=recorded, status="offline")

    changed = await reconcile_node_statuses(
        db_session, timeout_seconds=300, now=recorded + timedelta(seconds=10)
    )

    assert changed == 1
    await db_session.refresh(node)
    assert node.status == "active"


async def test_node_without_readings_is_left_alone(db_session):
    node = await _seed_node(db_session, status="inactive")

    changed = await reconcile_node_statuses(
        db_session, now=datetime(2026, 12, 8, 10, 0, 0)
    )

    assert changed == 0
    await db_session.refresh(node)
    assert node.status == "inactive"
