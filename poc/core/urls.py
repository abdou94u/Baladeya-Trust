from django.urls import include, path
from rest_framework.routers import DefaultRouter

from realtime.views import events as events_view

from . import views
from .auth import RoleTokenView, SafeTokenRefreshView

router = DefaultRouter()
router.register("municipalities", views.MunicipalityViewSet, basename="municipality")
router.register("projects", views.ProjectViewSet, basename="project")
router.register("anomalies", views.AnomalyViewSet, basename="anomaly")
router.register("readings", views.ReadingViewSet, basename="reading")

urlpatterns = [
    # Chemins explicites AVANT le routeur : `projects/estimate/` ne doit pas
    # être interprété comme le code d'un projet.
    path("projects/estimate/", views.EstimateView.as_view(), name="project-estimate"),
    path("projects/create/", views.ProjectCreateView.as_view(), name="project-create"),
    path(
        "projects/<str:code>/detail/",
        views.ProjectDetailView.as_view(),
        name="project-detail",
    ),
    path(
        "projects/<str:code>/telemetry/",
        views.ProjectTelemetryView.as_view(),
        name="project-telemetry",
    ),
    path(
        "projects/<str:code>/status/",
        views.ProjectStatusView.as_view(),
        name="project-status",
    ),
    path(
        "projects/<str:code>/approve/",
        views.ProjectApproveView.as_view(),
        name="project-approve",
    ),
    path(
        "municipalities/<str:code>/budget/",
        views.MunicipalityBudgetView.as_view(),
        name="municipality-budget",
    ),
    path("", include(router.urls)),
    # authentification
    path("auth/token/", RoleTokenView.as_view(), name="token"),
    path("auth/refresh/", SafeTokenRefreshView.as_view(), name="token-refresh"),
    path("auth/register/", views.RegisterView.as_view(), name="register"),
    path("auth/me/", views.MeView.as_view(), name="me"),
    # métier
    path("votes/", views.VoteView.as_view(), name="vote"),
    path("agent/run/", views.AgentRunView.as_view(), name="agent-run"),
    path("agent/runs/", views.AgentRunsListView.as_view(), name="agent-runs"),
    path(
        "agent/runs/<str:thread_id>/",
        views.AgentRunDetailView.as_view(),
        name="agent-run-detail",
    ),
    path("ledger/", views.LedgerView.as_view(), name="ledger"),
    path("ledger/verify/", views.LedgerVerifyView.as_view(), name="ledger-verify"),
    path(
        "blockchain/status/",
        views.BlockchainStatusView.as_view(),
        name="blockchain-status",
    ),
    path(
        "blockchain/receipt/",
        views.BlockchainReceiptView.as_view(),
        name="blockchain-receipt",
    ),
    path("events/", events_view, name="events"),
    path("ml/report/", views.MLReportView.as_view(), name="ml-report"),
    path("health/", views.health, name="health"),
    path("summary/", views.summary, name="summary"),
    path("stats/", views.stats, name="stats"),
    path("activity/", views.activity, name="activity"),
]
