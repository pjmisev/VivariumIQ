from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import selectinload

import models
from deps import CurrentUserDep, SessionDep
from schemas import NodeReadingCreate, NodeResponse, ReadingResponse

router = APIRouter()


@router.get("/api/readings", response_model=list[ReadingResponse])
async def get_readings(
    current_user: CurrentUserDep,
    db: SessionDep,
    node_id: int | None = None,
    limit: int | None = Query(default=None, ge=1, le=5000),
):
    query = (
        select(models.WeatherReading)
        .join(models.Node, models.WeatherReading.node_id == models.Node.node_id)
        .where(models.Node.user_id == current_user.user_id)
    )
    if node_id is not None:
        query = query.where(models.WeatherReading.node_id == node_id)
    query = query.order_by(
        models.WeatherReading.recorded_at.desc(),
        models.WeatherReading.reading_id.desc(),
    )
    if limit is not None:
        query = query.limit(limit)
    result = await db.execute(query)
    return result.scalars().all()


@router.get("/api/reading/{reading_id}", response_model=ReadingResponse)
async def get_reading(reading_id: int, current_user: CurrentUserDep, db: SessionDep):
    result = await db.execute(
        select(models.WeatherReading).where(models.WeatherReading.reading_id == reading_id)
    )
    reading = result.scalars().first()
    if not reading:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Weather reading not found")
    node = await db.get(models.Node, reading.node_id)
    if not node or node.user_id != current_user.user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not allowed to view this reading")
    return reading


@router.post("/api/node/{node_id}/reading", response_model=ReadingResponse, status_code=status.HTTP_201_CREATED)
async def ingest_node_reading(node_id: int, reading: NodeReadingCreate, current_user: CurrentUserDep, db: SessionDep):
    result = await db.execute(select(models.Node).where(models.Node.node_id == node_id))
    node = result.scalars().first()
    if not node:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Node not found")
    if node.user_id != current_user.user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not allowed to report readings for this node")
    node.last_seen = datetime.now(timezone.utc)
    node.status = "active"
    new_reading = models.WeatherReading(
        node_id=node_id,
        temperature=reading.temperature,
        humidity=reading.humidity,
        pressure=reading.pressure,
        motion_detected=reading.motion_detected
    )
    db.add(new_reading)
    await db.commit()
    await db.refresh(new_reading)
    return new_reading


@router.post("/api/node/{node_id}/heartbeat", response_model=NodeResponse)
async def node_heartbeat(node_id: int, current_user: CurrentUserDep, db: SessionDep):
    result = await db.execute(
        select(models.Node)
        .where(models.Node.node_id == node_id)
        .options(selectinload(models.Node.targets))
    )
    node = result.scalars().first()
    if not node:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Node not found")
    if node.user_id != current_user.user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not allowed to manage this node")
    node.last_seen = datetime.now(timezone.utc)
    node.status = "active"
    await db.commit()
    await db.refresh(node)
    return node
