"""DataLoaders GraphQL : une requête SQL par relation, quel que soit le nombre
de projets demandés. C'est la preuve « pas de N+1 » exigée par le guide.

Chaque `load_fn` reçoit la liste **complète** des clés demandées pendant un
même tick de l'event loop, fait un seul `IN (...)`, puis renvoie les résultats
dans le même ordre que les clés.
"""
from collections import defaultdict

from asgiref.sync import sync_to_async
from strawberry.dataloader import DataLoader

from core.models import Anomaly, Contribution, LedgerEntry, Project, Reading


@sync_to_async
def _readings(project_ids):
    rows = (
        Reading.objects.filter(project_id__in=project_ids)
        .order_by("project_id", "-timestamp")
    )
    buckets = defaultdict(list)
    for row in rows:
        buckets[row.project_id].append(row)
    return buckets


@sync_to_async
def _contributions(project_ids):
    rows = Contribution.objects.filter(project_id__in=project_ids).order_by("id")
    buckets = defaultdict(list)
    for row in rows:
        buckets[row.project_id].append(float(row.amount_tnd))
    return buckets


@sync_to_async
def _projects(municipality_ids):
    rows = (
        Project.objects.filter(municipality_id__in=municipality_ids)
        .select_related("municipality")
        .order_by("code")
    )
    buckets = defaultdict(list)
    for row in rows:
        buckets[row.municipality_id].append(row)
    return buckets


@sync_to_async
def _anomalies(municipality_ids):
    rows = (
        Anomaly.objects.filter(project__municipality_id__in=municipality_ids)
        .select_related("project")
        .order_by("-detected_at")
    )
    buckets = defaultdict(list)
    for row in rows:
        buckets[row.project.municipality_id].append(row)
    return buckets


@sync_to_async
def _receipts(project_codes):
    rows = (
        LedgerEntry.objects.filter(payload__project__in=project_codes)
        .order_by("index")
    )
    latest = {}
    for row in rows:
        latest[row.payload.get("project")] = row
    return latest


async def load_readings(project_ids):
    buckets = await _readings(project_ids)
    return [buckets.get(pid, []) for pid in project_ids]


async def load_contributions(project_ids):
    buckets = await _contributions(project_ids)
    return [buckets.get(pid, []) for pid in project_ids]


async def load_projects(municipality_ids):
    buckets = await _projects(municipality_ids)
    return [buckets.get(mid, []) for mid in municipality_ids]


async def load_anomalies(municipality_ids):
    buckets = await _anomalies(municipality_ids)
    return [buckets.get(mid, []) for mid in municipality_ids]


async def load_receipts(project_codes):
    latest = await _receipts(project_codes)
    return [latest.get(code) for code in project_codes]


class Loaders:
    """Un jeu de loaders neuf par requête HTTP (jamais partagé entre requêtes)."""

    def __init__(self):
        self.readings = DataLoader(load_fn=load_readings)
        self.contributions = DataLoader(load_fn=load_contributions)
        self.projects = DataLoader(load_fn=load_projects)
        self.anomalies = DataLoader(load_fn=load_anomalies)
        self.receipts = DataLoader(load_fn=load_receipts)
