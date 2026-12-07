"""Schéma Strawberry de Baladiya-Trust.

Le schéma suit le contrat du guide (municipalité → projets → lectures/votes/
reçu ZK) tout en restant branché sur les modèles réels du PoC.
"""
from datetime import datetime
from decimal import Decimal
from typing import Optional

import strawberry
from asgiref.sync import sync_to_async
from strawberry.extensions import QueryDepthLimiter
from strawberry.types import Info

from core import services
from core.models import AgentRun, LedgerEntry, Municipality, Project

from .loaders import Loaders


@strawberry.type
class ReadingType:
    timestamp: datetime
    metric_type: str
    value: float
    photo_hash: str


@strawberry.type
class VoteSummary:
    count: int
    total_tnd: float
    matching_tnd: float
    matching_raw_tnd: float
    envelope_tnd: float
    capped: bool


@strawberry.type
class ZKReceipt:
    commitment: str
    tx_hash: str
    block_number: int
    verified: bool


@strawberry.type
class AnomalyEvent:
    severity: str
    anomaly_type: str
    score: float
    lag_pct: float
    detected_at: datetime


@strawberry.type
class AgentLoopType:
    thread_id: str
    trigger_source: str
    steps: list[str]
    confidence: float
    recommendation: str


@strawberry.type
class LedgerEntryType:
    index: int
    prev_hash: str
    commitment: str
    tx_hash: str
    project: Optional[str]
    created_at: datetime


@strawberry.type
class ChainStatus:
    valid: bool
    entries: int
    broken_at: Optional[int] = None


@strawberry.type
class ProjectType:
    id: int
    code: str
    municipality_code: str
    category: str
    title_darja: str
    title_fr: str
    estimated_cost_tnd: float
    disbursed_pct: float
    status: str
    created_at: datetime
    envelope_tnd: float

    @strawberry.field
    async def readings(self, info: Info, limit: int = 50) -> list[ReadingType]:
        rows = await info.context["loaders"].readings.load(self.id)
        return [
            ReadingType(
                timestamp=row.timestamp,
                metric_type=row.metric_type,
                value=float(row.value),
                photo_hash=row.photo_hash,
            )
            for row in rows[:limit]
        ]

    @strawberry.field
    async def votes(self, info: Info) -> VoteSummary:
        amounts = await info.context["loaders"].contributions.load(self.id)
        matching_raw = services.qf_matching_raw(amounts)
        matching = min(matching_raw, self.envelope_tnd)
        return VoteSummary(
            count=len(amounts),
            total_tnd=round(sum(amounts), 3),
            matching_tnd=round(matching, 3),
            matching_raw_tnd=round(matching_raw, 3),
            envelope_tnd=round(self.envelope_tnd, 3),
            capped=matching_raw > self.envelope_tnd,
        )

    @strawberry.field
    async def zk_receipt(self, info: Info) -> Optional[ZKReceipt]:
        entry = await info.context["loaders"].receipts.load(self.code)
        if entry is None:
            return None
        chain = await sync_to_async(services.verify_chain)()
        return ZKReceipt(
            commitment=entry.commitment,
            tx_hash=entry.tx_hash,
            block_number=entry.index,
            verified=bool(chain.get("valid")),
        )


@strawberry.type
class MunicipalityType:
    id: int
    code: str
    name: str
    governorate: str
    annual_budget_tnd: float
    lat: float
    lon: float
    registry_root: str

    @strawberry.field
    async def projects(self, info: Info) -> list[ProjectType]:
        rows = await info.context["loaders"].projects.load(self.id)
        return [_project(row) for row in rows]

    @strawberry.field
    async def anomalies(self, info: Info, limit: int = 10) -> list[AnomalyEvent]:
        rows = await info.context["loaders"].anomalies.load(self.id)
        return [
            AnomalyEvent(
                severity=row.severity,
                anomaly_type=row.anomaly_type,
                score=float(row.score),
                lag_pct=float(row.lag_pct),
                detected_at=row.detected_at,
            )
            for row in rows[:limit]
        ]


def _project(row: Project) -> ProjectType:
    return ProjectType(
        id=row.id,
        code=row.code,
        municipality_code=row.municipality.code,
        category=row.category,
        title_darja=row.title_darja,
        title_fr=row.title_fr,
        estimated_cost_tnd=float(row.estimated_cost_tnd),
        disbursed_pct=float(row.disbursed_pct),
        status=row.status,
        created_at=row.created_at,
        envelope_tnd=services.envelope_for(row),
    )


def _municipality(row: Municipality) -> MunicipalityType:
    return MunicipalityType(
        id=row.id,
        code=row.code,
        name=row.name,
        governorate=row.governorate,
        annual_budget_tnd=float(row.annual_budget_tnd),
        lat=float(row.lat),
        lon=float(row.lon),
        registry_root=row.registry_root,
    )


@strawberry.type
class Query:
    @strawberry.field
    async def municipality(self, code: str) -> Optional[MunicipalityType]:
        row = await sync_to_async(
            lambda: Municipality.objects.filter(code=code).first()
        )()
        return _municipality(row) if row else None

    @strawberry.field
    async def municipalities(self) -> list[MunicipalityType]:
        rows = await sync_to_async(lambda: list(Municipality.objects.all()))()
        return [_municipality(row) for row in rows]

    @strawberry.field
    async def project(self, code: str) -> Optional[ProjectType]:
        row = await sync_to_async(
            lambda: Project.objects.select_related("municipality")
            .filter(code=code)
            .first()
        )()
        return _project(row) if row else None

    @strawberry.field
    async def projects(
        self, municipality: Optional[str] = None, category: Optional[str] = None
    ) -> list[ProjectType]:
        def fetch():
            qs = Project.objects.select_related("municipality").all()
            if municipality:
                qs = qs.filter(municipality__code=municipality)
            if category:
                qs = qs.filter(category=category)
            return list(qs.order_by("code"))

        rows = await sync_to_async(fetch)()
        return [_project(row) for row in rows]

    @strawberry.field
    async def agent_execution(self, thread_id: str) -> Optional[AgentLoopType]:
        row = await sync_to_async(
            lambda: AgentRun.objects.filter(thread_id=thread_id).first()
        )()
        if row is None:
            return None
        return AgentLoopType(
            thread_id=row.thread_id,
            trigger_source=row.trigger,
            steps=[step.get("node", "") for step in row.steps],
            confidence=float(row.confidence),
            recommendation=row.recommendation,
        )

    @strawberry.field
    async def ledger(self, limit: int = 20) -> list[LedgerEntryType]:
        rows = await sync_to_async(
            lambda: list(LedgerEntry.objects.order_by("-index")[:limit])
        )()
        return [
            LedgerEntryType(
                index=row.index,
                prev_hash=row.prev_hash,
                commitment=row.commitment,
                tx_hash=row.tx_hash,
                project=row.payload.get("project"),
                created_at=row.created_at,
            )
            for row in rows
        ]

    @strawberry.field
    async def chain_status(self) -> ChainStatus:
        status = await sync_to_async(services.verify_chain)()
        return ChainStatus(
            valid=bool(status.get("valid")),
            entries=int(status.get("entries", 0)),
            broken_at=status.get("broken_at"),
        )


schema = strawberry.Schema(query=Query, extensions=[QueryDepthLimiter(max_depth=10)])


def context_for_request(request, response):
    return {"request": request, "response": response, "loaders": Loaders()}


__all__ = ["schema", "context_for_request", "Loaders", "Decimal"]
