import uuid

from django.contrib.auth.models import User
from django.db import IntegrityError, transaction
from django.db.models import Count, Sum
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import api_view
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from . import estimates, llm, ml, services
from .agent import run_agent
from .auth import HasRole, citizen_of, role_of
from .models import (
    AgentRun,
    Anomaly,
    Citizen,
    Contribution,
    LedgerEntry,
    Municipality,
    Project,
    Reading,
)
from .serializers import (
    AgentRunInputSerializer,
    AnomalySerializer,
    EstimateInputSerializer,
    LedgerEntrySerializer,
    MunicipalitySerializer,
    ProjectCreateSerializer,
    ProjectSerializer,
    ReadingSerializer,
    RegisterSerializer,
    StatusInputSerializer,
    TelemetryInputSerializer,
    VoteInputSerializer,
)


# ------------------------------------------------------------------ lecture publique
class MunicipalityViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Municipality.objects.all()
    serializer_class = MunicipalitySerializer
    lookup_field = "code"


class ProjectViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Project.objects.select_related("municipality").all()
    serializer_class = ProjectSerializer
    lookup_field = "code"

    def get_queryset(self):
        qs = super().get_queryset()
        qs = qs.annotate(
            contributors=Count("contributions", distinct=True),
            contributed_tnd=Sum("contributions__amount_tnd"),
        )
        municipality = self.request.query_params.get("municipality")
        category = self.request.query_params.get("category")
        project_status = self.request.query_params.get("status")
        if municipality:
            qs = qs.filter(municipality__code=municipality)
        if category:
            qs = qs.filter(category=category)
        if project_status:
            qs = qs.filter(status=project_status)
        return qs


class ReadingViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Reading.objects.all()
    serializer_class = ReadingSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        project = self.request.query_params.get("project")
        return qs.filter(project__code=project) if project else qs


class AnomalyViewSet(viewsets.ReadOnlyModelViewSet):
    """Réservé aux auditeurs : la transparence est publique, l'audit ne l'est pas."""

    queryset = Anomaly.objects.select_related("project").all()
    serializer_class = AnomalySerializer
    permission_classes = [HasRole]
    allowed_roles = ("AUDITOR", "ADMIN")

    def get_queryset(self):
        qs = super().get_queryset()
        severity = self.request.query_params.get("severity")
        return qs.filter(severity=severity) if severity else qs


# ------------------------------------------------------------------------- identité
class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        citizen = citizen_of(request.user)
        return Response(
            {
                "username": request.user.get_username(),
                "role": role_of(request.user),
                "citizen": (
                    {
                        "id": citizen.id,
                        "username": citizen.username,
                        "municipality": citizen.municipality.code,
                    }
                    if citizen
                    else None
                ),
            }
        )


# ---------------------------------------------------------------------------- vote
class VoteView(APIView):
    """POST /api/votes/ — un citoyen authentifié, un vote, un nullifier.

    L'identité vient du jeton JWT : le corps ne peut pas désigner quelqu'un d'autre.
    """

    permission_classes = [HasRole]
    allowed_roles = ("CITIZEN", "ADMIN")

    def post(self, request):
        data = VoteInputSerializer(data=request.data)
        data.is_valid(raise_exception=True)

        project = get_object_or_404(Project, code=data.validated_data["project_code"])
        requested = (data.validated_data.get("citizen_username") or "").strip()
        citizen = citizen_of(request.user)

        # Un administrateur peut voter pour un citoyen (démonstration, support).
        if role_of(request.user) == "ADMIN" and requested:
            citizen = get_object_or_404(Citizen, username=requested)

        if citizen is None:
            return Response(
                {"error": "Aucun profil citoyen n'est lié à ce compte."},
                status=status.HTTP_403_FORBIDDEN,
            )
        if requested and requested != citizen.username:
            return Response(
                {"error": "Un citoyen ne peut voter qu'en son propre nom."},
                status=status.HTTP_403_FORBIDDEN,
            )
        if citizen.municipality_id != project.municipality_id:
            return Response(
                {"error": "Ce citoyen n'habite pas cette municipalité."},
                status=status.HTTP_403_FORBIDDEN,
            )

        amount = data.validated_data["amount_tnd"]
        nullifier = services.make_nullifier(citizen.secret, project.id)
        try:
            with transaction.atomic():
                Contribution.objects.create(
                    project=project, citizen=citizen, amount_tnd=amount, nullifier=nullifier
                )
        except IntegrityError:
            return Response(
                {"error": "Vote déjà enregistré (nullifier consommé).", "nullifier": nullifier},
                status=status.HTTP_409_CONFLICT,
            )

        amounts = [float(c.amount_tnd) for c in project.contributions.all()]
        envelope = services.envelope_for(project)
        services.emit_event(
            project.municipality.code,
            "vote",
            {
                "project": project.code,
                "voter": citizen.username,
                "amount_tnd": amount,
                "contributors": len(amounts),
                "matching_tnd": services.qf_matching(amounts, envelope),
            },
        )
        return Response(
            {
                "status": "accepted",
                "voter": citizen.username,
                "role": role_of(request.user),
                "nullifier": nullifier,
                "contributors": len(amounts),
                "contributed_tnd": round(sum(amounts), 2),
                "matching_tnd": services.qf_matching(amounts, envelope),
                "matching_raw_tnd": services.qf_matching_raw(amounts),
                "envelope_tnd": envelope,
            },
            status=status.HTTP_201_CREATED,
        )


# --------------------------------------------------------------------------- agent
class AgentRunView(APIView):
    """POST /api/agent/run/ — auditeur ou agent automatique uniquement."""

    permission_classes = [HasRole]
    allowed_roles = ("AUDITOR", "ADMIN", "AGENT")

    def post(self, request):
        data = AgentRunInputSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        result = run_agent(data.validated_data["text"], data.validated_data["project_code"])
        result["triggered_by"] = request.user.get_username()
        result["role"] = role_of(request.user)
        project = Project.objects.select_related("municipality").filter(
            code=data.validated_data["project_code"]
        ).first()
        if project:
            services.emit_event(
                project.municipality.code,
                "agent",
                {
                    "thread_id": result["thread_id"],
                    "project": project.code,
                    "policy_ok": result.get("policy_ok"),
                    "recommendation": result.get("recommendation"),
                },
            )
        return Response(result, status=status.HTTP_200_OK)


class AgentRunDetailView(APIView):
    """GET /api/agent/runs/<thread_id>/ — trace complète pour le dashboard."""

    def get(self, request, thread_id):
        run = (
            AgentRun.objects.filter(thread_id=thread_id)
            .order_by("-created_at")
            .first()
        )
        if run is None:
            return Response(
                {"error": "Exécution inconnue.", "thread_id": thread_id},
                status=status.HTTP_404_NOT_FOUND,
            )
        return Response(
            {
                "thread_id": run.thread_id,
                "trigger": run.trigger,
                "project_code": run.project_code,
                "steps": run.steps,
                "recommendation": run.recommendation,
                "confidence": run.confidence,
                "created_at": run.created_at,
            }
        )


# ------------------------------------------------------------------------- registre
class LedgerView(APIView):
    def get(self, request):
        entries = LedgerEntry.objects.all()
        return Response(
            {
                "count": entries.count(),
                "entries": LedgerEntrySerializer(entries, many=True).data,
                "chain": services.verify_chain(),
            }
        )


class LedgerVerifyView(APIView):
    """GET /api/ledger/verify/?tx_hash=0x... — vérificateur du dashboard."""

    def get(self, request):
        tx_hash = request.query_params.get("tx_hash", "").strip()
        chain = services.verify_chain()
        entry = LedgerEntry.objects.filter(tx_hash=tx_hash).first() if tx_hash else None
        if entry is None:
            return Response(
                {"found": False, "tx_hash": tx_hash, "chain": chain},
                status=status.HTTP_404_NOT_FOUND,
            )
        return Response(
            {
                "found": True,
                "tx_hash": entry.tx_hash,
                "entry": LedgerEntrySerializer(entry).data,
                "chain": chain,
                "verified": bool(chain.get("valid")),
            }
        )


# ------------------------------------------- application interactive (écritures)
class ProjectCreateView(APIView):
    """POST /api/projects/create/ — déposer une proposition.

    Un citoyen ne peut déposer que dans sa propre municipalité ; un
    administrateur ou un auditeur choisit la municipalité.
    """

    permission_classes = [HasRole]
    allowed_roles = ("CITIZEN", "AUDITOR", "ADMIN")

    def post(self, request):
        data = ProjectCreateSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        values = data.validated_data
        role = role_of(request.user)
        citizen = citizen_of(request.user)

        if role == "CITIZEN":
            if citizen is None:
                return Response(
                    {"error": "Aucun profil citoyen n'est lié à ce compte."},
                    status=status.HTTP_403_FORBIDDEN,
                )
            if citizen.municipality.code != values["municipality"]:
                return Response(
                    {"error": "Vous ne pouvez déposer que dans votre municipalité."},
                    status=status.HTTP_403_FORBIDDEN,
                )

        project = services.create_proposal_from_intent(
            {
                "municipality": values["municipality"],
                "category": values["category"],
                "text": values["title_darja"],
                "title_fr": values.get("title_fr", ""),
                "cost_estimate": values["estimated_cost_tnd"],
            },
            author=request.user,
        )
        services.emit_event(
            project.municipality.code,
            "proposal",
            {
                "project": project.code,
                "title": project.title_fr or project.title_darja,
                "category": project.category,
                "cost_tnd": float(project.estimated_cost_tnd),
                "author": request.user.get_username(),
            },
        )
        return Response(
            {"project": ProjectSerializer(project).data, "status": "proposed"},
            status=status.HTTP_201_CREATED,
        )


class ProjectDetailView(APIView):
    """GET /api/projects/<code>/detail/ — tout ce qu'affiche la fiche projet."""

    def get(self, request, code):
        project = (
            Project.objects.select_related("municipality").filter(code=code).first()
        )
        if project is None:
            return Response(
                {"error": "Projet inconnu.", "code": code},
                status=status.HTTP_404_NOT_FOUND,
            )

        role = role_of(request.user)
        privileged = role in ("AUDITOR", "ADMIN", "AGENT")
        contributions = list(
            project.contributions.select_related("citizen").order_by("-created_at")
        )
        amounts = [float(row.amount_tnd) for row in contributions]
        envelope = services.envelope_for(project)
        anomalies = list(project.anomalies.all())
        readings = list(project.readings.order_by("timestamp"))
        runs = list(AgentRun.objects.filter(project_code=project.code)[:20])
        ledger = list(
            LedgerEntry.objects.filter(payload__project=project.code).order_by("-index")[:50]
        )

        citizen = citizen_of(request.user)
        my_vote = None
        if citizen is not None:
            row = next((c for c in contributions if c.citizen_id == citizen.id), None)
            if row is not None:
                my_vote = {
                    "amount_tnd": float(row.amount_tnd),
                    "created_at": row.created_at,
                    "nullifier": row.nullifier,
                }

        severity_rank = {"CRITICAL": 3, "MEDIUM": 2, "LOW": 1}
        worst = max(
            (row.severity for row in anomalies),
            key=lambda value: severity_rank.get(value, 0),
            default=None,
        )

        progress = next(
            (
                row.value
                for row in reversed(readings)
                if row.metric_type == Reading.Metric.PROGRESS
            ),
            0.0,
        )

        return Response(
            {
                "project": ProjectSerializer(project).data,
                "stats": {
                    "contributors": len(contributions),
                    "contributed_tnd": round(sum(amounts), 2),
                    "matching_tnd": services.qf_matching(amounts, envelope),
                    "matching_raw_tnd": services.qf_matching_raw(amounts),
                    "envelope_tnd": envelope,
                    "progress_pct": round(float(progress), 2),
                    "lag_pct": services.lag_pct(project),
                    "anomaly_count": len(anomalies),
                    "worst_severity": worst,
                },
                "contributions": [
                    {
                        "citizen": row.citizen.username,
                        "amount_tnd": float(row.amount_tnd),
                        "nullifier": row.nullifier,
                        "created_at": row.created_at,
                    }
                    for row in contributions[:300]
                ],
                "readings": [
                    {
                        "timestamp": row.timestamp,
                        "metric_type": row.metric_type,
                        "value": row.value,
                        "photo_hash": row.photo_hash,
                    }
                    for row in readings[-400:]
                ],
                "anomalies": (
                    AnomalySerializer(anomalies, many=True).data if privileged else []
                ),
                "agent_runs": [
                    {
                        "thread_id": run.thread_id,
                        "trigger": run.trigger,
                        "recommendation": run.recommendation,
                        "confidence": run.confidence,
                        "created_at": run.created_at,
                    }
                    for run in runs
                ],
                "ledger": LedgerEntrySerializer(ledger, many=True).data,
                "my_vote": my_vote,
                "can": {
                    "vote": role in ("CITIZEN", "ADMIN"),
                    "telemetry": role in ("ADMIN", "AUDITOR", "AGENT"),
                    "status": role == "ADMIN",
                    "agent": role in ("AUDITOR", "ADMIN", "AGENT"),
                    "audit": role in ("AUDITOR", "ADMIN"),
                },
            }
        )


class ProjectTelemetryView(APIView):
    """POST /api/projects/<code>/telemetry/ — relevé manuel + détection."""

    permission_classes = [HasRole]
    allowed_roles = ("ADMIN", "AUDITOR", "AGENT")

    def post(self, request, code):
        project = (
            Project.objects.select_related("municipality").filter(code=code).first()
        )
        if project is None:
            return Response(
                {"error": "Projet inconnu.", "code": code},
                status=status.HTTP_404_NOT_FOUND,
            )

        data = TelemetryInputSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        values = data.validated_data

        reading = Reading.objects.create(
            project=project,
            timestamp=timezone.now(),
            metric_type=values["metric_type"],
            value=values["value"],
            photo_hash=values.get("photo_hash", ""),
        )
        if values["metric_type"] == Reading.Metric.SPEND:
            project.disbursed_pct = values["value"]
            project.save(update_fields=["disbursed_pct"])

        detection = services.detect_and_record(project)
        project.refresh_from_db()
        services.emit_event(
            project.municipality.code,
            "telemetry",
            {
                "project": project.code,
                "metric_type": reading.metric_type,
                "value": reading.value,
                "is_anomaly": detection.get("is_anomaly", False),
                "severity": detection.get("severity"),
            },
        )
        return Response(
            {
                "status": "recorded",
                "reading": ReadingSerializer(reading).data,
                "detection": detection,
                "project": ProjectSerializer(project).data,
            },
            status=status.HTTP_201_CREATED,
        )


class ProjectStatusView(APIView):
    """POST /api/projects/<code>/status/ — changement de statut (ADMIN)."""

    permission_classes = [HasRole]
    allowed_roles = ("ADMIN",)

    def post(self, request, code):
        project = (
            Project.objects.select_related("municipality").filter(code=code).first()
        )
        if project is None:
            return Response(
                {"error": "Projet inconnu.", "code": code},
                status=status.HTTP_404_NOT_FOUND,
            )
        data = StatusInputSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        previous = project.status
        project.status = data.validated_data["status"]
        project.save(update_fields=["status"])
        services.emit_event(
            project.municipality.code,
            "status",
            {"project": project.code, "from": previous, "to": project.status},
        )
        return Response(
            {"project": ProjectSerializer(project).data, "previous": previous}
        )


class ProjectApproveView(APIView):
    """POST /api/projects/<code>/approve/ — validation humaine (ADMIN).

    L'agent ne paie que si un administrateur déclenche explicitement le
    règlement : c'est le point de contrôle humain avant l'ancrage.
    """

    permission_classes = [HasRole]
    allowed_roles = ("ADMIN",)

    def post(self, request, code):
        project = (
            Project.objects.select_related("municipality").filter(code=code).first()
        )
        if project is None:
            return Response(
                {"error": "Projet inconnu.", "code": code},
                status=status.HTTP_404_NOT_FOUND,
            )
        result = run_agent("", project.code, trigger="HUMAN_APPROVAL")
        result["approved_by"] = request.user.get_username()
        services.emit_event(
            project.municipality.code,
            "approval",
            {
                "project": project.code,
                "approved_by": request.user.get_username(),
                "policy_ok": result.get("policy_ok"),
                "tx_hash": result.get("ledger", {}).get("tx_hash", ""),
            },
        )
        return Response(result)


class BlockchainStatusView(APIView):
    """GET /api/blockchain/status/ — nœud, contrat, chaîne, bloc courant."""

    def get(self, request):
        return Response(services.blockchain_status())


class BlockchainReceiptView(APIView):
    """GET /api/blockchain/receipt/?tx_hash=0x… — reçu réel, jamais simulé."""

    def get(self, request):
        tx_hash = request.query_params.get("tx_hash", "").strip()
        if not tx_hash:
            return Response(
                {"error": "Paramètre tx_hash requis."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(services.transaction_receipt(tx_hash))


class AgentRunsListView(APIView):
    """GET /api/agent/runs/ — dernières exécutions de l'agent."""

    def get(self, request):
        queryset = AgentRun.objects.all()
        project = request.query_params.get("project")
        if project:
            queryset = queryset.filter(project_code=project)
        try:
            limit = min(max(int(request.query_params.get("limit", 50)), 1), 200)
        except ValueError:
            limit = 50
        rows = list(queryset[:limit])
        return Response(
            {
                "count": queryset.count(),
                "runs": [
                    {
                        "thread_id": run.thread_id,
                        "trigger": run.trigger,
                        "project_code": run.project_code,
                        "recommendation": run.recommendation,
                        "confidence": run.confidence,
                        "created_at": run.created_at,
                    }
                    for run in rows
                ],
            }
        )


class RegisterView(APIView):
    """POST /api/auth/register/ — crée un compte citoyen et renvoie un JWT."""

    permission_classes = [AllowAny]

    def post(self, request):
        data = RegisterSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        values = data.validated_data
        municipality = Municipality.objects.get(code=values["municipality"])

        try:
            with transaction.atomic():
                user = User.objects.create_user(
                    username=values["username"], password=values["password"]
                )
                citizen = Citizen.objects.create(
                    user=user,
                    username=values["username"],
                    municipality=municipality,
                    secret=uuid.uuid4().hex,
                    role=Citizen.Role.CITIZEN,
                )
                services.publish_registry_root()
        except IntegrityError:
            return Response(
                {"error": "Ce nom d'utilisateur est déjà pris."},
                status=status.HTTP_409_CONFLICT,
            )

        refresh = RefreshToken.for_user(user)
        refresh["role"] = citizen.role
        refresh["citizen_id"] = citizen.id
        refresh["municipality"] = municipality.code
        return Response(
            {
                "access": str(refresh.access_token),
                "refresh": str(refresh),
                "role": citizen.role,
                "citizen": {
                    "id": citizen.id,
                    "username": citizen.username,
                    "municipality": municipality.code,
                },
            },
            status=status.HTTP_201_CREATED,
        )


class EstimateView(APIView):
    """GET|POST /api/projects/estimate/ — barème de coût (même règle que le MCP)."""

    def get(self, request):
        return self._answer(request.query_params)

    def post(self, request):
        return self._answer(request.data)

    @staticmethod
    def _answer(payload):
        data = EstimateInputSerializer(data=payload)
        data.is_valid(raise_exception=True)
        values = data.validated_data
        return Response(
            estimates.estimate_works_cost(
                values["category"], values["surface_m2"], values["governorate"]
            )
        )


class MunicipalityBudgetView(APIView):
    """GET /api/municipalities/<code>/budget/ — enveloppe consommée/disponible."""

    def get(self, request, code):
        try:
            return Response(services.municipality_budget(code))
        except Municipality.DoesNotExist:
            return Response(
                {"error": "Municipalité inconnue.", "code": code},
                status=status.HTTP_404_NOT_FOUND,
            )


# ------------------------------------------------------------------- ml et santé
class MLReportView(APIView):
    """GET /api/ml/report/ — précision, rappel, F1 du modèle."""

    permission_classes = [HasRole]
    allowed_roles = ("AUDITOR", "ADMIN")

    def get(self, request):
        return Response(ml.evaluate())


@api_view(["GET"])
def health(request):
    return Response(
        {
            "status": "ok",
            "llm": llm.status(),
            "model": "IsolationForest(n_estimators=200)",
            "roles": ["CITIZEN", "AUDITOR", "ADMIN", "AGENT"],
        }
    )


@api_view(["GET"])
def summary(request):
    """Agrégats par municipalité — utilisé par le dashboard."""
    rows = (
        Municipality.objects.annotate(
            project_count=Count("projects", distinct=True),
            anomaly_count=Count("projects__anomalies", distinct=True),
            contributed=Sum("projects__contributions__amount_tnd"),
        )
        .values(
            "code",
            "name",
            "governorate",
            "annual_budget_tnd",
            "lat",
            "lon",
            "project_count",
            "anomaly_count",
            "contributed",
        )
        .order_by("code")
    )
    return Response(list(rows))


@api_view(["GET"])
def stats(request):
    """Agrégats globaux pour l'écran « Vue d'ensemble » de l'application."""
    projects = list(
        Project.objects.select_related("municipality").prefetch_related("contributions")
    )
    matching_total = 0.0
    for project in projects:
        amounts = [float(row.amount_tnd) for row in project.contributions.all()]
        matching_total += services.qf_matching(amounts, services.envelope_for(project))

    contributed = Contribution.objects.aggregate(total=Sum("amount_tnd"))["total"] or 0
    status_counts = dict(
        Project.objects.values_list("status").annotate(total=Count("id"))
    )
    category_counts = dict(
        Project.objects.values_list("category").annotate(total=Count("id"))
    )

    top = (
        Project.objects.select_related("municipality")
        .annotate(
            contributors=Count("contributions", distinct=True),
            contributed_tnd=Sum("contributions__amount_tnd"),
        )
        .order_by("-contributed_tnd")[:8]
    )
    top_rows = []
    for project in top:
        amounts = [
            float(value) for value in project.contributions.values_list("amount_tnd", flat=True)
        ]
        top_rows.append(
            {
                "code": project.code,
                "title": project.title_fr or project.title_darja,
                "municipality_code": project.municipality.code,
                "category": project.category,
                "status": project.status,
                "estimated_cost_tnd": float(project.estimated_cost_tnd),
                "contributors": project.contributors,
                "contributed_tnd": round(float(project.contributed_tnd or 0), 2),
                "matching_tnd": services.qf_matching(
                    amounts, services.envelope_for(project)
                ),
            }
        )

    return Response(
        {
            "municipalities": Municipality.objects.count(),
            "projects": len(projects),
            "citizens": Citizen.objects.count(),
            "votes": Contribution.objects.count(),
            "readings": Reading.objects.count(),
            "anomalies": Anomaly.objects.count(),
            "ledger_entries": LedgerEntry.objects.count(),
            "contributed_tnd": round(float(contributed), 2),
            "matching_tnd": round(matching_total, 2),
            "status_counts": status_counts,
            "category_counts": category_counts,
            "chain": services.verify_chain(),
            "top_projects": top_rows,
        }
    )


@api_view(["GET"])
def activity(request):
    """Flux d'activité reconstitué depuis la base (derniers votes, relevés, etc.).

    Le SSE ne rejoue pas l'historique : sans cet endpoint, le flux resterait
    vide jusqu'au premier événement. Chaque élément renvoyé correspond à une
    ligne réelle en base, jamais à un événement inventé.
    """
    try:
        limit = max(1, min(100, int(request.query_params.get("limit", 30))))
    except (TypeError, ValueError):
        limit = 30

    events = []

    def add(kind, project_code, municipality, ts, payload, key):
        events.append(
            {
                "type": kind,
                "municipality": municipality,
                "ts": ts,
                "payload": payload,
                "key": key,
            }
        )

    for row in (
        Contribution.objects.select_related("project__municipality")
        .order_by("-created_at")[: limit]
    ):
        add(
            "vote",
            row.project.code,
            row.project.municipality.code,
            row.created_at,
            {
                "project": row.project.code,
                "amount_tnd": float(row.amount_tnd),
                "voter": row.citizen.username,
            },
            f"vote:{row.id}",
        )

    for row in Reading.objects.select_related("project__municipality").order_by("-timestamp")[
        :limit
    ]:
        add(
            "telemetry",
            row.project.code,
            row.project.municipality.code,
            row.timestamp,
            {
                "project": row.project.code,
                "metric_type": row.metric_type,
                "value": float(row.value),
            },
            f"reading:{row.id}",
        )

    for row in Anomaly.objects.select_related("project__municipality").order_by(
        "-detected_at"
    )[:limit]:
        add(
            "anomaly",
            row.project.code,
            row.project.municipality.code,
            row.detected_at,
            {
                "project": row.project.code,
                "type": row.anomaly_type,
                "severity": row.severity,
                "lag_pct": float(row.lag_pct),
            },
            f"anomaly:{row.id}",
        )

    for row in LedgerEntry.objects.order_by("-created_at")[:limit]:
        payload = row.payload or {}
        code = payload.get("project", "")
        municipality = ""
        if code:
            municipality = (
                Project.objects.filter(code=code)
                .values_list("municipality__code", flat=True)
                .first()
                or ""
            )
        add(
            "settle",
            code,
            municipality,
            row.created_at,
            {
                "project": code,
                "matching_tnd": float(payload.get("matching_tnd") or 0),
                "tx_hash": row.tx_hash,
            },
            f"ledger:{row.id}",
        )

    for row in Project.objects.select_related("municipality").order_by("-created_at")[:limit]:
        add(
            "proposal",
            row.code,
            row.municipality.code,
            row.created_at,
            {
                "project": row.code,
                "title": row.title_fr or row.title_darja,
                "category": row.category,
            },
            f"project:{row.id}",
        )

    events.sort(key=lambda item: item["ts"], reverse=True)
    return Response({"count": len(events), "events": events[:limit]})
