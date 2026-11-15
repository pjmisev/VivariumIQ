import hmac
import os

from fastapi import APIRouter, HTTPException, Request, status
from fastapi.responses import RedirectResponse

from auth import create_demo_token, DEMO_COOKIE_NAME, DEMO_TOKEN_EXPIRE_HOURS
from species_presets import SPECIES_PRESETS, get_preset_groups
from templating import templates

router = APIRouter()


@router.get("/demo", include_in_schema=False, name="demo")
def demo(request: Request, key: str | None = None):
    expected = os.getenv("DEMO_MODE_KEY", "").strip()
    if not expected or not key or not hmac.compare_digest(key, expected):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    response = RedirectResponse("/app", status_code=303)
    response.set_cookie(
        DEMO_COOKIE_NAME,
        create_demo_token(),
        max_age=DEMO_TOKEN_EXPIRE_HOURS * 3600,
        httponly=True,
        samesite="lax",
        secure=(request.url.scheme == "https"),
        path="/",
    )
    return response


@router.get("/demo/exit", include_in_schema=False, name="demo_exit")
def demo_exit():
    response = RedirectResponse("/", status_code=303)
    response.delete_cookie(DEMO_COOKIE_NAME, path="/")
    return response


@router.get("/", include_in_schema=False, name="home")
def home(request: Request):
    return templates.TemplateResponse(request, "landing.html", {"title": "Enclosure intelligence"})


@router.get("/login", include_in_schema=False, name="login")
def login_page(request: Request):
    return templates.TemplateResponse(request, "login.html", {"title": "Welcome back"})


@router.get("/register", include_in_schema=False, name="register")
def register_page(request: Request):
    return templates.TemplateResponse(request, "register.html", {"title": "Create your account"})


@router.get("/app", include_in_schema=False, name="dashboard")
def dashboard_page(request: Request):
    return templates.TemplateResponse(
        request,
        "dashboard.html",
        {"title": "Overview", "page": "dashboard", "active": "dashboard"},
    )


@router.get("/app/nodes", include_in_schema=False, name="nodes")
def nodes_page(request: Request):
    return templates.TemplateResponse(
        request,
        "nodes.html",
        {
            "title": "Enclosures",
            "page": "nodes",
            "active": "nodes",
            "presets": SPECIES_PRESETS,
            "preset_groups": get_preset_groups(),
        },
    )


@router.get("/app/nodes/{node_id}", include_in_schema=False, name="node_detail")
def node_detail_page(request: Request, node_id: int):
    return templates.TemplateResponse(
        request,
        "node_detail.html",
        {
            "title": "Enclosure",
            "page": "node-detail",
            "active": "nodes",
            "node_id": node_id,
            "presets": SPECIES_PRESETS,
            "preset_groups": get_preset_groups(),
        },
    )


@router.get("/app/alerts", include_in_schema=False, name="alerts")
def alerts_page(request: Request):
    return templates.TemplateResponse(
        request,
        "alerts.html",
        {"title": "Alerts", "page": "alerts", "active": "alerts"},
    )


@router.get("/app/profile", include_in_schema=False, name="profile")
def profile_page(request: Request):
    return templates.TemplateResponse(
        request,
        "profile.html",
        {"title": "Profile", "page": "profile", "active": "profile"},
    )


@router.get("/health", include_in_schema=False)
def health():
    return {"status": "ok"}
