"""Public privacy policy and terms pages (required by the app stores)."""
from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import HTMLResponse

router = APIRouter(prefix="/legal", tags=["legal"])
PAGES = Path(__file__).resolve().parent.parent / "legal_pages"


def render(name: str, values: dict[str, str] | None = None) -> HTMLResponse:
    """A page of legal_pages/ with the shared style; ``values`` are trusted fixed strings."""
    style = (PAGES / "style.css").read_text(encoding="utf-8")
    html = (PAGES / f"{name}.html").read_text(encoding="utf-8")
    for key, value in (values or {}).items():
        html = html.replace(key, value)
    return HTMLResponse(html.replace("/*STYLE*/", style))


@router.get("/privacy", response_class=HTMLResponse)
def privacy():
    return render("privacy")


@router.get("/terms", response_class=HTMLResponse)
def terms():
    return render("terms")
