from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select, func
from starlette.exceptions import HTTPException as StarletteHTTPException

import models
from database import Base, engine
from auth import is_demo_token, DEMO_COOKIE_NAME
from deps import CurrentUserDep, SessionDep
from mqtt_listener import start_mqtt_listener, stop_mqtt_listener
from routers import diagnostics, nodes, pages, readings, species, users
from templating import templates
from schemas import AlertCreate, AlertResponse, AlertUpdate, DailySummaryResponse, HourlySummaryResponse


@asynccontextmanager
async def lifespan(app: FastAPI):
    # the mqtt listener runs in its own thread so the api can keep serving requests
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    start_mqtt_listener()
    yield
    stop_mqtt_listener()


app = FastAPI(lifespan=lifespan)

app.mount("/static", StaticFiles(directory="static"), name="static")


@app.middleware("http")
async def demo_mode_middleware(request: Request, call_next):
    request.state.demo_mode = is_demo_token(request.cookies.get(DEMO_COOKIE_NAME))
    response = await call_next(request)
    if request.method == "GET" and not request.url.path.startswith(("/api", "/static", "/docs", "/openapi")):
        response.headers["Cache-Control"] = "no-store"
    return response


app.include_router(pages.router)
app.include_router(nodes.router)
app.include_router(readings.router)
app.include_router(diagnostics.router)
app.include_router(species.router)
app.include_router(users.router)


@app.exception_handler(StarletteHTTPException)
def general_http_exception_handler(request: Request, exception: StarletteHTTPException):
    message = exception.detail if exception.detail else "An error occurred. Please check your request and try again"
    if request.url.path.startswith("/api"):
        return JSONResponse(status_code=exception.status_code, content={"detail": message})
    return templates.TemplateResponse(
        request,
        "error.html",
        {"status_code": exception.status_code, "title": exception.status_code, "message": message},
        status_code=exception.status_code,
    )


@app.exception_handler(RequestValidationError)
def validation_exception_handler(request: Request, exception: RequestValidationError):
    if request.url.path.startswith("/api"):
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content={"detail": exception.errors()},
        )
    return templates.TemplateResponse(
        request,
        "error.html",
        {
            "status_code": status.HTTP_422_UNPROCESSABLE_CONTENT,
            "title": status.HTTP_422_UNPROCESSABLE_CONTENT,
            "message": "Invalid request. Please check your input and try again",
        },
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
    )

@app.get("/api/nodes/{node_id}/summaries/hourly", response_model=list[HourlySummaryResponse])
async def get_hourly_summaries(node_id: int, db: SessionDep):
    result = await db.execute(select(models.Node).where(models.Node.node_id == node_id))
    node = result.scalars().first()
    if not node:
        raise HTTPException(status_code=404, detail="Node not found")
    result = await db.execute(select(models.HourlyWeatherSummary).where(models.HourlyWeatherSummary.node_id == node_id).order_by(models.HourlyWeatherSummary.hour_start.desc()))
    return result.scalars().all()

@app.get("/api/nodes/{node_id}/summaries/daily", response_model=list[DailySummaryResponse])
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

@app.get("/api/alerts", response_model=list[AlertResponse])
async def get_alerts(current_user: CurrentUserDep, db: SessionDep):
    result = await db.execute(select(models.Alert))
    return result.scalars().all()

@app.get("/api/alert/{alert_id}", response_model=AlertResponse)
async def get_alert(alert_id: int,current_user: CurrentUserDep,db: SessionDep):
    result = await db.execute(select(models.Alert).where(models.Alert.alert_id == alert_id))
    alert = result.scalars().first()
    if not alert:
        raise HTTPException(status_code=404,detail="Alert not found")
    if alert.user_id != current_user.user_id:
        raise HTTPException(status_code=403,detail="Not allowed to view this alert")
    return alert

@app.post(
    "/api/alert",response_model=AlertResponse,status_code=status.HTTP_201_CREATED)
async def create_alert(alert: AlertCreate,current_user: CurrentUserDep,db: SessionDep):
    result = await db.execute(select(models.Node).where(models.Node.node_id == alert.node_id))
    if not result.scalars().first():
        raise HTTPException(status_code=404,detail="Node not found")
    new_alert = models.Alert(
        user_id=current_user.user_id,
        node_id=alert.node_id,
        measurement_type=alert.measurement_type,
        comparison_operator=alert.comparison_operator,
        threshold_value=alert.threshold_value,
        enabled=alert.enabled
    )
    db.add(new_alert)
    await db.commit()
    await db.refresh(new_alert)
    return new_alert

@app.patch("/api/alert/{alert_id}", response_model=AlertResponse)
async def update_alert(alert_id: int,alert: AlertUpdate,current_user: CurrentUserDep,db: SessionDep):
    result = await db.execute(select(models.Alert).where(models.Alert.alert_id == alert_id))
    existing_alert = result.scalars().first()
    if not existing_alert:
        raise HTTPException(status_code=404,detail="Alert not found")
    if existing_alert.user_id != current_user.user_id:
        raise HTTPException(status_code=403,detail="Not allowed to modify this alert")
    update_data = alert.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(existing_alert, field, value)
    await db.commit()
    await db.refresh(existing_alert)
    return existing_alert

@app.delete("/api/alert/{alert_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_alert(alert_id: int, current_user: CurrentUserDep, db: SessionDep):
    result = await db.execute(select(models.Alert).where(models.Alert.alert_id == alert_id))
    alert = result.scalars().first()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    if alert.user_id != current_user.user_id:
        raise HTTPException(status_code=403, detail="Not allowed to modify this alert")
    await db.delete(alert)
    await db.commit()
