"""Client Ollama minimal : catégorisation d'intention et explication en français.

Aucune clé API, aucun paquet en plus : `urllib` + HTTP local.
Si Ollama est absent, lent, ou renvoie autre chose que du JSON valide,
on retombe **silencieusement** sur les règles déterministes. La démo ne
peut donc jamais casser à cause du modèle.
"""
import json
import time
import urllib.request

from django.conf import settings

CATEGORIES = ("voirie", "education", "eclairage", "dechets", "eau")

_STATUS = {"checked_at": 0.0, "ok": False}


def available() -> bool:
    """Ping /api/tags, mémorisé 30 s pour ne pas ralentir chaque appel."""
    if not getattr(settings, "POC_LLM", False):
        return False
    now = time.monotonic()
    if now - _STATUS["checked_at"] < 30:
        return _STATUS["ok"]
    try:
        with urllib.request.urlopen(f"{settings.OLLAMA_HOST}/api/tags", timeout=1.5) as resp:
            _STATUS["ok"] = resp.status == 200
    except Exception:
        _STATUS["ok"] = False
    _STATUS["checked_at"] = now
    return _STATUS["ok"]


def reset_status_cache() -> None:
    _STATUS["checked_at"] = 0.0
    _STATUS["ok"] = False


def _generate(prompt: str, schema: dict | None = None, timeout: float = 25.0) -> str | None:
    payload = {
        "model": settings.POC_LLM_MODEL,
        "prompt": prompt,
        "stream": False,
        "options": {"temperature": 0, "num_predict": 60, "seed": 42},
        "keep_alive": "10m",
    }
    if schema:
        payload["format"] = schema

    request = urllib.request.Request(
        f"{settings.OLLAMA_HOST}/api/generate",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as resp:
            body = json.loads(resp.read().decode())
        return (body.get("response") or "").strip()
    except Exception:
        return None


def classify(text: str) -> dict | None:
    """Retourne {"category": ..., "source": "llm"} ou None si le LLM échoue."""
    if not text or not text.strip() or not available():
        return None

    prompt = (
        "Tu classes une demande d'un citoyen tunisien dans UNE catégorie.\n"
        f"Catégories autorisées : {', '.join(CATEGORIES)}.\n"
        f"Demande : {text[:400]}\n"
        'Réponds uniquement en JSON : {"category": "..."}'
    )
    raw = _generate(
        prompt,
        schema={
            "type": "object",
            "properties": {"category": {"type": "string", "enum": list(CATEGORIES)}},
            "required": ["category"],
        },
    )
    if not raw:
        return None
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return None

    category = str(data.get("category", "")).strip().lower()
    if category not in CATEGORIES:
        return None
    return {"category": category, "source": "llm"}


def explain(facts: dict) -> str | None:
    """Une phrase d'explication pour l'auditeur, ou None."""
    if not available():
        return None

    prompt = (
        "Tu es l'agent d'audit d'une municipalité tunisienne. "
        "Explique la décision en UNE phrase claire, en français, maximum 25 mots, "
        "en commençant par « L'agent refuse » ou « L'agent paie » selon le cas. "
        "Ne promets aucun paiement.\n"
        f"Faits : {json.dumps(facts, ensure_ascii=False)}"
    )
    text = _generate(prompt, timeout=25.0)
    if not text:
        return None
    return " ".join(text.split())[:220]


def warmup() -> dict:
    """Charge le modèle en mémoire : à lancer avant la démonstration."""
    started = time.time()
    ok = _generate("Réponds uniquement par le mot OK.", timeout=120.0) is not None
    return {"ok": ok, "seconds": round(time.time() - started, 1)}


def status() -> dict:
    return {
        "enabled": bool(getattr(settings, "POC_LLM", False)),
        "reachable": available(),
        "host": settings.OLLAMA_HOST,
        "model": settings.POC_LLM_MODEL,
    }
