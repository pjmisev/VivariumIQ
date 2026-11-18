import asyncio
from datetime import datetime, timedelta, timezone
from sqlalchemy import func, select
from database import SessionLocal
from models import WeatherReading, HourlyWeatherSummary

async def calculate_hourly_summary():
    now = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    previous_hour = now - timedelta(hours=1)

    async with SessionLocal() as db:
        result = await db.execute(
            select(
                WeatherReading.node_id,
                func.avg(WeatherReading.temperature),
                func.avg(WeatherReading.humidity),
                func.avg(WeatherReading.pressure),
                func.coalesce(func.sum(WeatherReading.motion_detected), 0),
                func.min(WeatherReading.temperature),
                func.max(WeatherReading.temperature),
                func.count(WeatherReading.reading_id),
            )
            .where(
                WeatherReading.recorded_at >= previous_hour,
                WeatherReading.recorded_at < now,
            )
            .group_by(WeatherReading.node_id)
        )
        results = result.all()

        for row in results:
            existing = (
                await db.execute(
                    select(HourlyWeatherSummary).where(
                        HourlyWeatherSummary.node_id == row[0],
                        HourlyWeatherSummary.hour_start == previous_hour.replace(tzinfo=None),
                    )
                )
            ).scalars().first()
            if existing is None:
                existing = HourlyWeatherSummary(
                    node_id=row[0],
                    hour_start=previous_hour.replace(tzinfo=None),
                )
                db.add(existing)
            existing.avg_temperature = row[1]
            existing.avg_humidity = row[2]
            existing.avg_pressure = row[3]
            existing.motion_count = row[4]
            existing.min_temperature = row[5]
            existing.max_temperature = row[6]
            existing.reading_count = row[7]
        await db.commit()
    print(f"Processed {len(results)} hourly summaries.")

if __name__ == "__main__":
    asyncio.run(calculate_hourly_summary())
