"""Sert les assets de l'application (JS/CSS) sans dépendre de staticfiles.

`uvicorn config.asgi:application` ne sert pas `/static/` par défaut ; ces deux
petites vues gardent donc l'application autonome, même sans WhiteNoise.
"""
from pathlib import Path

from django.conf import settings
from django.http import Http404, HttpResponse

ASSETS = {
    "app.js": "application/javascript; charset=utf-8",
    "app.css": "text/css; charset=utf-8",
}


def dashboard_asset(request, filename):
    content_type = ASSETS.get(filename)
    if content_type is None:
        raise Http404("Asset inconnu.")
    path = Path(settings.BASE_DIR) / "templates" / "dashboard" / filename
    if not path.exists():
        raise Http404("Asset absent.")
    response = HttpResponse(path.read_text(encoding="utf-8"), content_type=content_type)
    response["Cache-Control"] = "no-store"
    return response
