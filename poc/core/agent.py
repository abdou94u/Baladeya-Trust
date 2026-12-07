"""Boucle agent LangGraph du PoC : 7 nœuds, un cycle de correction, trace complète."""
import operator
import uuid
from typing import Annotated, TypedDict

from django.conf import settings
from django.utils import timezone
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, StateGraph

from . import llm, services
from .models import AgentRun, Project
from skills.darja_clusterer import DarjaProposalClustererSkill
from skills.quadratic_funding import QuadraticFundingMathSkill
from skills.zk_residency_voter import ZKSoulboundResidencyVoterSkill

KEYWORDS = {
    "voirie": ["route", "tari9", "rue", "trottoir", "nid-de-poule"],
    "education": ["école", "ecole", "madrasa", "classe"],
    "eclairage": ["éclairage", "eclairage", "lampe", "lumière", "lumiere"],
    "dechets": ["déchet", "dechet", "poubelle", "ordure"],
    "eau": ["eau", "ma", "fuite", "canalisation"],
}


class AgentState(TypedDict, total=False):
    thread_id: str
    text: str
    project_code: str
    trigger: str
    municipality_code: str
    intent: dict
    budget: dict
    ml: dict
    qf: dict
    zk: dict
    policy_ok: bool
    reason: str
    reason_code: str
    ledger: dict
    retries: int
    steps: Annotated[list, operator.add]


def _step(name: str, **data) -> dict:
    return {"steps": [{"node": name, "at": timezone.now().isoformat(timespec="seconds"), **data}]}


def intake(state: AgentState) -> dict:
    text = state.get("text") or ""
    llm_result = llm.classify(text)

    try:
        cluster = DarjaProposalClustererSkill().run(
            text, state.get("municipality_code") or "KAS"
        )
    except Exception:
        cluster = {
            "category": "autre",
            "cluster_id": "",
            "is_duplicate": False,
            "similarity": 0.0,
        }

    if llm_result:
        category, source = llm_result["category"], "llm"
    elif cluster["category"] != "autre":
        category, source = cluster["category"], "skill"
    else:
        lowered = text.lower()
        category = next(
            (cat for cat, words in KEYWORDS.items() if any(w in lowered for w in words)), "voirie"
        )
        source = "rules"

    return {
        "intent": {
            "category": category,
            "text": text,
            "source": source,
            "cluster_id": cluster["cluster_id"],
            "is_duplicate": cluster["is_duplicate"],
            "similarity": cluster["similarity"],
        },
        **_step(
            "intake",
            category=category,
            source=source,
            cluster_id=cluster["cluster_id"],
            duplicate=cluster["is_duplicate"],
        ),
    }


def _residency_check(project: Project) -> dict:
    """Vérifie la preuve Merkle du premier votant (démo ZK dans la boucle)."""
    contribution = (
        project.contributions.select_related("citizen__municipality")
        .order_by("id")
        .first()
    )
    if contribution is None:
        return {"residency_ok": False, "reason": "aucun votant"}
    try:
        from blockchain.registry import build_registry

        levels = build_registry()
        return ZKSoulboundResidencyVoterSkill().run(
            contribution.citizen.secret,
            contribution.citizen.municipality.code,
            project.id,
            levels,
        )
    except Exception as exc:
        return {"residency_ok": False, "reason": str(exc)}


def context(state: AgentState) -> dict:
    project = Project.objects.select_related("municipality").get(code=state["project_code"])
    amounts = [float(c.amount_tnd) for c in project.contributions.all()]
    envelope = services.envelope_for(project)

    qf_skill = QuadraticFundingMathSkill().run(
        {str(index): amount for index, amount in enumerate(amounts)}, envelope
    )
    matching_raw = round(qf_skill["raw_millimes"] / 1000, 3)
    matching = round(qf_skill["matching_millimes"] / 1000, 3)
    total = round(sum(amounts), 2)
    biggest = max(amounts) if amounts else 0.0
    sybil = bool(amounts) and len(amounts) >= 3 and biggest > 0.7 * total
    zk = _residency_check(project)

    return {
        "budget": {
            "project": project.code,
            "municipality": project.municipality.code,
            "envelope": envelope,
            "contributed": total,
            "sybil_suspected": sybil,
            "zk_residency": zk.get("residency_ok", False),
        },
        "qf": {
            "matching": matching,
            "matching_raw": matching_raw,
            "envelope": envelope,
            "contributors": len(amounts),
            "contributed": total,
            "capped": qf_skill["capped"],
        },
        "zk": zk,
        **_step(
            "context",
            envelope=envelope,
            contributed=total,
            matching=matching,
            matching_raw=matching_raw,
            sybil=sybil,
            zk_residency=zk.get("residency_ok", False),
        ),
    }


def ml_verify(state: AgentState) -> dict:
    project = Project.objects.get(code=state["project_code"])
    result = services.detect_and_record(project)
    return {
        "ml": result,
        **_step(
            "ml_verify",
            lag_pct=result["lag_pct"],
            z_score=result["z_score"],
            is_anomaly=result["is_anomaly"],
        ),
    }


def policy_gate(state: AgentState) -> dict:
    ml = state["ml"]
    qf = state["qf"]
    budget = state["budget"]

    if ml["is_anomaly"]:
        ok, code = False, "LAG"
        reason = f"Retard {ml['lag_pct']}% > {settings.MAX_LAG_PCT}%"
    elif budget["sybil_suspected"]:
        ok, code = False, "SYBIL"
        reason = "Concentration de votes suspecte (sybil)"
    elif qf["matching_raw"] > qf["envelope"]:
        ok, code = False, "MATCHING"
        reason = (
            f"Matching brut {qf['matching_raw']} > enveloppe {qf['envelope']}"
        )
    else:
        ok, code = True, "OK"
        reason = "Quota et avancement conformes"

    return {
        "policy_ok": ok,
        "reason": reason,
        "reason_code": code,
        **_step("policy_gate", ok=ok, reason=reason, code=code),
    }


def replan(state: AgentState) -> dict:
    """Une seule correction possible : plafonner le matching.

    Un retard de chantier ne se corrige pas par un calcul : on escalade.
    """
    retries = state.get("retries", 0) + 1
    qf = dict(state["qf"])
    fixable = state.get("reason_code") == "MATCHING" and retries == 1

    if fixable:
        qf["matching"] = min(qf["matching"], qf["envelope"])
        qf["capped"] = True
        reason = "Correction automatique : matching plafonné, nouvelle tentative"
    else:
        cause = state.get("reason") or "motif inconnu"
        reason = f"{cause} -> escalade à l'auditeur municipal"

    explanation = llm.explain(
        {
            "decision": reason,
            "projet": state.get("project_code"),
            "retard_pct": state.get("ml", {}).get("lag_pct"),
            "matching": qf.get("matching"),
            "enveloppe": qf.get("envelope"),
        }
    )

    return {
        "retries": retries,
        "qf": qf,
        "policy_ok": fixable,
        "reason": reason,
        **_step(
            "replan",
            retry=retries,
            escalated=not fixable,
            fixable=fixable,
            explanation=explanation,
        ),
    }


def settle(state: AgentState) -> dict:
    project = Project.objects.get(code=state["project_code"])
    payload = {
        "project": project.code,
        "municipality": project.municipality.code,
        "matching_tnd": state["qf"]["matching"],
        "envelope_tnd": state["qf"]["envelope"],
        "lag_pct": state["ml"]["lag_pct"],
        "thread_id": state["thread_id"],
        "trigger": state.get("trigger", "MANUAL"),
        "residency_ok": state.get("budget", {}).get("zk_residency", False),
    }
    ledger = services.anchor(payload)
    project.status = Project.Status.FUNDED
    project.save(update_fields=["status"])
    services.emit_event(
        project.municipality.code,
        "settle",
        {
            "project": project.code,
            "matching_tnd": state["qf"]["matching"],
            "tx_hash": ledger["tx_hash"],
            "on_chain": ledger.get("on_chain", False),
            "thread_id": state["thread_id"],
        },
    )
    return {
        "ledger": ledger,
        "reason": "Tranche ancrée : conformité prouvée",
        **_step("settle", tx_hash=ledger["tx_hash"], commitment=ledger["commitment"]),
    }


def _after_policy(state: AgentState) -> str:
    return "ok" if state.get("policy_ok") else "violation"


def _after_replan(state: AgentState) -> str:
    return "settle" if state.get("policy_ok") else "end"


def build_graph():
    graph = StateGraph(AgentState)
    graph.add_node("intake", intake)
    graph.add_node("context", context)
    graph.add_node("ml_verify", ml_verify)
    graph.add_node("policy_gate", policy_gate)
    graph.add_node("replan", replan)
    graph.add_node("settle", settle)

    graph.set_entry_point("intake")
    graph.add_edge("intake", "context")
    graph.add_edge("context", "ml_verify")
    graph.add_edge("ml_verify", "policy_gate")
    graph.add_conditional_edges(
        "policy_gate", _after_policy, {"ok": "settle", "violation": "replan"}
    )
    graph.add_conditional_edges("replan", _after_replan, {"settle": "settle", "end": END})
    graph.add_edge("settle", END)
    return graph.compile(checkpointer=MemorySaver())


GRAPH = build_graph()


def run_agent(
    text: str,
    project_code: str,
    thread_id: str | None = None,
    trigger: str = "MANUAL",
    municipality_code: str | None = None,
) -> dict:
    thread_id = thread_id or uuid.uuid4().hex[:12]
    initial = {
        "thread_id": thread_id,
        "text": text,
        "project_code": project_code,
        "trigger": trigger,
        "municipality_code": municipality_code,
        "retries": 0,
        "steps": [],
    }
    result = GRAPH.invoke(initial, {"configurable": {"thread_id": thread_id}, "recursion_limit": 25})

    confidence = 0.9 if result.get("policy_ok") and result.get("retries", 0) == 0 else 0.65
    run = AgentRun.objects.create(
        thread_id=thread_id,
        trigger=trigger,
        input_text=text,
        project_code=project_code,
        steps=result.get("steps", []),
        recommendation=result.get("reason", ""),
        confidence=confidence,
    )
    return {
        "thread_id": run.thread_id,
        "project_code": project_code,
        "steps": run.steps,
        "recommendation": run.recommendation,
        "confidence": run.confidence,
        "policy_ok": result.get("policy_ok", False),
        "ml": result.get("ml", {}),
        "qf": result.get("qf", {}),
        "zk": result.get("zk", {}),
        "ledger": result.get("ledger", {}),
    }
