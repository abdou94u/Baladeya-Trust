from django.db import models


class Municipality(models.Model):
    code = models.CharField(max_length=16, unique=True)
    name = models.CharField(max_length=120)
    governorate = models.CharField(max_length=64, db_index=True)
    annual_budget_tnd = models.DecimalField(max_digits=14, decimal_places=2)
    lat = models.FloatField(default=0.0)
    lon = models.FloatField(default=0.0)
    registry_root = models.CharField(max_length=64, blank=True, default="")

    class Meta:
        ordering = ["code"]

    def __str__(self):
        return f"{self.code} — {self.name}"


class Citizen(models.Model):
    """Identité civique + secret servant à calculer le nullifier.

    `user` est le compte Django qui porte le mot de passe (JWT).
    """

    class Role(models.TextChoices):
        CITIZEN = "CITIZEN", "Citoyen"
        AUDITOR = "AUDITOR", "Auditeur"
        ADMIN = "ADMIN", "Administrateur"
        AGENT = "AGENT", "Agent automatique"

    user = models.OneToOneField(
        "auth.User",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="citizen",
    )
    username = models.CharField(max_length=64, unique=True)
    municipality = models.ForeignKey(Municipality, on_delete=models.CASCADE, related_name="citizens")
    secret = models.CharField(max_length=64)  # sert à calculer le nullifier
    role = models.CharField(max_length=16, choices=Role.choices, default=Role.CITIZEN)
    is_auditor = models.BooleanField(default=False)

    def __str__(self):
        return self.username


class Project(models.Model):
    class Status(models.TextChoices):
        PROPOSED = "PROPOSED", "Proposé"
        FUNDED = "FUNDED", "Financé"
        IN_PROGRESS = "IN_PROGRESS", "En travaux"
        BLOCKED = "BLOCKED", "Bloqué"
        DONE = "DONE", "Terminé"

    code = models.CharField(max_length=32, unique=True)
    municipality = models.ForeignKey(Municipality, on_delete=models.CASCADE, related_name="projects")
    category = models.CharField(max_length=32, db_index=True)
    title_darja = models.TextField()
    title_fr = models.CharField(max_length=200, blank=True)
    estimated_cost_tnd = models.DecimalField(max_digits=12, decimal_places=2)
    disbursed_pct = models.FloatField(default=0.0)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PROPOSED)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["code"]

    def __str__(self):
        return self.code


class Contribution(models.Model):
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="contributions")
    citizen = models.ForeignKey(Citizen, on_delete=models.CASCADE, related_name="contributions")
    amount_tnd = models.DecimalField(max_digits=10, decimal_places=2)
    nullifier = models.CharField(max_length=66, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["project", "citizen"], name="uniq_vote_per_citizen")
        ]


class Reading(models.Model):
    class Metric(models.TextChoices):
        PROGRESS = "PROGRESS", "Avancement (%)"
        SPEND = "SPEND", "Dépense (TND)"
        PHOTO = "PHOTO", "Empreinte photo"

    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="readings")
    timestamp = models.DateTimeField(db_index=True)
    metric_type = models.CharField(max_length=16, choices=Metric.choices)
    value = models.FloatField()
    photo_hash = models.CharField(max_length=64, blank=True, default="")

    class Meta:
        ordering = ["timestamp"]
        indexes = [models.Index(fields=["project", "metric_type", "-timestamp"])]


class Anomaly(models.Model):
    class Severity(models.TextChoices):
        LOW = "LOW", "Faible"
        MEDIUM = "MEDIUM", "Moyenne"
        CRITICAL = "CRITICAL", "Critique"

    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="anomalies")
    detected_at = models.DateTimeField(auto_now_add=True)
    anomaly_type = models.CharField(max_length=64)
    severity = models.CharField(max_length=16, choices=Severity.choices)
    score = models.FloatField()                     # z-score
    model_score = models.FloatField(default=0.0)    # IsolationForest (0 = non calculé)
    method = models.CharField(max_length=24, default="RULES")
    lag_pct = models.FloatField(default=0.0)
    details = models.JSONField(default=dict)

    class Meta:
        ordering = ["-detected_at"]


class AgentRun(models.Model):
    thread_id = models.CharField(max_length=64, db_index=True)
    trigger = models.CharField(max_length=32, default="MANUAL")
    input_text = models.TextField(blank=True)
    project_code = models.CharField(max_length=32, blank=True)
    steps = models.JSONField(default=list)
    recommendation = models.TextField(blank=True)
    confidence = models.FloatField(default=0.0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class LedgerEntry(models.Model):
    """Chaîne de hachages : équivalent local d'un registre on-chain."""

    index = models.PositiveIntegerField(unique=True)
    prev_hash = models.CharField(max_length=64)
    commitment = models.CharField(max_length=64, unique=True)
    payload = models.JSONField(default=dict)
    tx_hash = models.CharField(max_length=66, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["index"]
