from decimal import Decimal

from django.db.models import Sum
from rest_framework import serializers

from .estimates import CATEGORIES, COST_PER_M2
from .models import Anomaly, Contribution, LedgerEntry, Municipality, Project, Reading


class MunicipalitySerializer(serializers.ModelSerializer):
    class Meta:
        model = Municipality
        fields = ["code", "name", "governorate", "annual_budget_tnd", "lat", "lon"]


class ProjectSerializer(serializers.ModelSerializer):
    municipality_code = serializers.CharField(source="municipality.code", read_only=True)
    municipality_name = serializers.CharField(source="municipality.name", read_only=True)
    contributors = serializers.SerializerMethodField()
    contributed_tnd = serializers.SerializerMethodField()

    class Meta:
        model = Project
        fields = [
            "id",
            "code",
            "municipality_code",
            "municipality_name",
            "category",
            "title_darja",
            "title_fr",
            "estimated_cost_tnd",
            "disbursed_pct",
            "status",
            "contributors",
            "contributed_tnd",
            "created_at",
        ]

    def get_contributors(self, obj):
        # `ProjectViewSet` annote la liste ; sinon on retombe sur un COUNT.
        value = getattr(obj, "contributors", None)
        return value if value is not None else obj.contributions.count()

    def get_contributed_tnd(self, obj):
        value = getattr(obj, "contributed_tnd", None)
        if value is None:
            value = obj.contributions.aggregate(total=Sum("amount_tnd"))["total"] or 0
        return round(float(value), 2)


class ReadingSerializer(serializers.ModelSerializer):
    class Meta:
        model = Reading
        fields = ["id", "project", "timestamp", "metric_type", "value", "photo_hash"]


class AnomalySerializer(serializers.ModelSerializer):
    project_code = serializers.CharField(source="project.code", read_only=True)

    class Meta:
        model = Anomaly
        fields = [
            "id",
            "project_code",
            "detected_at",
            "anomaly_type",
            "severity",
            "score",
            "model_score",
            "method",
            "lag_pct",
            "details",
        ]


class ContributionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Contribution
        fields = ["id", "project", "citizen", "amount_tnd", "nullifier", "created_at"]


class VoteInputSerializer(serializers.Serializer):
    project_code = serializers.CharField(max_length=32)
    # facultatif : par défaut, l'identité vient du jeton JWT
    citizen_username = serializers.CharField(
        max_length=64, required=False, allow_blank=True, default=""
    )
    amount_tnd = serializers.FloatField(min_value=0.5, max_value=500)


class AgentRunInputSerializer(serializers.Serializer):
    text = serializers.CharField(allow_blank=True, default="")
    project_code = serializers.CharField(max_length=32)


class LedgerEntrySerializer(serializers.ModelSerializer):
    class Meta:
        model = LedgerEntry
        fields = ["index", "prev_hash", "commitment", "payload", "tx_hash", "created_at"]


# ------------------------------------------------------- application interactive
class ProjectCreateSerializer(serializers.Serializer):
    """Dépôt d'une proposition par un citoyen ou un agent municipal."""

    municipality = serializers.CharField(max_length=16)
    category = serializers.ChoiceField(choices=CATEGORIES)
    title_darja = serializers.CharField(max_length=500)
    title_fr = serializers.CharField(
        max_length=200, required=False, allow_blank=True, default=""
    )
    estimated_cost_tnd = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        min_value=Decimal("1000"),
        max_value=Decimal("10000000"),
    )

    def validate_municipality(self, value):
        value = value.strip().upper()
        if not Municipality.objects.filter(code=value).exists():
            raise serializers.ValidationError("Municipalité inconnue.")
        return value

    def validate_title_darja(self, value):
        value = value.strip()
        if len(value) < 5:
            raise serializers.ValidationError("Décrivez le projet en 5 caractères minimum.")
        return value

    def validate(self, attrs):
        municipality = Municipality.objects.get(code=attrs["municipality"])
        cap = float(municipality.annual_budget_tnd) * 0.5
        if float(attrs["estimated_cost_tnd"]) > cap:
            raise serializers.ValidationError(
                {
                    "estimated_cost_tnd": (
                        f"Le coût dépasse 50 % du budget annuel de {municipality.code} "
                        f"({cap:,.0f} TND)."
                    )
                }
            )
        return attrs


class TelemetryInputSerializer(serializers.Serializer):
    metric_type = serializers.ChoiceField(choices=Reading.Metric.choices)
    value = serializers.FloatField(min_value=0, max_value=100)
    photo_hash = serializers.CharField(
        max_length=64, required=False, allow_blank=True, default=""
    )


class StatusInputSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=Project.Status.choices)


class RegisterSerializer(serializers.Serializer):
    username = serializers.RegexField(
        r"^[A-Za-z0-9_.-]{3,32}$",
        error_messages={
            "invalid": "3 à 32 caractères : lettres, chiffres, point, tiret ou souligné."
        },
    )
    password = serializers.CharField(min_length=6, max_length=128, write_only=True)
    municipality = serializers.CharField(max_length=16)

    def validate_username(self, value):
        from django.contrib.auth.models import User

        from .models import Citizen

        taken = User.objects.filter(username=value).exists()
        taken = taken or Citizen.objects.filter(username=value).exists()
        if taken:
            raise serializers.ValidationError("Ce nom d'utilisateur est déjà pris.")
        return value

    def validate_municipality(self, value):
        value = value.strip().upper()
        if not Municipality.objects.filter(code=value).exists():
            raise serializers.ValidationError("Municipalité inconnue.")
        return value


class EstimateInputSerializer(serializers.Serializer):
    category = serializers.ChoiceField(choices=tuple(COST_PER_M2))
    surface_m2 = serializers.FloatField(min_value=1, max_value=1_000_000)
    governorate = serializers.CharField(max_length=64, default="Kasserine")
