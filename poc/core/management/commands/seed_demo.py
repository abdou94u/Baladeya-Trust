"""python manage.py seed_demo --reset

5 municipalités, 205 citoyens, 44 projets, 4 cas de contrôle, ~460 votes,
7 jours de télémétrie. Deux projets sont volontairement en retard.

Comptes initiaux (mot de passe : Baladiya2026!)
    admin         ADMIN    KAS
    amina         CITIZEN  KAS
    sami          CITIZEN  KAS
    auditeur_kas  AUDITOR  KAS
    svc_agent     AGENT    KAS
"""
import hashlib
import random
import uuid
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.utils import timezone

from core import services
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

MUNICIPALITIES = [
    ("KAS", "Municipalité de Kasserine", "Kasserine", 4_200_000, 35.1676, 8.8308),
    ("SBZ", "Municipalité de Sidi Bouzid", "Sidi Bouzid", 4_500_000, 35.0382, 9.4849),
    ("GAF", "Municipalité de Gafsa", "Gafsa", 3_800_000, 34.4250, 8.7842),
    ("KRN", "Municipalité de Kairouan", "Kairouan", 5_100_000, 35.6781, 10.0963),
    ("JND", "Municipalité de Jendouba", "Jendouba", 3_400_000, 36.5011, 8.7802),
]

SEED_USERS = [
    ("admin", "ADMIN", "KAS", True),
    ("amina", "CITIZEN", "KAS", False),
    ("sami", "CITIZEN", "KAS", False),
    ("auditeur_kas", "AUDITOR", "KAS", False),
    ("svc_agent", "AGENT", "KAS", False),
]

CATEGORIES = ["voirie", "education", "eclairage", "dechets", "eau"]

# Un chantier type par catégorie ; chaque commune en reçoit plusieurs, avec des
# intitulés distincts pour que le catalogue ressemble à un portefeuille réel.
CATEGORY_TEMPLATES = {
    "voirie": [
        ("Réfection de l'avenue Habib Bourguiba", "el tri9 mta3 Bourguiba mahboub"),
        ("Réhabilitation de la rue Farhat Hached", "el zenqa mta3 Farhat Hached"),
        ("Aménagement des trottoirs de l'avenue de la République", "el trottoir mta3 el avenue"),
        ("Réfection de la route de la zone industrielle", "el tri9 mta3 el zone industrielle"),
        ("Revêtement de la rue Ibn Sina", "el tri9 mta3 Ibn Sina"),
        ("Aménagement du rond-point d'entrée de ville", "el rond-point mta3 el entrée"),
        ("Réfection de la rue Ali Belhouane", "el zenqa mta3 Ali Belhouane"),
        ("Mise à niveau du carrefour de la gare", "el carrefour mta3 el gare"),
        ("Réhabilitation de la rue du 2 Mars", "el zenqa mta3 2 Mars"),
    ],
    "education": [
        ("Rénovation de l'école primaire Ibn Khaldoun", "el madrasa Ibn Khaldoun tbadlet"),
        ("Construction d'une salle de classe à l'école El Manar", "classe jdida fel madrasa El Manar"),
        ("Réhabilitation du lycée Ibn Sina", "el lycée Ibn Sina mahboub"),
        ("Équipement numérique de l'école Al Amal", "el ordinateurs fel madrasa Al Amal"),
        ("Réfection des sanitaires de l'école El Feth", "el toilette mta3 el madrasa"),
        ("Aménagement de la cour de récréation", "el cour mta3 el madrasa"),
        ("Mise aux normes du collège Ahmed Tlili", "el collège Ahmed Tlili"),
        ("Rénovation de l'école rurale El Oued", "el madrasa fel rif"),
        ("Extension de l'école primaire El Houda", "zidat classe fel madrasa El Houda"),
    ],
    "eclairage": [
        ("Éclairage LED de l'avenue de la République", "el dhou LED fel avenue"),
        ("Installation de lampadaires à la Cité Ennour", "lampadaires fel Cité Ennour"),
        ("Rénovation de l'éclairage du marché central", "el dhou mta3 el marché"),
        ("Éclairage solaire du quartier El Amal", "el dhou solaire fel quartier"),
        ("Mise à niveau de l'éclairage de la route de la gare", "el dhou fel tri9 mta3 el gare"),
        ("Éclairage du stade municipal", "el dhou mta3 el stade"),
        ("Éclairage de la rue des Écoles", "el dhou fel zenqa mta3 el madrasa"),
        ("Remplacement des candélabres de l'avenue Farhat Hached", "candélabres jdod fel avenue"),
        ("Éclairage du rond-point de l'Entrée Nord", "el dhou fel rond-point"),
    ],
    "dechets": [
        ("Création d'un point de collecte à la Cité Ezzouhour", "point de collecte fel Cité Ezzouhour"),
        ("Installation de conteneurs enterrés au centre-ville", "conteneurs enterrés fel centre"),
        ("Réhabilitation de la décharge contrôlée", "el décharge tbadlet"),
        ("Acquisition d'un camion-benne pour la collecte", "camion jdid lel poubelle"),
        ("Mise en place du tri sélectif dans les écoles", "tri sélectif fel madrasa"),
        ("Création d'une déchetterie municipale", "déchetterie jdida"),
        ("Rénovation du point propre du marché", "point propre fel marché"),
        ("Acquisition de bacs à roulettes", "bacs jdod lel poubelle"),
        ("Aménagement d'un point propre à la Cité El Wafa", "point propre fel Cité El Wafa"),
    ],
    "eau": [
        ("Réparation du réseau d'eau potable de la rue Ibn Khaldoun", "el ma mta3 Ibn Khaldoun"),
        ("Renouvellement des conduites de l'avenue de la République", "conduites jdod fel avenue"),
        ("Réalisation d'un réservoir d'eau à la Cité Ennour", "réservoir mta3 el ma"),
        ("Recherche et réparation des fuites au quartier El Amal", "fuite fel ma fel quartier"),
        ("Extension du réseau d'eau de la zone périurbaine", "el ma fel zone périurbaine"),
        ("Réhabilitation de la station de pompage", "station de pompage tbadlet"),
        ("Installation de compteurs intelligents", "compteurs intelligents"),
        ("Mise à niveau du réseau du centre historique", "el ma fel centre historique"),
        ("Création d'un château d'eau à la Cité Essourour", "château d'eau jdid"),
    ],
}

# Répartition réaliste du portefeuille : peu de projets bloqués, quelques
# propositions en attente, le reste financé ou en chantier.
STATUS_PLAN = [
    "PROPOSED", "IN_PROGRESS", "BLOCKED", "FUNDED", "IN_PROGRESS",
    "IN_PROGRESS", "PROPOSED", "BLOCKED", "IN_PROGRESS", "IN_PROGRESS",
    "FUNDED", "BLOCKED", "IN_PROGRESS", "PROPOSED", "IN_PROGRESS",
    "BLOCKED", "IN_PROGRESS", "IN_PROGRESS", "BLOCKED", "FUNDED",
    "IN_PROGRESS", "PROPOSED", "IN_PROGRESS", "IN_PROGRESS", "FUNDED",
    "IN_PROGRESS", "PROPOSED", "IN_PROGRESS", "IN_PROGRESS", "IN_PROGRESS",
    "PROPOSED", "IN_PROGRESS", "FUNDED", "IN_PROGRESS", "IN_PROGRESS",
    "PROPOSED", "IN_PROGRESS", "IN_PROGRESS", "IN_PROGRESS", "FUNDED",
]

# Cas de contrôle utilisés pour les tests et les démonstrations internes.
# Tous à Kasserine pour que les comptes de test puissent agir dessus.
SCENARIOS = [
    {
        "code": "PROP-1001",
        "title": "Réfection du marché central",
        "category": "voirie",
        "darja": "el marché central mta3 Kasserine",
        "cost": 80_000,
        "voters": 12,
        "amount": (5, 15),
        "target": 78.0,
        "disbursed": 20.0,
        "lagging": False,
        "note": "Projet sain -> l'agent paie la tranche.",
    },
    {
        "code": "PROP-1002",
        "title": "Assainissement de la rue Ibn Khaldoun",
        "category": "eau",
        "darja": "el réseau mta3 Ibn Khaldoun",
        "cost": 60_000,
        "voters": 8,
        "amount": (5, 20),
        "target": 6.0,
        "disbursed": 30.0,
        "lagging": True,
        "note": "6 % avance / 30 % payé -> retard 24 % -> blocage.",
    },
    {
        "code": "PROP-1003",
        "title": "Aménagement du parc municipal",
        "category": "voirie",
        "darja": "el parc municipal",
        "cost": 90_000,
        "voters": 6,
        "amount": (5, 5),
        "whale": 300,
        "target": 65.0,
        "disbursed": 20.0,
        "lagging": False,
        "note": "Un votant concentre 92 % du montant -> refus (sybil).",
    },
    {
        "code": "PROP-1004",
        "title": "Éclairage du quartier Ezzouhour",
        "category": "eclairage",
        "darja": "el dhou fel quartier Ezzouhour",
        "cost": 20_000,
        "voters": 35,
        "amount": (40, 40),
        "target": 70.0,
        "disbursed": 20.0,
        "lagging": False,
        "note": "Matching 47 600 > enveloppe 10 000 -> replan plafonne.",
    },
]

LAGGING_PROP_INDEXES = {2, 7, 11, 15, 18}


class Command(BaseCommand):
    help = "Remplit la base avec le jeu de données initial."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Vide la base avant.")

    def handle(self, *args, **options):
        if options["reset"]:
            self._reset()

        rng = random.Random(42)
        now = timezone.now()

        municipalities = self._create_municipalities()
        citizens = self._create_citizens(municipalities)
        self._update_registry_roots(municipalities)
        by_city = {
            code: [c for c in citizens if c.municipality_id == municipalities[code].id]
            for code in municipalities
        }

        projects = self._create_projects(rng, now, municipalities, by_city)
        self._create_scenarios(rng, now, municipalities, by_city, projects)

        for project in Project.objects.all():
            if project.code == "PROP-1002" or project.code in self._lagging_codes():
                services.detect_and_record(project)

        self._report()

    # ------------------------------------------------------------------ reset
    def _reset(self):
        for model in (AgentRun, LedgerEntry, Anomaly, Contribution, Reading, Project, Citizen, Municipality):
            model.objects.all().delete()
        User.objects.all().delete()
        self.stdout.write("Base vidée.")

    # --------------------------------------------------------------- création
    def _create_municipalities(self):
        municipalities = {}
        for code, name, gov, budget, lat, lon in MUNICIPALITIES:
            municipalities[code] = Municipality.objects.create(
                code=code,
                name=name,
                governorate=gov,
                annual_budget_tnd=Decimal(budget),
                lat=lat,
                lon=lon,
                registry_root=hashlib.sha256(f"registry-{code}".encode()).hexdigest(),
            )
        return municipalities

    def _update_registry_roots(self, municipalities):
        """La racine publiée doit être celle de l'arbre Merkle réel, pas un faux hash."""
        services.publish_registry_root()

    def _create_citizens(self, municipalities):
        citizens = []
        for code in municipalities:
            for i in range(40):
                citizens.append(
                    Citizen.objects.create(
                        username=f"cit_{code.lower()}_{i:03d}",
                        municipality=municipalities[code],
                        secret=uuid.uuid4().hex,
                        role=Citizen.Role.CITIZEN,
                    )
                )

        # comptes initiaux : mot de passe réel, rôle réel
        for username, role, city, is_admin in SEED_USERS:
            user = (
                User.objects.create_superuser(username=username, password=PASSWORD)
                if is_admin
                else User.objects.create_user(username=username, password=PASSWORD)
            )
            citizens.append(
                Citizen.objects.create(
                    user=user,
                    username=username,
                    municipality=municipalities[city],
                    secret=uuid.uuid4().hex,
                    role=role,
                    is_auditor=role == Citizen.Role.AUDITOR,
                )
            )
        return citizens

    def _lagging_codes(self):
        return {f"PROP-{i + 1:04d}" for i in LAGGING_PROP_INDEXES}

    def _add_readings(self, project, target, rng, now, days=7):
        points = days * 2
        for step in range(points):
            timestamp = now - timedelta(hours=(points - 1 - step) * 12)
            noise = 0.0 if target < 10 else rng.uniform(-1.5, 1.5)
            Reading.objects.create(
                project=project,
                timestamp=timestamp,
                metric_type=Reading.Metric.PROGRESS,
                value=round(max(0.0, target * (step + 1) / points + noise), 2),
                photo_hash=hashlib.sha256(f"{project.code}-{step}".encode()).hexdigest(),
            )

    def _vote(self, project, citizen, amount):
        Contribution.objects.create(
            project=project,
            citizen=citizen,
            amount_tnd=Decimal(str(amount)),
            nullifier=services.make_nullifier(citizen.secret, project.id),
        )

    def _create_projects(self, rng, now, municipalities, by_city):
        cities = list(municipalities)
        used_templates = {category: 0 for category in CATEGORIES}
        projects = []
        for i in range(40):
            city = cities[i % len(cities)]
            category = CATEGORIES[(i // len(cities)) % len(CATEGORIES)]
            templates = CATEGORY_TEMPLATES[category]
            template_fr, template_darja = templates[used_templates[category] % len(templates)]
            used_templates[category] += 1

            status = STATUS_PLAN[i]
            lagging = i in LAGGING_PROP_INDEXES
            if lagging:
                status = "BLOCKED"
            disbursed = 0.0
            if lagging:
                disbursed = 30.0
            elif status == "IN_PROGRESS":
                disbursed = 20.0

            project = Project.objects.create(
                code=f"PROP-{i + 1:04d}",
                municipality=municipalities[city],
                category=category,
                title_darja=template_darja,
                title_fr=f"{template_fr} — {municipalities[city].governorate}",
                estimated_cost_tnd=Decimal(rng.randrange(20_000, 120_000, 500)),
                disbursed_pct=disbursed,
                status={
                    "PROPOSED": Project.Status.PROPOSED,
                    "FUNDED": Project.Status.FUNDED,
                    "IN_PROGRESS": Project.Status.IN_PROGRESS,
                    "BLOCKED": Project.Status.BLOCKED,
                }[status],
            )
            projects.append(project)

            for citizen in rng.sample(by_city[city], rng.randint(6, 14)):
                self._vote(project, citizen, rng.randrange(1, 40))

            if status in ("PROPOSED", "FUNDED"):
                continue
            if lagging:
                self._add_readings(project, 6.0, rng, now)
            else:
                target = round(rng.uniform(42.0, 86.0), 1)
                disbursed = max(5.0, min(65.0, round(target * rng.uniform(0.25, 0.55))))
                project.disbursed_pct = float(disbursed)
                project.save(update_fields=["disbursed_pct"])
                self._add_readings(project, target, rng, now)
        return projects

    def _create_scenarios(self, rng, now, municipalities, by_city, projects):
        kas = municipalities["KAS"]
        pool = [c for c in by_city["KAS"] if c.username.startswith("cit_")]

        for spec in SCENARIOS:
            category = spec["category"]
            project = Project.objects.create(
                code=spec["code"],
                municipality=kas,
                category=category,
                title_darja=spec["darja"],
                title_fr=f"{spec['title']} — Kasserine",
                estimated_cost_tnd=Decimal(spec["cost"]),
                disbursed_pct=spec["disbursed"],
                status=Project.Status.IN_PROGRESS,
            )
            projects.append(project)

            voters = rng.sample(pool, spec["voters"])
            low, high = spec["amount"]
            for index, citizen in enumerate(voters):
                amount = spec["whale"] if (spec.get("whale") and index == 0) else rng.randint(low, high)
                self._vote(project, citizen, amount)

            self._add_readings(project, spec["target"], rng, now)

    # ---------------------------------------------------------------- rapport
    def _report(self):
        lines = [
            f"OK : {Municipality.objects.count()} municipalités, "
            f"{Citizen.objects.count()} citoyens, {Project.objects.count()} projets, "
            f"{Contribution.objects.count()} votes, {Reading.objects.count()} relevés, "
            f"{Anomaly.objects.count()} anomalies.",
            "",
            "Comptes initiaux (mot de passe : Baladiya2026!) :",
            "  admin        -> ADMIN    (superutilisateur)",
            "  amina        -> CITIZEN  KAS",
            "  sami         -> CITIZEN  KAS",
            "  auditeur_kas -> AUDITOR  KAS",
            "  svc_agent    -> AGENT    KAS",
            "",
            "Cas de contrôle :",
        ]
        for spec in SCENARIOS:
            lines.append(f"  {spec['code']:<12} {spec['note']}")
        self.stdout.write(self.style.SUCCESS("\n".join(lines)))
