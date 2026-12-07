from django.urls import include, path
from django.views.generic import RedirectView, TemplateView

from core.assets import dashboard_asset
from graphql_api.schema import schema
from graphql_api.views import BaladiyaGraphQLView

urlpatterns = [
    path("", RedirectView.as_view(url="/dashboard/", permanent=False)),
    path("dashboard/", TemplateView.as_view(template_name="dashboard/index.html")),
    path("app/", TemplateView.as_view(template_name="dashboard/index.html")),
    path("assets/<str:filename>", dashboard_asset, name="dashboard-asset"),
    path("api/", include("core.urls")),
    path("graphql/", BaladiyaGraphQLView.as_view(schema=schema)),
]
