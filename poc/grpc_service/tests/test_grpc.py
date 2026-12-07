"""Tests gRPC sans réseau : on appelle directement le servicer."""
from datetime import datetime, timedelta, timezone

from core.models import Project, Reading
from core.tests import BaseTestCase, make_municipality, make_project

from grpc_service import server  # ajoute generated/ au sys.path

import works_progress_pb2 as pb  # noqa: E402


def packet(code, metric, value, ts, signature=None):
    site = "SITE-" + code[-4:]
    return pb.ProgressPacket(
        site_code=site,
        proposal_code=code,
        metric_type=metric,
        value=value,
        photo_hash="a" * 64,
        geo_hash="",
        iso_timestamp=ts,
        signature_hmac=signature or server.sign(site, code, metric, value, ts),
    )


class GrpcTelemetryTests(BaseTestCase):
    def setUp(self):
        self.municipality = make_municipality()
        self.project = make_project(
            code="PROP-0001", municipality=self.municipality, disbursed=20.0, progress=72.0
        )
        self.ts = (
            datetime.now(timezone.utc) + timedelta(minutes=1)
        ).isoformat()

    def test_signed_packets_are_ingested(self):
        packets = [
            packet(self.project.code, "PROGRESS", 75.0, self.ts),
            packet(self.project.code, "SPEND", 22.0, self.ts),
        ]
        ack = server.Service().StreamProgress(iter(packets), None)
        self.assertEqual(ack.accepted_count, 2)
        self.assertFalse(ack.anomaly_triggered)
        self.assertEqual(
            Reading.objects.filter(project=self.project, value=75.0).count(), 1
        )
        self.project.refresh_from_db()
        self.assertEqual(self.project.disbursed_pct, 22.0)

    def test_bad_signature_is_rejected(self):
        packets = [
            packet(self.project.code, "PROGRESS", 75.0, self.ts, signature="deadbeef"),
            packet(self.project.code, "SPEND", 22.0, self.ts),
        ]
        ack = server.Service().StreamProgress(iter(packets), None)
        self.assertEqual(ack.accepted_count, 1)
        self.assertEqual(Reading.objects.filter(value=75.0).count(), 0)

    def test_lagging_packet_triggers_anomaly_and_agent(self):
        packets = [
            packet(self.project.code, "PROGRESS", 6.0, self.ts),
            packet(self.project.code, "SPEND", 30.0, self.ts),
        ]
        ack = server.Service().StreamProgress(iter(packets), None)
        self.assertTrue(ack.anomaly_triggered)
        self.assertTrue(ack.agent_thread_id.startswith("grpc-"))
        self.project.refresh_from_db()
        self.assertEqual(self.project.status, Project.Status.BLOCKED)

    def test_generator_is_deterministic(self):
        from simulator.generate_telemetry import generate

        first, frozen_a = generate(["PROP-0001", "PROP-0002"], days=1, seed=42, inject=1)
        second, frozen_b = generate(["PROP-0001", "PROP-0002"], days=1, seed=42, inject=1)
        self.assertEqual(first, second)
        self.assertEqual(frozen_a, frozen_b)
