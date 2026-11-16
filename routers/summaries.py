from fastapi import APIRouter, HTTPException
from sqlalchemy import func, select

import models
from deps import SessionDep
from schemas import DailySummaryResponse, HourlySummaryResponse

router = APIRouter()


@router.get("/api/nodes/{node_id}/summaries/hourly", response_model=list[HourlySummaryResponse])
async def get_hourly_summaries(node_id: int, db: SessionDep):
    result = await db.execute(select(models.Node).where(models.Node.node_id == node_id))
    node = result.scalars().first()
    if not node:
        raise HTTPException(status_code=404, detail="Node not found")
    result = await db.execute(select(models.HourlyWeatherSummary).where(models.HourlyWeatherSummary.node_id == node_id).order_by(models.HourlyWeatherSummary.hour_start.desc()))
    return result.scalars().all()


@router.get("/api/nodes/{node_id}/summaries/daily", response_model=list[DailySummaryResponse])
async def get_daily_summaries(node_id: int, db: SessionDep):
    result = await db.execute(select(models.Node).where(models.Node.node_id == node_id))
    node = result.scalars().first()
    if not node:
        raise HTTPException(status_code=404, detail="Node not found")
    summary_date = func.date(models.HourlyWeatherSummary.hour_start)
    result = await db.execute(
        select(
            summary_date.label("date"),
            (func.sum(models.HourlyWeatherSummary.avg_temperature * models.HourlyWeatherSummary.reading_count) / func.nullif(func.sum(models.HourlyWeatherSummary.reading_count), 0)).label("avg_temperature"),
            (func.sum(models.HourlyWeatherSummary.avg_humidity * models.HourlyWeatherSummary.reading_count) / func.nullif(func.sum(models.HourlyWeatherSummary.reading_count), 0)).label("avg_humidity"),
            (func.sum(models.HourlyWeatherSummary.avg_pressure * models.HourlyWeatherSummary.reading_count) / func.nullif(func.sum(models.HourlyWeatherSummary.reading_count), 0)).label("avg_pressure"),
            func.coalesce(func.sum(models.HourlyWeatherSummary.motion_count), 0).label("motion_count"),
            func.min(models.HourlyWeatherSummary.min_temperature).label("min_temperature"),
            func.max(models.HourlyWeatherSummary.max_temperature).label("max_temperature"),
            func.sum(models.HourlyWeatherSummary.reading_count).label("reading_count")
        )
        .where(models.HourlyWeatherSummary.node_id == node_id)
        .group_by(summary_date)
        .order_by(summary_date.desc())
    )
    return result.mappings().all()
