"""Logique métier du PoC : QF, nullifier, détection, registre."""
import hashlib
import json
import math
import statistics

from django.conf import settings
from django.utils import timezone

from .models import Anomaly, Contribution, LedgerEntry, Municipality, Project, Reading


# ---------------------------------------------------------------- financement
def publish_registry_root() -> str:
    """Recalcule la racine Merkle des citoyens et la publie sur les communes.

    Appelée après toute inscription : la racine stockée doit toujours
    correspondre à l'arbre réel, sinon la preuve de résidence devient fausse.
    """
    from blockchain.registry import registry_root_hex

    root = registry_root_hex().removeprefix("0x")
    Municipality.objects.update(registry_root=root)
    return root


def qf_raw_millimes(amounts_millimes: list[int]) -> int:
    """Matching brut en millimes : (Σ √c_i)² − Σ c_i, jamais négatif.

    Le guide teste explicitement 3 × 1 TND → 5 649 millimes et
    1 × 3 TND → 0 (une seule contribution ne crée aucun effet quadratique).
    """
    millimes = [int(m) for m in amounts_millimes if int(m) > 0]
    if not millimes:
        return 0
    root_sum = sum(math.isqrt(m) for m in millimes)
    return max(0, root_sum * root_sum - sum(millimes))


def _qf_raw_millimes(amounts_tnd: list[float]) -> int:
    return qf_raw_millimes([int(round(float(a) * 1000)) for a in amounts_tnd])


def qf_matching_millimes(
    contributions_millimes: list[int], envelope_millimes: int
) -> tuple[int, bool]:
    """Version millimes utilisée par les skills et le serveur MCP.

    Retourne (matching versé, plafonné ?).
    """
    raw = qf_raw_millimes(contributions_millimes)
    envelope = max(0, int(envelope_millimes))
    return min(raw, envelope), raw > envelope


def normalize_matchings(matchings: list[int], budget_millimes: int) -> list[int]:
    """Ramène un vecteur de matchings dans un budget global, au prorata.

    Utilisé quand plusieurs projets se partagent l'enveloppe municipale.
    """
    budget = max(0, int(budget_millimes))
    values = [max(0, int(m)) for m in matchings]
    total = sum(values)
    if total <= budget:
        return values
    if total == 0:
        return [0 for _ in values]
    scaled = [value * budget // total for value in values]
    remainder = budget - sum(scaled)
    order = sorted(range(len(values)), key=lambda i: values[i], reverse=True)
    for i in order[:remainder]:
        scaled[i] += 1
    return scaled


def qf_matching_raw(amounts_tnd: list[float]) -> float:
    """Matching avant plafonnement : c'est lui que la politique compare."""
    return round(_qf_raw_millimes(amounts_tnd) / 1000, 3)


def qf_matching(amounts_tnd: list[float], envelope_tnd: float) -> float:
    """Matching effectivement versé : brut, plafonné par l'enveloppe du projet."""
    raw = _qf_raw_millimes(amounts_tnd)
    return round(min(raw, int(round(float(envelope_tnd) * 1000))) / 1000, 3)


def envelope_for(project: Project) -> float:
    """Plafond de matching d'un projet.

    Deux limites, on garde la plus basse :
      * 15 % du budget annuel de la municipalité ;
      * 50 % du coût du projet (la ville ne paie jamais plus que le chantier).
    """
    budget_cap = float(project.municipality.annual_budget_tnd) * settings.MATCHING_ENVELOPE_RATIO
    cost_cap = float(project.estimated_cost_tnd) * settings.MATCHING_COST_CAP_RATIO
    return round(min(budget_cap, cost_cap), 2)


def municipality_budget(code: str) -> dict:
    """Enveloppe annuelle, consommée et disponible, par catégorie (TND).

    Utilisée par la ressource MCP et par l'écran « Mon profil ».
    """
    municipality = Municipality.objects.get(code=code)
    consumed, by_category = 0.0, {}
    for project in municipality.projects.all():
        spent = float(project.estimated_cost_tnd) * float(project.disbursed_pct) / 100
        consumed += spent
        by_category[project.category] = by_category.get(project.category, 0.0) + spent
    annual = float(municipality.annual_budget_tnd)
    return {
        "code": code,
        "name": municipality.name,
        "governorate": municipality.governorate,
        "annual_tnd": annual,
        "consumed_tnd": round(consumed, 2),
        "available_tnd": round(annual - consumed, 2),
        "by_category": {k: round(v, 2) for k, v in by_category.items()},
    }


# ------------------------------------------------------------------- anti-sybil
def make_nullifier(secret: str, project_id, election_id: str = "BALADIYA-2026") -> str:
    """Nullifier keccak, compatible avec l'arbre de Merkle et le contrat."""
    from blockchain.zk import merkle

    return "0x" + merkle.nullifier(secret, project_id, election_id).hex()


# --------------------------------------------------------------- détection ML
def detect(project: Project) -> dict:
    """Rolling z-score + écart avancement/décaissement (seuils du PDF)."""
    values = list(
        project.readings.filter(metric_type=Reading.Metric.PROGRESS)
        .order_by("timestamp")
        .values_list("value", flat=True)
    )
    progress = values[-1] if values else 0.0
    lag = max(0.0, float(project.disbursed_pct) - float(progress))

    z = 0.0
    if len(values) >= 6:
        deltas = [values[i] - values[i - 1] for i in range(1, len(values))]
        history, latest = deltas[:-1], deltas[-1]
        mean = statistics.fmean(history)
        std = statistics.pstdev(history) or 1e-6
        z = (latest - mean) / std

    is_anomaly = lag > settings.MAX_LAG_PCT or abs(z) > settings.MAX_ZSCORE
    if lag > settings.MAX_LAG_PCT:
        severity, kind = "CRITICAL", "PROGRESS_LAG"
    elif abs(z) > settings.MAX_ZSCORE:
        severity, kind = "MEDIUM", "TELEMETRY_DRIFT"
    else:
        severity, kind = "LOW", "NONE"

    return {
        "project": project.code,
        "progress_pct": round(progress, 2),
        "disbursed_pct": round(float(project.disbursed_pct), 2),
        "lag_pct": round(lag, 2),
        "z_score": round(z, 2),
        "is_anomaly": is_anomaly,
        "severity": severity,
        "anomaly_type": kind,
    }


def detect_and_record(project: Project) -> dict:
    """Applique les règles, puis ajoute le score du modèle comme corroboration."""
    result = detect(project)

    model_score = -1.0
    try:
        from . import ml  # import tardif : évite de charger scikit-learn au démarrage

        model_score = ml.score(project)
        result["model_score"] = model_score
        result["model_flag"] = model_score > 0
    except Exception:  # modèle indisponible : les règles suffisent
        result["model_score"] = -1.0
        result["model_flag"] = False

    if result["is_anomaly"]:
        Anomaly.objects.create(
            project=project,
            anomaly_type=result["anomaly_type"],
            severity=result["severity"],
            score=result["z_score"],
            model_score=model_score,
            method="RULES+IF" if model_score >= 0 else "RULES",
            lag_pct=result["lag_pct"],
            details=result,
        )
        if result["severity"] == "CRITICAL":
            project.status = Project.Status.BLOCKED
            project.save(update_fields=["status"])
        emit_event(
            project.municipality.code,
            "anomaly",
            {
                "project": project.code,
                "severity": result["severity"],
                "type": result["anomaly_type"],
                "lag_pct": result["lag_pct"],
                "z_score": result["z_score"],
            },
        )
    return result


# --------------------------------------------------------------------- registre
def proposal_id(code: str) -> int:
    """Identifiant uint256 stable d'un projet pour le contrat."""
    from eth_utils import keccak

    return int.from_bytes(keccak(text=code)[:8], "big")


def anchor(payload: dict) -> dict:
    """Ancre une entrée dans la chaîne locale et, si possible, on-chain.

    Le commitment est un keccak (même famille que le contrat et le Merkle).
    Si un nœud EVM est configuré (WEB3_RPC_URL + TREASURY_ADDRESS), le
    `tx_hash` retourné est celui d'une vraie transaction ; sinon il reste
    déterministe et vérifiable localement.
    """
    from eth_utils import keccak

    last = LedgerEntry.objects.order_by("-index").first()
    prev = last.commitment if last else "0" * 64
    body = json.dumps(payload, sort_keys=True, default=str)
    commitment = keccak(text=prev + body).hex()
    tx_hash = "0x" + keccak(text="tx|" + commitment).hex()
    on_chain = False

    try:
        from blockchain import anvil

        if anvil.available():
            code = payload.get("project") or payload.get("proposal_code") or ""
            amount = int(round(float(payload.get("matching_tnd", 0)) * 1000))
            tx_hash = anvil.record_tranche(proposal_id(code), commitment, amount)
            on_chain = True
    except Exception:
        # La démo doit continuer même sans Anvil : on garde le hash local.
        on_chain = False

    entry = LedgerEntry.objects.create(
        index=(last.index + 1) if last else 0,
        prev_hash=prev,
        commitment=commitment,
        payload=payload,
        tx_hash=tx_hash,
    )
    return {
        "index": entry.index,
        "commitment": commitment,
        "tx_hash": tx_hash,
        "on_chain": on_chain,
        "anchored_at": timezone.now().isoformat(),
    }


def blockchain_status() -> dict:
    """État réel du nœud EVM et du contrat (sans jamais inventer un reçu)."""
    from blockchain import anvil

    info = {
        "rpc_url": anvil.RPC_URL,
        "chain_id": anvil.CHAIN_ID,
        "contract_address": anvil.address(),
        "abi_loaded": bool(anvil.ABI),
        "available": False,
    }
    if not info["contract_address"] or not info["abi_loaded"]:
        info["reason"] = "Contrat non déployé (blockchain/deployed.json absent)."
        return info
    try:
        w3, _ = anvil.contract()
        if not w3.is_connected():
            info["reason"] = "Nœud EVM injoignable."
            return info
        info["available"] = True
        info["block_number"] = int(w3.eth.block_number)
        info["chain_id"] = int(w3.eth.chain_id)
    except Exception as exc:
        info["reason"] = str(exc)
    return info


def transaction_receipt(tx_hash: str) -> dict:
    """Lit un reçu réel ; renvoie CONFIRMED seulement si `status == 1`."""
    from blockchain import anvil

    base = {
        "tx_hash": tx_hash,
        "chain_id": anvil.CHAIN_ID,
        "contract_address": anvil.address(),
    }
    if not anvil.available():
        return {**base, "found": False, "reason": "Nœud EVM injoignable."}
    try:
        w3, _ = anvil.contract()
        receipt = w3.eth.get_transaction_receipt(tx_hash)
        return {
            **base,
            "found": True,
            "status": "CONFIRMED" if receipt.status == 1 else "FAILED",
            "block_number": int(receipt.blockNumber),
        }
    except Exception as exc:
        return {**base, "found": False, "reason": str(exc)}


def verify_chain() -> dict:
    """Recalcule la chaîne : toute modification d'une entrée la casse."""
    from eth_utils import keccak

    prev = "0" * 64
    entries = list(LedgerEntry.objects.order_by("index"))
    for entry in entries:
        body = json.dumps(entry.payload, sort_keys=True, default=str)
        expected = keccak(text=prev + body).hex()
        if entry.prev_hash != prev or entry.commitment != expected:
            return {"valid": False, "broken_at": entry.index, "checked": entry.index + 1}
        prev = entry.commitment
    return {"valid": True, "entries": len(entries)}


# --------------------------------------------------- helpers du guide (Phase 9)
def lag_pct(project: Project) -> float:
    """Écart entre l'argent décaissé et l'avancement réel, en points."""
    progress = (
        project.readings.filter(metric_type=Reading.Metric.PROGRESS)
        .order_by("-timestamp")
        .values_list("value", flat=True)
        .first()
        or 0.0
    )
    return round(max(0.0, float(project.disbursed_pct) - float(progress)), 2)


def project_info(code: str) -> dict:
    project = Project.objects.select_related("municipality").get(code=code)
    return {
        "id": project.id,
        "code": project.code,
        "municipality": project.municipality.code,
        "category": project.category,
        "cost_millimes": int(round(float(project.estimated_cost_tnd) * 1000)),
        "disbursed_pct": float(project.disbursed_pct),
        "votes_millimes": [
            int(round(float(amount) * 1000))
            for amount in project.contributions.values_list("amount_tnd", flat=True)
        ],
    }


def audit_proposal(code: str) -> dict:
    """Audit d'un projet : règles 20 %/z-score + corroboration IsolationForest."""
    project = Project.objects.select_related("municipality").get(code=code)
    result = detect_and_record(project)
    result["score"] = result.get("z_score", 0.0)
    return result


def emit_event(municipality_code: str, event_type: str, payload: dict) -> None:
    """Publie un événement SSE + notifie n8n (best-effort).

    Le broker ne doit jamais casser un ingest gRPC, et n8n peut être absent.
    """
    try:
        from realtime.broker import publish

        publish(municipality_code, event_type, payload)
    except Exception:
        pass

    url = getattr(settings, "N8N_WEBHOOK_URL", "")
    if url:
        import threading
        import urllib.request

        def post():
            try:
                body = json.dumps(
                    {
                        "municipality": municipality_code,
                        "event": event_type,
                        "payload": payload,
                    },
                    default=str,
                ).encode()
                request = urllib.request.Request(
                    url, data=body, headers={"Content-Type": "application/json"}
                )
                urllib.request.urlopen(request, timeout=2).read()
            except Exception:
                pass

        threading.Thread(target=post, daemon=True).start()


def run_agent_loop(
    text: str,
    source: str,
    thread_id: str,
    project_code: str,
    municipality_code: str | None = None,
) -> dict:
    """Point d'entrée unique pour gRPC / n8n / REST."""
    from .agent import run_agent

    return run_agent(
        text or "",
        project_code,
        thread_id=thread_id,
        trigger=source,
        municipality_code=municipality_code,
    )


def voter_secrets(code: str, limit: int = 5) -> list[dict]:
    rows = (
        Contribution.objects.filter(project__code=code)
        .select_related("citizen__municipality")[:limit]
    )
    return [
        {
            "secret": row.citizen.secret,
            "municipality": row.citizen.municipality.code,
            "nullifier": row.nullifier,
        }
        for row in rows
    ]


def count_duplicate_nullifiers(code: str) -> int:
    from django.db.models import Count

    return (
        Contribution.objects.filter(project__code=code)
        .values("nullifier")
        .annotate(n=Count("id"))
        .filter(n__gt=1)
        .count()
    )


def save_execution(thread_id: str, **fields) -> "AgentRun":
    allowed = {
        key: value
        for key, value in fields.items()
        if key in {"trigger", "input_text", "project_code", "steps", "recommendation", "confidence"}
    }
    run = AgentRun.objects.filter(thread_id=thread_id).order_by("id").first()
    if run is None:
        return AgentRun.objects.create(thread_id=thread_id, **allowed)
    for key, value in allowed.items():
        setattr(run, key, value)
    run.save(update_fields=list(allowed) or None)
    return run


def create_proposal_from_intent(intent: dict, author=None) -> Project:
    import uuid

    municipality = Municipality.objects.get(code=intent["municipality"])
    return Project.objects.create(
        code="PROP-" + uuid.uuid4().hex[:8].upper(),
        municipality=municipality,
        category=intent.get("category", "autre"),
        title_darja=intent.get("text", ""),
        title_fr=intent.get("title_fr", ""),
        estimated_cost_tnd=intent.get("cost_estimate", 0),
    )


def list_cluster_texts(municipality_code: str) -> list[tuple[str, str]]:
    return list(
        Project.objects.filter(municipality__code=municipality_code).values_list(
            "category", "title_darja"
        )
    )

