"""Point d'entrée ASGI : GraphQL + DataLoader + SSE nécessitent un serveur async.

Démarrage :
    python -m uvicorn config.asgi:application --host 127.0.0.1 --port 8000
"""
import os

from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

application = get_asgi_application()
