"""Serveur gRPC de télémétrie chantier (Phase 7).

Démarrage (depuis le dossier `poc`, venv activé) :
    python grpc_service/server.py
"""
import hashlib
import hmac
import os
import sys
import uuid
from concurrent import futures
from datetime import timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent / "generated"))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

import grpc  # noqa: E402
import works_progress_pb2 as pb  # noqa: E402
import works_progress_pb2_grpc as rpc  # noqa: E402
from django.conf import settings  # noqa: E402
from django.utils import timezone  # noqa: E402
from django.utils.dateparse import parse_datetime  # noqa: E402

from core import services  # noqa: E402
from core.models import AgentRun, LedgerEntry, Project, Reading  # noqa: E402

HMAC_KEY = b"demo-hmac-key"


def sign(site, code, metric, value, ts):
    msg = f"{site}|{code}|{metric}|{float(value)!r}|{ts}"
    return hmac.new(HMAC_KEY, msg.encode(), hashlib.sha256).hexdigest()


def verify(packet):
    return hmac.compare_digest(
        sign(
            packet.site_code,
            packet.proposal_code,
            packet.metric_type,
            packet.value,
            packet.iso_timestamp,
        ),
        packet.signature_hmac,
    )


def audit_and_alert(project):
    """Audit + publication SSE. L'anomalie est enregistrée par `detect_and_record`."""
    result = services.audit_proposal(project.code)
    if not result.get("is_anomaly"):
        return None
    services.emit_event(
        project.municipality.code,
        "anomaly",
        {"project": project.code, **result},
    )
    return result


def trigger_agent(project, source="GRPC_ALERT"):
    thread = "grpc-" + uuid.uuid4().hex[:8]
    try:
        services.run_agent_loop(
            "", source, thread, project.code, project.municipality.code
        )
    except Exception as exc:  # l'ingestion ne doit jamais mourir sur l'agent
        print("agent error:", exc)
    return thread


class Service(rpc.WorksProgressServiceServicer):
    def StreamProgress(self, request_iterator, context):
        cache, readings, accepted = {}, [], 0

        for packet in request_iterator:
            if not verify(packet):
                continue
            project = cache.get(packet.proposal_code)
            if project is None:
                project = (
                    Project.objects.select_related("municipality")
                    .filter(code=packet.proposal_code)
                    .first()
                )
                if project is None:
                    continue
                cache[packet.proposal_code] = project

            readings.append(
                Reading(
                    project=project,
                    timestamp=parse_datetime(packet.iso_timestamp) or timezone.now(),
                    metric_type=packet.metric_type,
                    value=float(packet.value),
                    photo_hash=packet.photo_hash,
                )
            )
            if packet.metric_type == "SPEND":
                project.disbursed_pct = float(packet.value)
            accepted += 1

        Reading.objects.bulk_create(readings, batch_size=1000)

        triggered, thread = False, ""
        for project in cache.values():
            project.save(update_fields=["disbursed_pct"])
            result = audit_and_alert(project)
            if result and result.get("severity") == "CRITICAL":
                triggered, thread = True, trigger_agent(project)

        return pb.IngestAck(
            accepted_count=accepted,
            anomaly_triggered=triggered,
            agent_thread_id=thread,
        )

    def AuditMilestone(self, request, context):
        project = (
            Project.objects.select_related("municipality")
            .filter(code=request.proposal_code)
            .first()
        )
        if project is None:
            return pb.AuditResponse(status="NOT_FOUND")

        thread = trigger_agent(project, "SCHEDULED_AUDIT")
        run = AgentRun.objects.filter(thread_id=thread).first()
        ledger = LedgerEntry.objects.filter(payload__thread_id=thread).first()
        if run is None:
            status = "ERROR"
        elif ledger is not None:
            status = "SETTLED"
        else:
            status = "ESCALATED"
        return pb.AuditResponse(
            status=status,
            tx_hash=ledger.tx_hash if ledger else "",
            thread_id=thread,
        )


def serve(port=50051):
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=8))
    rpc.add_WorksProgressServiceServicer_to_server(Service(), server)
    server.add_insecure_port(f"[::]:{port}")
    server.start()
    print("gRPC listening on", port)
    server.wait_for_termination()


if __name__ == "__main__":
    serve()
