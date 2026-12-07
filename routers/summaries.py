from fastapi import APIRouter, HTTPException
from sqlalchemy import func, select

import models
from deps import CurrentUserDep, SessionDep
from schemas import DailySummaryResponse, HourlySummaryResponse

router = APIRouter()


@router.get("/api/nodes/{node_id}/summaries/hourly", response_model=list[HourlySummaryResponse])
async def get_hourly_summaries(node_id: int, current_user: CurrentUserDep, db: SessionDep):
    result = await db.execute(select(models.Node).where(models.Node.node_id == node_id))
    node = result.scalars().first()
    if not node:
        raise HTTPException(status_code=404, detail="Node not found")
    if node.user_id != current_user.user_id:
        raise HTTPException(status_code=403, detail="Not allowed to view this node")
    result = await db.execute(select(models.HourlySummary).where(models.HourlySummary.node_id == node_id).order_by(models.HourlySummary.hour_start.desc()))
    return result.scalars().all()


@router.get("/api/nodes/{node_id}/summaries/daily", response_model=list[DailySummaryResponse])
async def get_daily_summaries(node_id: int, current_user: CurrentUserDep, db: SessionDep):
    result = await db.execute(select(models.Node).where(models.Node.node_id == node_id))
    node = result.scalars().first()
    if not node:
        raise HTTPException(status_code=404, detail="Node not found")
    if node.user_id != current_user.user_id:
        raise HTTPException(status_code=403, detail="Not allowed to view this node")
    summary_date = func.date(models.HourlySummary.hour_start)
    result = await db.execute(
        select(
            summary_date.label("date"),
            (func.sum(models.HourlySummary.avg_temperature * models.HourlySummary.reading_count) / func.nullif(func.sum(models.HourlySummary.reading_count), 0)).label("avg_temperature"),
            (func.sum(models.HourlySummary.avg_humidity * models.HourlySummary.reading_count) / func.nullif(func.sum(models.HourlySummary.reading_count), 0)).label("avg_humidity"),
            (func.sum(models.HourlySummary.avg_pressure * models.HourlySummary.reading_count) / func.nullif(func.sum(models.HourlySummary.reading_count), 0)).label("avg_pressure"),
            func.coalesce(func.sum(models.HourlySummary.motion_count), 0).label("motion_count"),
            func.min(models.HourlySummary.min_temperature).label("min_temperature"),
            func.max(models.HourlySummary.max_temperature).label("max_temperature"),
            func.sum(models.HourlySummary.reading_count).label("reading_count")
        )
        .where(models.HourlySummary.node_id == node_id)
        .group_by(summary_date)
        .order_by(summary_date.desc())
    )
    return result.mappings().all()
