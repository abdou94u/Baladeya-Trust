"""Vérification bout-en-bout de l'application interactive (HTTP réel).

Lancement : .venv\\Scripts\\python.exe .run\\e2e_check.py
"""
import json
import sys
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:8000"
OK = []
FAIL = []


def call(method, path, token=None, body=None, expect=200):
    url = BASE + path
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    if data:
        req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", "Bearer " + token)
    try:
        with urllib.request.urlopen(req, timeout=60) as res:
            raw = res.read().decode("utf-8", "replace")
            status = res.status
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", "replace")
        status = exc.code
    try:
        payload = json.loads(raw) if raw else None
    except json.JSONDecodeError:
        payload = raw
    if status != expect:
        FAIL.append(f"{method} {path} -> {status} (attendu {expect}) : {str(payload)[:300]}")
    return status, payload


def check(name, condition, detail=""):
    if condition:
        OK.append(name)
        print(f"  OK   {name}")
    else:
        FAIL.append(f"{name} {detail}")
        print(f"  FAIL {name} {detail}")


print("== 1. santé et page ==")
status, _ = call("GET", "/api/health/")
check("health 200", status == 200)
status, html = call("GET", "/dashboard/", expect=200)
check("dashboard 200", status == 200)
status, js = call("GET", "/assets/app.js", expect=200)
check("app.js contient /api/events/", isinstance(js, str) and "/api/events/" in js)

print("== 2. connexion des rôles ==")
tokens = {}
for user in ("admin", "amina", "auditeur_kas", "svc_agent"):
    status, data = call("POST", "/api/auth/token/", body={"username": user, "password": "Baladiya2026!"})
    if status == 200 and data.get("access"):
        tokens[user] = data["access"]
        OK.append(f"login {user}")
        print(f"  OK   login {user}")
    else:
        FAIL.append(f"login {user} -> {status}")
        print(f"  FAIL login {user} -> {status}")

status, me = call("GET", "/api/auth/me/", token=tokens["amina"])
check("me renvoie CITIZEN KAS", me.get("role") == "CITIZEN" and me.get("citizen", {}).get("municipality") == "KAS", str(me)[:200])

print("== 3. inscription d'un nouveau citoyen ==")
import random

new_user = "e2e_%d" % random.randint(1000, 9999)
status, reg = call("POST", "/api/auth/register/", body={"username": new_user, "password": "secret123", "municipality": "KAS"}, expect=201)
check("register 201 + jeton", status == 201 and bool(reg.get("access")), str(reg)[:200])
if status == 201:
    tokens[new_user] = reg["access"]

print("== 4. estimation de coût ==")
status, est = call("GET", "/api/projects/estimate/?category=voirie&surface_m2=100&governorate=Kasserine")
check("estimation voirie 100 m² = 19 800", status == 200 and est.get("estimated_cost_tnd") == 19800.0, str(est)[:200])

print("== 5. dépôt d'un projet par un citoyen ==")
status, created = call(
    "POST",
    "/api/projects/create/",
    token=tokens["amina"],
    body={
        "municipality": "KAS",
        "category": "voirie",
        "title_darja": "tari9 el madrasa mhabel lezmna nislihouha",
        "title_fr": "Réfection route de l'école (E2E)",
        "estimated_cost_tnd": 24000,
    },
    expect=201,
)
check("création projet 201", status == 201 and bool(created.get("project", {}).get("code")), str(created)[:300])
code = created.get("project", {}).get("code") if isinstance(created, dict) else None
print("     projet:", code)

print("== 6. vote quadratique ==")
status, vote = call("POST", "/api/votes/", token=tokens["amina"], body={"project_code": code, "amount_tnd": 5}, expect=201)
check("vote amina 201", status == 201, str(vote)[:200])
status, vote2 = call("POST", "/api/votes/", token=tokens["auditeur_kas"], body={"project_code": code, "amount_tnd": 5}, expect=403)
check("auditeur ne vote pas (403)", status == 403, str(vote2)[:200])
status, vote3 = call("POST", "/api/votes/", token=tokens[new_user], body={"project_code": code, "amount_tnd": 5}, expect=201)
check("vote du nouveau compte 201", status == 201, str(vote3)[:200])
status, dup = call("POST", "/api/votes/", token=tokens["amina"], body={"project_code": code, "amount_tnd": 5}, expect=409)
check("double vote refusé 409", status == 409, str(dup)[:200])

print("== 7. fiche projet ==")
status, detail = call("GET", f"/api/projects/{code}/detail/", token=tokens["amina"])
check("detail 200", status == 200)
check("detail contributors = 2", detail.get("stats", {}).get("contributors") == 2, str(detail.get("stats"))[:200])
check("matching quadratique > 0", detail.get("stats", {}).get("matching_tnd", 0) > 0, str(detail.get("stats"))[:200])
check("detail my_vote présent", detail.get("my_vote") is not None)
check("citoyen ne voit pas les anomalies", detail.get("can", {}).get("audit") is False)
status, detail_admin = call("GET", f"/api/projects/{code}/detail/", token=tokens["admin"])
check("admin voit l'audit", detail_admin.get("can", {}).get("audit") is True)
check("admin peut approuver", detail_admin.get("can", {}).get("status") is True)

print("== 8. télémétrie ==")
status, tel = call(
    "POST",
    f"/api/projects/{code}/telemetry/",
    token=tokens["auditeur_kas"],
    body={"metric_type": "PROGRESS", "value": 40},
    expect=201,
)
check("télémétrie 201", status == 201, str(tel)[:300])
check("télémétrie sans anomalie", tel.get("detection", {}).get("is_anomaly") is False, str(tel.get("detection"))[:200])
status, denied = call("POST", f"/api/projects/{code}/telemetry/", token=tokens["amina"], body={"metric_type": "PROGRESS", "value": 10}, expect=403)
check("citoyen interdit télémétrie 403", status == 403)

print("== 9. agent ==")
status, run = call("POST", "/api/agent/run/", token=tokens["auditeur_kas"], body={"project_code": code, "text": "route de l ecole"})
check("agent 200", status == 200, str(run)[:300])
check("agent a une trace", isinstance(run.get("steps"), list) and len(run.get("steps", [])) > 0)
status, runs = call("GET", f"/api/agent/runs/?project={code}")
check("liste des runs", status == 200 and runs.get("count", 0) >= 1, str(runs)[:200])

print("== 10. approbation humaine et règlement ==")
status, approved = call("POST", f"/api/projects/{code}/approve/", token=tokens["admin"], body={})
check("approve 200", status == 200, str(approved)[:300])
check("approved_by = admin", approved.get("approved_by") == "admin", str(approved.get("approved_by")))
check("policy_ok booléen", isinstance(approved.get("policy_ok"), bool))
tx = (approved.get("ledger") or {}).get("tx_hash")
print("     tx:", tx, "policy_ok:", approved.get("policy_ok"))

print("== 11. statut (admin seulement) ==")
status, _ = call("POST", f"/api/projects/{code}/status/", token=tokens["amina"], body={"status": "DONE"}, expect=403)
check("citoyen interdit statut 403", status == 403)
status, st = call("POST", f"/api/projects/{code}/status/", token=tokens["admin"], body={"status": "IN_PROGRESS"})
check("admin change le statut", status == 200 and st.get("project", {}).get("status") == "IN_PROGRESS", str(st)[:200])

print("== 12. registre et blockchain ==")
status, ledger = call("GET", "/api/ledger/")
check("ledger 200 + chaîne valide", status == 200 and ledger.get("chain", {}).get("valid") is True, str(ledger.get("chain"))[:200])
if tx:
    status, verify = call("GET", "/api/ledger/verify/?tx_hash=" + tx)
    check("verify tx locale", status == 200 and verify.get("verified") is True, str(verify)[:200])
    status, receipt = call("GET", "/api/blockchain/receipt/?tx_hash=" + tx)
    check("receipt répond sans fabriquer de reçu", status in (200, 404), str(receipt)[:200])
    print("     receipt:", str(receipt)[:200])
status, bc = call("GET", "/api/blockchain/status/")
check("blockchain status 200", status == 200, str(bc)[:200])
print("     blockchain:", {k: bc.get(k) for k in ("available", "chain_id", "reason")} if isinstance(bc, dict) else bc)

print("== 13. statistiques et budget ==")
status, stats = call("GET", "/api/stats/")
check("stats 200", status == 200 and stats.get("projects", 0) >= 45, str(stats)[:200])
status, budget = call("GET", "/api/municipalities/KAS/budget/")
check("budget 200", status == 200 and budget.get("annual_tnd") == 4200000.0, str(budget)[:200])
status, act = call("GET", "/api/activity/?limit=20")
check("flux d'activité 200 + événements", status == 200 and act.get("count", 0) > 0 and bool(act.get("events")), str(act)[:200])

print("== 14. contrôle d'accès ==")
status, _ = call("POST", "/api/projects/create/", body={"municipality": "KAS"}, expect=401)
check("création sans jeton 401", status == 401)
status, _ = call("POST", "/api/agent/run/", token=tokens["amina"], body={"project_code": code}, expect=403)
check("agent interdit au citoyen 403", status == 403)

print()
print(f"== RÉSULTAT : {len(OK)} OK, {len(FAIL)} échec(s) ==")
for row in FAIL:
    print("  -", row)
sys.exit(1 if FAIL else 0)
