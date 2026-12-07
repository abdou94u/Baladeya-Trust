import json
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from core import llm, ml, services
from core.agent import run_agent
from core.models import (
    AgentRun,
    Anomaly,
    Citizen,
    Contribution,
    LedgerEntry,
    Municipality,
    Project,
    Reading,
)

PASSWORD = "Baladiya2026!"
FAST_HASH = {"PASSWORD_HASHERS": ["django.contrib.auth.hashers.MD5PasswordHasher"]}


@override_settings(**FAST_HASH)
class BaseTestCase(TestCase):
    """TestCase avec hachage rapide : la suite crée une cinquantaine de comptes."""


def make_municipality(code="KAS", budget=4_200_000):
    return Municipality.objects.create(
        code=code,
        name=f"Municipalité {code}",
        governorate=code,
        annual_budget_tnd=Decimal(budget),
        lat=35.0,
        lon=9.0,
    )


def make_project(code="PROP-0001", disbursed=20.0, progress=72.0, municipality=None, cost=50_000):
    municipality = municipality or make_municipality()
    project = Project.objects.create(
        code=code,
        municipality=municipality,
        category="voirie",
        title_darja="tari9 mhabel",
        estimated_cost_tnd=Decimal(cost),
        disbursed_pct=disbursed,
        status=Project.Status.IN_PROGRESS,
    )
    for step in range(14):
        Reading.objects.create(
            project=project,
            timestamp=timezone.now(),
            metric_type=Reading.Metric.PROGRESS,
            value=round(progress * (step + 1) / 14, 2),
        )
    return project


def make_citizen(username, municipality, role=Citizen.Role.CITIZEN):
    user = User.objects.create_user(username=username, password=PASSWORD)
    return Citizen.objects.create(
        user=user,
        username=username,
        municipality=municipality,
        secret=f"secret-{username}",
        role=role,
    )


def auth_client(username):
    client = APIClient()
    client.force_authenticate(user=User.objects.get(username=username))
    return client


class QuadraticFundingTests(BaseTestCase):
    def test_known_example(self):
        # 3 × 1 TND : (3 × 31)² − 3000 = 5649 millimes
        self.assertAlmostEqual(services.qf_matching([1, 1, 1], 1000), 5.649, places=3)

    def test_matching_is_capped(self):
        self.assertEqual(services.qf_matching([100] * 10, 50), 50)

    def test_many_small_beats_one_big(self):
        many = services.qf_matching([1] * 100, 10_000)
        one = services.qf_matching([100], 10_000)
        self.assertGreater(many, one)

    def test_envelope_is_capped_by_project_cost(self):
        municipality = make_municipality(budget=4_200_000)
        cheap = make_project(code="CHEAP", municipality=municipality, cost=20_000)
        huge = make_project(code="HUGE", municipality=municipality, cost=2_000_000)
        self.assertEqual(services.envelope_for(cheap), 10_000.0)     # 50 % de 20 000
        self.assertEqual(services.envelope_for(huge), 630_000.0)     # 15 % du budget


class AuthTests(BaseTestCase):
    def setUp(self):
        self.municipality = make_municipality()
        self.project = make_project(municipality=self.municipality)
        self.citizen = make_citizen("amina", self.municipality)
        make_citizen("sami", self.municipality)

    def test_token_endpoint_returns_role(self):
        response = APIClient().post(
            "/api/auth/token/", {"username": "amina", "password": PASSWORD}, format="json"
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("access", response.data)
        self.assertEqual(response.data["role"], "CITIZEN")
        self.assertEqual(response.data["citizen"]["municipality"], "KAS")

    def test_bad_password_is_rejected(self):
        response = APIClient().post(
            "/api/auth/token/", {"username": "amina", "password": "wrong"}, format="json"
        )
        self.assertEqual(response.status_code, 401)

    def test_me_requires_token(self):
        self.assertEqual(APIClient().get("/api/auth/me/").status_code, 401)
        response = auth_client("amina").get("/api/auth/me/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["role"], "CITIZEN")

    def test_vote_without_token_is_rejected(self):
        response = APIClient().post(
            "/api/votes/", {"project_code": self.project.code, "amount_tnd": 5}, format="json"
        )
        self.assertEqual(response.status_code, 401)

    def test_citizen_cannot_vote_as_someone_else(self):
        response = auth_client("sami").post(
            "/api/votes/",
            {"project_code": self.project.code, "citizen_username": "amina", "amount_tnd": 5},
            format="json",
        )
        self.assertEqual(response.status_code, 403)

    def test_citizen_cannot_run_agent(self):
        response = auth_client("amina").post(
            "/api/agent/run/", {"text": "route", "project_code": self.project.code}, format="json"
        )
        self.assertEqual(response.status_code, 403)

    def test_anomalies_are_auditor_only(self):
        self.assertEqual(APIClient().get("/api/anomalies/").status_code, 401)
        make_citizen("auditeur", self.municipality, role=Citizen.Role.AUDITOR)
        self.assertEqual(auth_client("auditeur").get("/api/anomalies/").status_code, 200)

    def test_public_reads_stay_public(self):
        for url in ("/api/summary/", "/api/projects/", "/api/ledger/", "/api/health/"):
            self.assertEqual(APIClient().get(url).status_code, 200, url)


class VoteApiTests(BaseTestCase):
    def setUp(self):
        self.municipality = make_municipality()
        self.project = make_project(municipality=self.municipality)
        make_citizen("amina", self.municipality)
        self.client = auth_client("amina")

    def test_first_vote_accepted(self):
        response = self.client.post(
            "/api/votes/", {"project_code": self.project.code, "amount_tnd": 5}, format="json"
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["voter"], "amina")
        self.assertEqual(Contribution.objects.count(), 1)

    def test_second_vote_rejected(self):
        payload = {"project_code": self.project.code, "amount_tnd": 5}
        self.client.post("/api/votes/", payload, format="json")
        response = self.client.post("/api/votes/", payload, format="json")
        self.assertEqual(response.status_code, 409)
        self.assertEqual(Contribution.objects.count(), 1)

    def test_other_municipality_forbidden(self):
        other = make_municipality(code="GAF")
        make_citizen("outsider", other)
        response = auth_client("outsider").post(
            "/api/votes/", {"project_code": self.project.code, "amount_tnd": 5}, format="json"
        )
        self.assertEqual(response.status_code, 403)


class DetectionTests(BaseTestCase):
    def test_lag_over_20_is_critical(self):
        project = make_project(disbursed=30.0, progress=6.0)
        result = services.detect(project)
        self.assertTrue(result["is_anomaly"])
        self.assertEqual(result["severity"], "CRITICAL")
        self.assertAlmostEqual(result["lag_pct"], 24.0, places=1)

    def test_healthy_project_is_clean(self):
        project = make_project(disbursed=20.0, progress=72.0)
        self.assertFalse(services.detect(project)["is_anomaly"])

    def test_detect_and_record_blocks_and_stores_model_score(self):
        project = make_project(disbursed=30.0, progress=6.0)
        services.detect_and_record(project)
        project.refresh_from_db()
        self.assertEqual(project.status, Project.Status.BLOCKED)
        anomaly = Anomaly.objects.get()
        self.assertEqual(anomaly.method, "RULES+IF")
        self.assertNotEqual(anomaly.model_score, 0.0)


class LedgerTests(BaseTestCase):
    def test_chain_is_valid(self):
        services.anchor({"project": "A", "amount": 10})
        services.anchor({"project": "B", "amount": 20})
        self.assertTrue(services.verify_chain()["valid"])

    def test_tampering_is_detected(self):
        services.anchor({"project": "A", "amount": 10})
        services.anchor({"project": "B", "amount": 20})
        entry = LedgerEntry.objects.get(index=0)
        entry.payload = {"project": "A", "amount": 999}
        entry.save(update_fields=["payload"])
        self.assertFalse(services.verify_chain()["valid"])


class ModelTests(BaseTestCase):
    def test_features_shape(self):
        project = make_project(disbursed=30.0, progress=6.0)
        vector = ml.features(project)
        self.assertEqual(len(vector), len(ml.FEATURE_NAMES))
        self.assertAlmostEqual(vector[0], 24.0, places=1)

    def test_lagging_project_is_flagged(self):
        project = make_project(disbursed=30.0, progress=6.0)
        self.assertTrue(ml.is_anomalous(project))

    def test_healthy_project_is_not_flagged(self):
        project = make_project(disbursed=20.0, progress=72.0)
        self.assertFalse(ml.is_anomalous(project))

    def test_report_has_honest_metrics(self):
        report = ml.evaluate()
        self.assertGreater(report["macro_f1"], 0.6)
        self.assertLessEqual(report["macro_f1"], 1.0)
        self.assertEqual(report["per_class"]["anomalie"]["support"], report["n_anomalies"])
        for key in ("precision", "recall", "f1"):
            self.assertIn(key, report["per_class"]["anomalie"])


class LlmFallbackTests(BaseTestCase):
    @override_settings(POC_LLM=False)
    def test_disabled_llm_returns_none(self):
        self.assertIsNone(llm.classify("tari9 mhabel"))

    @override_settings(POC_LLM=True)
    def test_unknown_category_falls_back(self):
        with patch.object(llm, "available", return_value=True), patch.object(
            llm, "_generate", return_value='{"category": "inconnu"}'
        ):
            self.assertIsNone(llm.classify("tari9 mhabel"))

    @override_settings(POC_LLM=True)
    def test_invalid_json_falls_back(self):
        with patch.object(llm, "available", return_value=True), patch.object(
            llm, "_generate", return_value="je ne sais pas"
        ):
            self.assertIsNone(llm.classify("tari9 mhabel"))

    @override_settings(POC_LLM=True)
    def test_valid_answer_is_used(self):
        with patch.object(llm, "available", return_value=True), patch.object(
            llm, "_generate", return_value='{"category": "eau"}'
        ):
            self.assertEqual(llm.classify("famma fuite")["category"], "eau")


@override_settings(POC_LLM=False, **FAST_HASH)
class AgentLoopTests(BaseTestCase):
    def test_clean_project_settles(self):
        project = make_project(disbursed=20.0, progress=72.0)
        result = run_agent("tari9 mhabel", project.code)
        nodes = [step["node"] for step in result["steps"]]
        self.assertTrue(result["policy_ok"])
        self.assertEqual(nodes, ["intake", "context", "ml_verify", "policy_gate", "settle"])
        self.assertTrue(result["ledger"]["tx_hash"].startswith("0x"))
        self.assertIn(result["steps"][0]["source"], ("skill", "rules"))

    def test_lagging_project_escalates_without_payment(self):
        project = make_project(disbursed=30.0, progress=6.0)
        result = run_agent("tari9 mhabel", project.code)
        nodes = [step["node"] for step in result["steps"]]
        self.assertFalse(result["policy_ok"])
        self.assertIn("replan", nodes)
        self.assertNotIn("settle", nodes)
        self.assertEqual(LedgerEntry.objects.count(), 0)

    def test_run_is_persisted_with_trace(self):
        project = make_project()
        result = run_agent("route", project.code)
        run = AgentRun.objects.get(thread_id=result["thread_id"])
        self.assertEqual(len(run.steps), 5)
        self.assertGreater(run.confidence, 0)


@override_settings(POC_LLM=False, **FAST_HASH)
class ScenarioTests(BaseTestCase):
    def test_capped_matching_is_fixed_by_replan(self):
        """35 votes de 40 TND sur un projet à 20 000 TND : matching plafonné puis payé."""
        municipality = make_municipality()
        project = make_project(
            code="PROP-1004", disbursed=20.0, progress=70.0, municipality=municipality, cost=20_000
        )
        for i in range(35):
            citizen = make_citizen(f"v{i}", municipality)
            Contribution.objects.create(
                project=project,
                citizen=citizen,
                amount_tnd=Decimal(40),
                nullifier=services.make_nullifier(citizen.secret, project.id),
            )

        self.assertGreater(services.qf_matching([40] * 35, 1_000_000), 10_000)

        result = run_agent("eclairage", project.code)
        nodes = [step["node"] for step in result["steps"]]
        self.assertIn("replan", nodes)
        self.assertIn("settle", nodes)
        self.assertTrue(result["policy_ok"])
        self.assertEqual(result["qf"]["matching"], 10_000.0)
        self.assertEqual(LedgerEntry.objects.count(), 1)

    def test_sybil_concentration_is_refused(self):
        """Un votant qui pèse 92 % du montant : l'agent refuse de payer."""
        municipality = make_municipality()
        project = make_project(
            code="PROP-1003", disbursed=20.0, progress=65.0, municipality=municipality
        )
        amounts = [300, 5, 5, 5, 5, 5]
        for i, amount in enumerate(amounts):
            citizen = make_citizen(f"w{i}", municipality)
            Contribution.objects.create(
                project=project,
                citizen=citizen,
                amount_tnd=Decimal(amount),
                nullifier=services.make_nullifier(citizen.secret, project.id),
            )

        result = run_agent("parc", project.code)
        nodes = [step["node"] for step in result["steps"]]
        self.assertFalse(result["policy_ok"])
        self.assertIn("replan", nodes)
        self.assertNotIn("settle", nodes)
        self.assertEqual(LedgerEntry.objects.count(), 0)
        self.assertIn("sybil", result["recommendation"].lower())


@override_settings(POC_LLM=False, **FAST_HASH)
class InteractiveAppTests(BaseTestCase):
    """Endpoints et assets de l'application web interactive."""

    def setUp(self):
        self.municipality = make_municipality(code="KAS", budget=4_200_000)
        self.project = make_project(code="PROP-0001", municipality=self.municipality)
        make_citizen("amina", self.municipality)
        make_citizen("auditeur", self.municipality, role=Citizen.Role.AUDITOR)
        make_citizen("admin", self.municipality, role=Citizen.Role.ADMIN)
        make_citizen("agent", self.municipality, role=Citizen.Role.AGENT)

    # ------------------------------------------------------------- comptes
    def test_register_creates_citizen_and_token(self):
        response = APIClient().post(
            "/api/auth/register/",
            {"username": "nouveau", "password": "secret123", "municipality": "KAS"},
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertIn("access", response.data)
        self.assertEqual(response.data["role"], "CITIZEN")
        self.assertEqual(response.data["citizen"]["municipality"], "KAS")
        self.assertTrue(Citizen.objects.filter(username="nouveau").exists())

        login = APIClient().post(
            "/api/auth/token/",
            {"username": "nouveau", "password": "secret123"},
            format="json",
        )
        self.assertEqual(login.status_code, 200)

    def test_register_rejects_duplicate_username(self):
        payload = {"username": "amina", "password": "secret123", "municipality": "KAS"}
        response = APIClient().post("/api/auth/register/", payload, format="json")
        self.assertEqual(response.status_code, 400)

    def test_register_rejects_unknown_municipality(self):
        response = APIClient().post(
            "/api/auth/register/",
            {"username": "nouveau", "password": "secret123", "municipality": "ZZZ"},
            format="json",
        )
        self.assertEqual(response.status_code, 400)

    # ------------------------------------------------------- dépôt projet
    def test_citizen_can_create_project_in_own_municipality(self):
        response = auth_client("amina").post(
            "/api/projects/create/",
            {
                "municipality": "KAS",
                "category": "voirie",
                "title_darja": "tari9 jdid lel madrasa",
                "title_fr": "Nouvelle route de l'école",
                "estimated_cost_tnd": 25000,
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertTrue(response.data["project"]["code"].startswith("PROP-"))
        project = Project.objects.get(code=response.data["project"]["code"])
        self.assertEqual(project.status, Project.Status.PROPOSED)
        self.assertEqual(project.municipality, self.municipality)

    def test_citizen_cannot_create_in_another_municipality(self):
        make_municipality(code="GAF")
        response = auth_client("amina").post(
            "/api/projects/create/",
            {
                "municipality": "GAF",
                "category": "eau",
                "title_darja": "fuite fel ma",
                "estimated_cost_tnd": 12000,
            },
            format="json",
        )
        self.assertEqual(response.status_code, 403)

    def test_project_create_requires_authentication(self):
        response = APIClient().post(
            "/api/projects/create/",
            {"municipality": "KAS", "category": "eau", "title_darja": "fuite", "estimated_cost_tnd": 12000},
            format="json",
        )
        self.assertEqual(response.status_code, 401)

    def test_project_create_validates_category_and_budget_cap(self):
        client = auth_client("amina")
        bad_category = client.post(
            "/api/projects/create/",
            {"municipality": "KAS", "category": "parking", "title_darja": "un parking", "estimated_cost_tnd": 20000},
            format="json",
        )
        self.assertEqual(bad_category.status_code, 400)

        too_expensive = client.post(
            "/api/projects/create/",
            {"municipality": "KAS", "category": "voirie", "title_darja": "une route enorme", "estimated_cost_tnd": 3_000_000},
            format="json",
        )
        self.assertEqual(too_expensive.status_code, 400)

    def test_admin_can_create_for_any_municipality(self):
        make_municipality(code="GAF")
        response = auth_client("admin").post(
            "/api/projects/create/",
            {"municipality": "GAF", "category": "eau", "title_darja": "fuite fel ma", "estimated_cost_tnd": 12000},
            format="json",
        )
        self.assertEqual(response.status_code, 201)

    # ------------------------------------------------------- fiche projet
    def test_project_detail_contains_stats_and_vote(self):
        auth_client("amina").post(
            "/api/votes/", {"project_code": self.project.code, "amount_tnd": 5}, format="json"
        )
        response = auth_client("amina").get(f"/api/projects/{self.project.code}/detail/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["stats"]["contributors"], 1)
        self.assertEqual(response.data["stats"]["contributed_tnd"], 5.0)
        self.assertIsNotNone(response.data["my_vote"])
        self.assertTrue(response.data["can"]["vote"])
        self.assertEqual(response.data["anomalies"], [])  # citoyen non auditeur

    def test_project_detail_unknown_returns_404(self):
        response = APIClient().get("/api/projects/INCONNU/detail/")
        self.assertEqual(response.status_code, 404)

    # --------------------------------------------------------- télémétrie
    def test_telemetry_records_reading_and_blocks_on_lag(self):
        lagging = make_project(
            code="LAG-TEST", disbursed=30.0, progress=6.0, municipality=self.municipality
        )
        response = auth_client("auditeur").post(
            f"/api/projects/{lagging.code}/telemetry/",
            {"metric_type": "PROGRESS", "value": 6.0},
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertTrue(response.data["detection"]["is_anomaly"])
        self.assertEqual(response.data["project"]["status"], "BLOCKED")
        self.assertTrue(Reading.objects.filter(project=lagging, value=6.0).exists())

    def test_telemetry_is_forbidden_for_citizen(self):
        response = auth_client("amina").post(
            f"/api/projects/{self.project.code}/telemetry/",
            {"metric_type": "PROGRESS", "value": 50},
            format="json",
        )
        self.assertEqual(response.status_code, 403)

    # ------------------------------------------------------------- statut
    def test_status_change_is_admin_only(self):
        citizen = auth_client("amina").post(
            f"/api/projects/{self.project.code}/status/", {"status": "DONE"}, format="json"
        )
        self.assertEqual(citizen.status_code, 403)

        admin = auth_client("admin").post(
            f"/api/projects/{self.project.code}/status/", {"status": "DONE"}, format="json"
        )
        self.assertEqual(admin.status_code, 200)
        self.project.refresh_from_db()
        self.assertEqual(self.project.status, Project.Status.DONE)

    # -------------------------------------------------------------- agent
    def test_agent_runs_list_is_public_and_filterable(self):
        AgentRun.objects.create(
            thread_id="thread-test", project_code=self.project.code, recommendation="ok"
        )
        response = APIClient().get("/api/agent/runs/?project=" + self.project.code)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["runs"][0]["thread_id"], "thread-test")

    def test_human_approval_runs_agent_and_anchors(self):
        clean = make_project(code="CLEAN-APP", municipality=self.municipality)
        with patch("blockchain.anvil.available", return_value=False):
            response = auth_client("admin").post(
                f"/api/projects/{clean.code}/approve/", {}, format="json"
            )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["policy_ok"])
        self.assertEqual(response.data["approved_by"], "admin")
        self.assertEqual(LedgerEntry.objects.count(), 1)

    def test_human_approval_is_admin_only(self):
        response = auth_client("auditeur").post(
            f"/api/projects/{self.project.code}/approve/", {}, format="json"
        )
        self.assertEqual(response.status_code, 403)

    # ------------------------------------------------- coût et budget/stats
    def test_estimate_matches_mcp_barème(self):
        response = APIClient().get(
            "/api/projects/estimate/?category=voirie&surface_m2=100&governorate=Kasserine"
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["estimated_cost_tnd"], 19800.0)

    def test_municipality_budget_endpoint(self):
        response = APIClient().get("/api/municipalities/KAS/budget/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["annual_tnd"], 4_200_000.0)
        self.assertAlmostEqual(response.data["consumed_tnd"], 10_000.0, places=2)
        self.assertAlmostEqual(response.data["available_tnd"], 4_190_000.0, places=2)

    def test_stats_endpoint(self):
        response = APIClient().get("/api/stats/")
        self.assertEqual(response.status_code, 200)
        for key in ("projects", "votes", "contributed_tnd", "matching_tnd", "status_counts", "top_projects"):
            self.assertIn(key, response.data)
        self.assertTrue(response.data["chain"]["valid"])

    # ---------------------------------------------------- flux d'activité
    def test_activity_endpoint_returns_real_events(self):
        auth_client("amina").post(
            "/api/votes/", {"project_code": self.project.code, "amount_tnd": 5}, format="json"
        )
        response = APIClient().get("/api/activity/?limit=100")
        self.assertEqual(response.status_code, 200)
        self.assertGreater(response.data["count"], 0)
        types = {row["type"] for row in response.data["events"]}
        self.assertIn("vote", types)
        self.assertIn("proposal", types)
        for row in response.data["events"]:
            self.assertIn("key", row)
            self.assertIn("ts", row)

    def test_activity_endpoint_clamps_limit(self):
        response = APIClient().get("/api/activity/?limit=9999")
        self.assertEqual(response.status_code, 200)
        self.assertLessEqual(len(response.data["events"]), 100)

    # ------------------------------------------------- session réinitialisée
    def test_refresh_after_database_reset_returns_401(self):
        """Un refresh token d'un utilisateur supprimé ne doit pas produire un 500."""
        login = APIClient().post(
            "/api/auth/token/", {"username": "amina", "password": "Baladiya2026!"}, format="json"
        )
        self.assertEqual(login.status_code, 200)
        refresh = login.data["refresh"]

        User.objects.filter(username="amina").delete()

        response = APIClient().post("/api/auth/refresh/", {"refresh": refresh}, format="json")
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.data["code"], "user_not_found")

    # --------------------------------------------------------------- assets
    def test_dashboard_and_assets_are_served(self):
        page = APIClient().get("/dashboard/")
        self.assertEqual(page.status_code, 200)
        self.assertIn(b"Baladiya-Trust", page.content)

        script = APIClient().get("/assets/app.js")
        self.assertEqual(script.status_code, 200)
        self.assertIn("javascript", script["Content-Type"])
        self.assertIn(b"renderProjectDetail", script.content)

        style = APIClient().get("/assets/app.css")
        self.assertEqual(style.status_code, 200)
        self.assertIn("text/css", style["Content-Type"])
