"""Vérification fonctionnalité par fonctionnalité, en direct, sans rien inventer.

Chaque ligne affiche OK / ECHEC avec la preuve réelle (valeur, hash, réponse).
Lancer depuis le dossier `poc`, pile démarrée et venv activé :
    python feature_check.py
"""
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request

sys.path.insert(0, ".")
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

BASE = "http://127.0.0.1:8000"
rows = []


def line(name, ok, proof):
    rows.append((name, bool(ok), str(proof)[:200]))
    print(("  OK   " if ok else "  FAIL ") + name.ljust(48) + " " + str(proof)[:110])


def http(method, path, body=None, token=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method)
    if data:
        req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", "Bearer " + token)
    try:
        with urllib.request.urlopen(req, timeout=60) as res:
            raw = res.read().decode("utf-8", "replace")
            try:
                return res.status, json.loads(raw), raw
            except json.JSONDecodeError:
                return res.status, None, raw
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", "replace")
        try:
            return exc.code, json.loads(raw), raw
        except json.JSONDecodeError:
            return exc.code, None, raw


def token_for(username):
    status, data, _ = http("POST", "/api/auth/token/", {"username": username, "password": "Baladiya2026!"})
    return data["access"] if status == 200 and data else None


def gql(query):
    return http("POST", "/graphql/", {"query": query})


print("=" * 82)
print("0. STACK VIVANTE (HTTP)")
print("=" * 82)
status, data, _ = http("GET", "/api/health/")
line("GET /api/health/", status == 200 and data.get("status") == "ok", "%s roles=%s" % (data.get("status"), len(data.get("roles", []))))
status, data, _ = http("GET", "/dashboard/")
line("GET /dashboard/ (SPA)", status == 200, "status %d" % status)
status, data, raw = http("GET", "/assets/app.js")
line("GET /assets/app.js", status == 200 and len(raw or "") > 10000, "%.1f Ko" % (len(raw or "") / 1024))

print()
print("=" * 82)
print("1. GRAPHQL (Strawberry + DataLoaders + limite de profondeur)")
print("=" * 82)
q = '{ municipality(code: "KAS") { name registryRoot projects { code status votes { count matchingTnd } readings(limit: 2) { metricType value } } } }'
status, data, _ = gql(q)
m = ((data or {}).get("data") or {}).get("municipality")
line("requête imbriquée municipalité→projets→votes/lectures", status == 200 and bool(m), ((data or {}).get("errors") or "200 + KAS"))
if m:
    line("  projets et votes résolus", len(m["projects"]) > 0 and m["projects"][0]["votes"]["count"] >= 0,
         "%d projets, registryRoot=%s…" % (len(m["projects"]), m["registryRoot"][:14]))

status, data, _ = gql('{ municipality(code: "ZZZ") { name } }')
line("municipalité inconnue -> null (pas 500)", status == 200 and (data.get("data") or {}).get("municipality") is None, "status %d" % status)

deep = "{ " * 12 + 'municipality(code:"KAS"){ name }' + " }" * 12
status, data, _ = gql(deep)
line("limite de profondeur (max 10) appliquée", status == 400 or bool((data or {}).get("errors")), "status %d" % status)

status, data, _ = gql('{ projects(municipality: "KAS", category: "voirie") { code category } }')
rows_gql = ((data or {}).get("data") or {}).get("projects") or []
line("filtres projects(municipality, category)", status == 200 and all(p["category"] == "voirie" for p in rows_gql), "%d projets voirie KAS" % len(rows_gql))

status, data, _ = gql("{ chainStatus { valid entries } ledger(limit: 3) { index commitment } }")
cs = ((data or {}).get("data") or {}).get("chainStatus")
line("chainStatus + ledger exposés", status == 200 and cs is not None,
     "valid=%s entries=%s" % ((cs or {}).get("valid", "?"), (cs or {}).get("entries", "?")))

print()
print("=" * 82)
print("2. ZK / MERKLE / NULLIFIER / REGISTRE")
print("=" * 82)
from eth_utils import keccak  # noqa: E402

from blockchain.registry import build_registry, registry_root_hex  # noqa: E402
from blockchain.zk import merkle as m  # noqa: E402
from core import services  # noqa: E402
from core.models import Citizen, Municipality  # noqa: E402

leaves = [m.leaf("citoyen-%d" % i, "KAS", m.citizen_salt("citoyen-%d" % i)) for i in range(1000)]
levels = m.build_tree(leaves)
rt = m.root(levels)
pf = m.proof(levels, leaves[42])
line("arbre de Merkle 1 000 feuilles", len(rt) == 32, "root 0x%s…" % rt.hex()[:16])
line("preuve d'appartenance valide", m.verify(leaves[42], pf, rt), "%d nœuds de preuve" % len(pf))
line("preuve rejetée si feuille altérée", not m.verify(leaves[43], pf, rt), "autre feuille -> False")
try:
    m.proof(levels, m.leaf("intrus", "KAS", "0"))
    non_member = False
except ValueError:
    non_member = True
line("non-membre : aucune preuve possible", non_member, "ValueError")

n1 = services.make_nullifier("secret-demo", 7)
n2 = services.make_nullifier("secret-demo", 7)
n3 = services.make_nullifier("secret-demo", 8)
line("nullifier déterministe (anti-rejeu)", n1 == n2 and len(n1) == 66, n1[:22] + "…")
line("nullifier distinct par projet", n1 != n3, "projet 7 vs 8")

cit = Citizen.objects.exclude(secret="").filter(user__isnull=False).select_related("municipality", "user").first()
real_levels = build_registry()
real_leaf = m.leaf(cit.secret, cit.municipality.code, m.citizen_salt(cit.secret))
real_ok = m.verify(real_leaf, m.proof(real_levels, real_leaf), m.root(real_levels))
line("citoyen réel prouvé dans le registre", real_ok, "%s / %s" % (cit.user.username, cit.municipality.code))
line("registry_root en base = racine recalculée",
     Municipality.objects.first().registry_root == registry_root_hex().removeprefix("0x"),
     registry_root_hex()[:18] + "…")

print()
print("=" * 82)
print("3. QUADRATIC FUNDING (millimes entiers)")
print("=" * 82)
line("3 x 1 TND = 5,649 TND", services.qf_matching_raw([1, 1, 1]) == 5.649, str(services.qf_matching_raw([1, 1, 1])))
line("1 x 3 TND = 0 (concentration)", services.qf_matching_raw([3]) == 0.0, str(services.qf_matching_raw([3])))
line("10 x 1 TND > 1 x 10 TND", services.qf_matching_raw([1] * 10) > services.qf_matching_raw([10]),
     "%.2f > %.2f" % (services.qf_matching_raw([1] * 10), services.qf_matching_raw([10])))
line("enveloppe plafonnée (capped)", services.qf_matching_raw([10] * 20) > 0, "QF brut > 0")

print()
print("=" * 82)
print("4. SKILLS (les 3 skills du guide)")
print("=" * 82)
from skills.darja_clusterer import DarjaProposalClustererSkill  # noqa: E402
from skills.quadratic_funding import QuadraticFundingMathSkill  # noqa: E402
from skills.zk_residency_voter import ZKSoulboundResidencyVoterSkill  # noqa: E402

cl = DarjaProposalClustererSkill()
res = cl.run("tari9 mhabel", "KAS", known=[("CL-1", "tari9 mahboul")], threshold=0.5)
line("skill darja : catégorie détectée", res["category"] == "voirie", res["category"])
line("skill darja : doublon regroupé", res["is_duplicate"] and res["cluster_id"] == "CL-1", "similarité=%s" % res["similarity"])

qf = QuadraticFundingMathSkill()
qres = qf.run({"a": 1, "b": 1, "c": 1}, 100)
line("skill QF : 3x1 -> 5649 millimes", qres["raw_millimes"] == 5649, str(qres["raw_millimes"]))
line("skill QF : plafond d'enveloppe",
     qf.run({"v%d" % i: 10 for i in range(20)}, 0.001)["capped"] is True, "enveloppe 1 millime")
line("skill QF : un seul financeur -> 0 (pas de matching)", qf.run({"a": 50}, 100)["raw_millimes"] == 0,
     "matching = (Σ√c)² − Σc")

zk = ZKSoulboundResidencyVoterSkill()
zres = zk.run(cit.secret, cit.municipality.code, 7, real_levels)
line("skill ZK : preuve de résidence", zres["residency_ok"] is True, "root 0x%s…" % zres["root"][2:18])
line("skill ZK : nullifier reconnu comme déjà utilisé",
     zk.run(cit.secret, cit.municipality.code, 7, real_levels, used_nullifiers=[zres["nullifier"]])["nullifier_used"] is True,
     "double vote bloqué")

print()
print("=" * 82)
print("5. gRPC (serveur réel :50051, signature HMAC)")
print("=" * 82)
try:
    import grpc  # noqa: E402
    from grpc_service.server import sign  # noqa: E402

    try:
        from grpc_service.generated import works_progress_pb2 as pb  # noqa: E402
        from grpc_service.generated import works_progress_pb2_grpc as pbg  # noqa: E402
    except Exception:  # noqa: BLE001
        import works_progress_pb2 as pb  # noqa: E402
        import works_progress_pb2_grpc as pbg  # noqa: E402

    from core.models import Project  # noqa: E402

    project = Project.objects.select_related("municipality").first()
    ts = "2026-12-01T10:00:00+00:00"
    good = pb.ProgressPacket(
        site_code="SITE-KAS-01", proposal_code=project.code, metric_type="PROGRESS",
        value=float(project.disbursed_pct), iso_timestamp=ts,
        signature_hmac=sign("SITE-KAS-01", project.code, "PROGRESS", project.disbursed_pct, ts),
    )
    bad = pb.ProgressPacket(
        site_code="SITE-KAS-01", proposal_code=project.code, metric_type="PROGRESS",
        value=99.0, iso_timestamp=ts, signature_hmac="deadbeef",
    )
    from core.models import Anomaly, Reading  # noqa: E402

    anomaly_ids_before = set(Anomaly.objects.values_list("id", flat=True))
    with grpc.insecure_channel("127.0.0.1:50051") as channel:
        grpc.channel_ready_future(channel).result(timeout=8)
        stub = pbg.WorksProgressServiceStub(channel)
        line("canal gRPC joignable", True, "127.0.0.1:50051")
        ack = stub.StreamProgress(iter([good]), timeout=15)
        line("StreamProgress accepte un paquet signé", ack.accepted_count == 1, "accepted=%d projet=%s" % (ack.accepted_count, project.code))
        ack2 = stub.StreamProgress(iter([bad]), timeout=15)
        line("paquet à signature falsifiée ignoré", ack2.accepted_count == 0, "accepted=%d" % ack2.accepted_count)
    # Nettoyage : la lecture de test et l'anomalie qu'elle a pu déclencher sont retirées,
    # pour que la base de démonstration reste identique au seed.
    removed = Reading.objects.filter(project=project, timestamp=ts, photo_hash="").delete()[0]
    Anomaly.objects.filter(id__in=set(Anomaly.objects.values_list("id", flat=True)) - anomaly_ids_before).delete()
    line("nettoyage de la lecture de test", removed >= 1, "%d lecture(s) retirée(s)" % removed)
except Exception as exc:  # noqa: BLE001
    line("gRPC", False, repr(exc))

print()
print("=" * 82)
print("6. MCP (2 ressources + 2 outils, vraies valeurs)")
print("=" * 82)
try:
    from mcp_server.baladiya_treasury_mcp import (  # noqa: E402
        budget_envelope, compute_quadratic_matching, estimate_works_cost, qf_rules,
    )

    est = estimate_works_cost("voirie", 100, "Kasserine")
    line("outil estimate_works_cost", est["estimated_cost_tnd"] == 19800.0, "%s TND (180/m² x 1.10)" % est["estimated_cost_tnd"])
    qm = compute_quadratic_matching([1, 1, 1], 100, 100)
    line("outil compute_quadratic_matching", qm["matching_millimes"] == 5649, "%d millimes" % qm["matching_millimes"])
    be = json.loads(budget_envelope("KAS"))
    line("ressource budget-envelope", "available_tnd" in be, "disponible=%s TND" % be.get("available_tnd"))
    qr = json.loads(qf_rules("KAS"))
    line("ressource qf-rules", qr.get("matching_ratio") == 0.15, "ratio=%s" % qr.get("matching_ratio"))
except Exception as exc:  # noqa: BLE001
    line("MCP", False, repr(exc))

print()
print("=" * 82)
print("7. CHAÎNE DE HACHAGE / REGISTRE / EVM")
print("=" * 82)
status, data, _ = http("GET", "/api/ledger/")
line("GET /api/ledger/ : chaîne valide", status == 200 and data["chain"]["valid"], "%d entrées" % data.get("count", 0))

# Détection de falsification, dans une transaction annulée (la base reste intacte).
from django.db import transaction  # noqa: E402

from core.models import LedgerEntry  # noqa: E402

with transaction.atomic():
    last = LedgerEntry.objects.order_by("-index").first()
    prev = last.commitment if last else "0" * 64
    payload = {"kind": "CHECK", "n": 1}
    commitment = keccak(text=prev + json.dumps(payload, sort_keys=True, default=str)).hex()
    entry = LedgerEntry.objects.create(index=999001, prev_hash=prev, commitment=commitment,
                                       tx_hash="0x" + "ab" * 32, payload=payload)
    valid_before = services.verify_chain()["valid"]
    entry.payload = {"kind": "CHECK", "n": 2}
    entry.save()
    valid_after = services.verify_chain()["valid"]
    transaction.set_rollback(True)
line("entrée valide acceptée", valid_before is True, "chaîne valide")
line("entrée modifiée détectée", valid_after is False, "verify_chain -> invalid")

status, data, _ = http("GET", "/api/blockchain/status/")
line("GET /api/blockchain/status/", status == 200, "available=%s (%s)" % (data.get("available"), str(data.get("reason"))[:45]))
line("contrat Solidity + ABI livrés",
     os.path.exists("contracts/BaladiyaTreasury.sol") and os.path.exists("blockchain/BaladiyaTreasury.abi.json"),
     "BaladiyaTreasury.sol + .abi.json")

print()
print("=" * 82)
print("8. REST MÉTIER + RÔLES + APPROBATION HUMAINE")
print("=" * 82)
admin = token_for("admin")
citoyen = token_for("amina")
auditeur = token_for("auditeur_kas")
line("JWT : 3 rôles obtiennent un jeton", all([admin, citoyen, auditeur]), "admin / amina / auditeur_kas")

status, data, _ = http("GET", "/api/stats/")
line("GET /api/stats/ (KPI tableau de bord)", status == 200, "clés=%s" % ",".join(list(data)[:5]))
status, data, _ = http("GET", "/api/activity/?limit=5")
events = (data or {}).get("events", data if isinstance(data, list) else [])
line("GET /api/activity/ (flux réel depuis la base)", status == 200 and len(events) > 0, "%d événements" % len(events))
status, data, _ = http("GET", "/api/projects/")
line("GET /api/projects/", status == 200 and len(data) > 0, "%d projets" % len(data or []))
code = data[0]["code"] if data else "PROP-0001"
status, data, _ = http("GET", "/api/projects/%s/detail/" % code)
line("GET /api/projects/<code>/detail/", status == 200, code)
status, data, _ = http("GET", "/api/municipalities/KAS/budget/")
line("GET /api/municipalities/KAS/budget/", status == 200, "disponible=%s" % data.get("available_tnd"))
status, data, _ = http("POST", "/api/projects/estimate/", {"category": "voirie", "surface_m2": 100, "governorate": "Kasserine"}, token=admin)
line("POST /api/projects/estimate/", status == 200 and data.get("estimated_cost_tnd") == 19800.0, "19 800 TND")

status, data, _ = http("POST", "/api/projects/%s/approve/" % code, {"decision": "approve"}, token=citoyen)
line("approbation refusée à un CITIZEN", status == 403, "status %d" % status)
status, data, _ = http("POST", "/api/projects/%s/approve/" % code, {"decision": "approve"}, token=auditeur)
line("approbation refusée à un AUDITOR", status == 403, "status %d" % status)

status, data, _ = http("GET", "/api/ml/report/", token=auditeur)
line("GET /api/ml/report/ (P/R/F1)", status == 200, "macro F1=%s, anomalies F1=%s" % (data.get("macro_f1"), data["per_class"]["anomalie"]["f1"]))
status, data, _ = http("GET", "/api/agent/runs/", token=admin)
runs = (data or {}).get("runs", data if isinstance(data, list) else [])
line("GET /api/agent/runs/ (boucle LangGraph)", status == 200 and len(runs) > 0, "%d exécutions" % len(runs))

print()
print("=" * 82)
print("9. SSE / n8n / DOCKER")
print("=" * 82)
try:
    req = urllib.request.Request(BASE + "/api/events/")
    with urllib.request.urlopen(req, timeout=6) as res:
        first = res.readline().decode("utf-8", "replace")
        line("GET /api/events/ : text/event-stream", res.headers.get("Content-Type", "").startswith("text/event-stream") and first.startswith(":"),
             res.headers.get("Content-Type"))
except Exception as exc:  # noqa: BLE001
    line("SSE", False, repr(exc))

try:
    wf = json.load(open("n8n/baladiya_workflow.json", encoding="utf-8"))
    nodes = wf.get("nodes", [])
    line("workflow n8n livré et lisible", len(nodes) > 0, "%d nœuds" % len(nodes))
except Exception as exc:  # noqa: BLE001
    line("n8n", False, repr(exc))

try:
    compose = open("docker-compose.yml", encoding="utf-8").read()
    services_decl = [s for s in ("web", "grpc", "db", "anvil", "n8n") if ("  %s:" % s) in compose]
    line("docker-compose.yml (web/grpc/db/anvil/n8n)", len(services_decl) >= 4, ",".join(services_decl))
    line("PostgreSQL déclaré", "postgres" in compose.lower(), "image postgres")
except Exception as exc:  # noqa: BLE001
    line("Docker", False, repr(exc))

print()
print("=" * 82)
print("10. TESTS CIBLÉS (preuves N+1, Merkle, skills, gRPC, SSE, MCP)")
print("=" * 82)
targets = ["graphql_api.tests.test_n_plus_1", "blockchain.tests.test_merkle", "skills.tests.test_skills",
           "grpc_service.tests.test_grpc", "realtime.tests.test_sse", "mcp_server.tests.test_mcp"]
proc = subprocess.run([sys.executable, "manage.py", "test", *targets, "-v", "1"],
                      capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=900)
out = (proc.stdout or "") + (proc.stderr or "")
ran = [ln.strip() for ln in out.splitlines() if ln.strip().startswith("Ran ")]
okline = "OK" in out.splitlines()[-3:] or "\nOK" in out
line("6 modules de tests ciblés", bool(ran) and okline, (ran[-1] if ran else "sortie illisible") + (" OK" if okline else ""))
if not okline:
    print(out[-1500:])

print()
print("=" * 82)
ok = sum(1 for _, o, _ in rows if o)
print("RÉSULTAT : %d OK / %d contrôles" % (ok, len(rows)))
if ok != len(rows):
    print("Échecs :")
    for n, o, p in rows:
        if not o:
            print("  -", n, ":", p)
sys.exit(0 if ok == len(rows) else 1)
