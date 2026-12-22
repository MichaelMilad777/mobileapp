"""Public privacy policy and terms pages (required by the app stores)."""
from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import HTMLResponse

router = APIRouter(prefix="/legal", tags=["legal"])
PAGES = Path(__file__).resolve().parent.parent / "legal_pages"


def _page(name: str) -> HTMLResponse:
    style = (PAGES / "style.css").read_text(encoding="utf-8")
    html = (PAGES / f"{name}.html").read_text(encoding="utf-8")
    return HTMLResponse(html.replace("/*STYLE*/", style))


@router.get("/privacy", response_class=HTMLResponse)
def privacy():
    return _page("privacy")


@router.get("/terms", response_class=HTMLResponse)
def terms():
    return _page("terms")
