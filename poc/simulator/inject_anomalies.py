"""Injection d'anomalies déterministe + envoi one-shot pour la démo."""
import argparse
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "grpc_service" / "generated"))

from simulator.signing import sign  # noqa: E402


def pick_anomalies(codes, n, seed=42):
    """Retourne {code: heure_de_gel} — mêmes codes à chaque exécution."""
    rnd = random.Random(seed)
    return {c: rnd.randint(3 * 24 + 10, 5 * 24 + 10) for c in rnd.sample(list(codes), n)}


def send_one_shot(code, progress, disbursed, target="localhost:50051"):
    import grpc
    from datetime import datetime, timezone

    import works_progress_pb2 as pb
    import works_progress_pb2_grpc as rpc

    ts = datetime.now(timezone.utc).isoformat()
    site = "SITE-" + code[-4:]
    packets = []
    for metric, value in (("PROGRESS", progress), ("SPEND", disbursed)):
        packets.append(
            pb.ProgressPacket(
                site_code=site,
                proposal_code=code,
                metric_type=metric,
                value=value,
                photo_hash="",
                geo_hash="",
                iso_timestamp=ts,
                signature_hmac=sign(site, code, metric, value, ts),
            )
        )
    stub = rpc.WorksProgressServiceStub(grpc.insecure_channel(target))
    return stub.StreamProgress(iter(packets))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", required=True)
    parser.add_argument("--progress", type=float, default=6)
    parser.add_argument("--disbursed", type=float, default=30)
    parser.add_argument("--target", default="localhost:50051")
    args = parser.parse_args()
    ack = send_one_shot(args.project, args.progress, args.disbursed, args.target)
    print(
        "accepted", ack.accepted_count,
        "anomaly", ack.anomaly_triggered,
        "thread", ack.agent_thread_id,
    )
