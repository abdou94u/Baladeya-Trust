"""Vue GraphQL asynchrone : nécessaire pour que les DataLoaders fonctionnent
(le view synchrone de Strawberry appelle `execute_sync` et n'attend pas les
résolveurs asynchrones).

Le serveur de démonstration est donc lancé en ASGI :
    python -m uvicorn config.asgi:application --port 8000
"""
from strawberry.django.views import AsyncGraphQLView

from .loaders import Loaders
from .schema import schema


class BaladiyaGraphQLView(AsyncGraphQLView):
    schema = schema
    graphql_ide = "graphiql"

    async def get_context(self, request, response):
        return {"request": request, "response": response, "loaders": Loaders()}
