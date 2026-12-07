"""Génère 7 jours de télémétrie avec profil diurne et saisonnalité hebdomadaire.

    python simulator/generate_telemetry.py --days 7 --inject 5 --seed 42 --send localhost:50051
"""
import argparse
import hashlib
import math
import random
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "grpc_service" / "generated"))

from simulator.inject_anomalies import pick_anomalies  # noqa: E402
from simulator.signing import sign  # noqa: E402

BASE = datetime(2026, 11, 24, tzinfo=timezone.utc)


def generate(codes, days=7, seed=42, inject=0):
    rnd = random.Random(seed)
    frozen_at = pick_anomalies(codes, inject, seed) if inject else {}
    rows = []
    for code in codes:
        progress, rate, extra = 0.0, 0.714 * rnd.uniform(0.9, 1.1), 0.0
        for hour in range(days * 24):
            ts = BASE + timedelta(hours=hour)
            frozen = code in frozen_at and hour >= frozen_at[code]
            if frozen and hour == frozen_at[code]:
                extra = 24.0  # une tranche est payée mais le chantier s'arrête
            if 6 <= ts.hour < 18 and not frozen:
                progress += max(
                    0.0,
                    rate * (1 + 0.1 * math.sin(2 * math.pi * hour / 168))
                    + rnd.gauss(0, 0.05),
                )
            photo = hashlib.sha256(
                (code + ("stale" if frozen else str(hour))).encode()
            ).hexdigest()
            rows.append(
                {
                    "code": code,
                    "ts": ts,
                    "progress": round(progress, 3),
                    "spend_pct": round(min(100.0, progress + 3 + extra), 3),
                    "photo_hash": photo,
                    "label": int(frozen),
                }
            )
    return rows, frozen_at


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--days", type=int, default=7)
    parser.add_argument("--inject", type=int, default=5)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--send", default="")
    args = parser.parse_args()

    codes = [f"PROP-{i:04d}" for i in range(1, 21)]
    rows, frozen = generate(codes, args.days, args.seed, args.inject)
    print(len(rows), "rows;", "anomalous projects:", sorted(frozen))

    if args.send:
        import grpc
        import works_progress_pb2 as pb
        import works_progress_pb2_grpc as rpc

        def stream():
            for row in rows:
                ts = row["ts"].isoformat()
                site = "SITE-" + row["code"][-4:]
                for metric, value in (
                    ("PROGRESS", row["progress"]),
                    ("SPEND", row["spend_pct"]),
                ):
                    yield pb.ProgressPacket(
                        site_code=site,
                        proposal_code=row["code"],
                        metric_type=metric,
                        value=value,
                        photo_hash=row["photo_hash"],
                        geo_hash="",
                        iso_timestamp=ts,
                        signature_hmac=sign(site, row["code"], metric, value, ts),
                    )

        ack = rpc.WorksProgressServiceStub(
            grpc.insecure_channel(args.send)
        ).StreamProgress(stream())
        print("accepted", ack.accepted_count, "anomaly", ack.anomaly_triggered)
