from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from database import Base, engine
from auth import is_demo_token, DEMO_COOKIE_NAME
from mqtt_listener import start_mqtt_listener, stop_mqtt_listener
from node_watchdog import start_node_watchdog, stop_node_watchdog
from hourly_summary import start_summary_scheduler, stop_summary_scheduler
from routers import (
    alerts,
    diagnostics,
    nodes,
    pages,
    readings,
    species,
    summaries,
    users,
)
from templating import templates


@asynccontextmanager
async def lifespan(app: FastAPI):
    # the mqtt listener runs in its own thread so the api can keep serving requests
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    start_mqtt_listener()
    start_node_watchdog()
    start_summary_scheduler()
    yield
    stop_mqtt_listener()
    await stop_node_watchdog()
    await stop_summary_scheduler()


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
app.include_router(summaries.router)
app.include_router(alerts.router)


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

