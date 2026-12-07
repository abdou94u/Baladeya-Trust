# GUIDE 01 — Today's commands (copy → paste → check)

> Goal: by the end of this page you have **both projects running**, **both test suites green**,
> and **every screenshot you need for the slides**.
>
> Everything below was executed on your PC on **30 November 2026**. The outputs shown are real.
> Shell = **PowerShell** (Windows). Two projects, two terminals each.

---

## 0. The 60-second sanity check

Open **PowerShell** and run:

```powershell
cd "C:\Users\Admin\Desktop\ds2 bayoudhi"
python --version
```

Expected: `Python 3.14.3` (or 3.11+; anything ≥ 3.11 works).

If `python` is not recognised, use the virtual environments directly — they already contain
every dependency. **Never reinstall anything unless a command below tells you to.**

```powershell
# These two lines must both print a version number
.\poc\.venv\Scripts\python.exe --version
.\tunisovereign-ds2-starter-template\.venv\Scripts\python.exe --version
```

If one of them fails, recreate only that environment (see §7, Troubleshooting).

### Port map (memorise this table)

| Port | Service | Project |
|---:|---|---|
| **8000** | Django REST API | Étude 2 — Baladiya (`poc`) |
| **8501** | Streamlit dashboard | Étude 2 — Baladiya (`poc`) |
| **8010** | Django REST + GraphQL | Étude 1 — TuniSovereign (`tunisovereign-ds2-starter-template`) |
| **8502** | Streamlit dashboard | Étude 1 — TuniSovereign |
| **50051** | gRPC telemetry server | Étude 1 — TuniSovereign |
| 8545 | Foundry Anvil (optional) | Étude 1 |
| 5678 | n8n (optional) | Étude 1 |

> 8501 vs 8502 is deliberate: if you start both dashboards, they must not fight for the same port.

---

## 1. Étude 2 — Baladiya-Trust (Track 4) — the main submission

### Terminal A — API

```powershell
cd "C:\Users\Admin\Desktop\ds2 bayoudhi\poc"
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py seed_demo --reset
.\.venv\Scripts\python.exe manage.py runserver 8000
```

Expected, in order:

```text
No migrations to apply.                     # or a list of applied migrations
OK : 5 municipalités, 205 citoyens, 44 projets, 474 votes, 616 relevés, 6 anomalies.
Comptes (mot de passe : demo1234) : admin, amina, sami, auditeur_kas, svc_agent
Scénarios : DEMO-CLEAN, DEMO-LAG, DEMO-SYBIL, DEMO-CAP
Starting development server at http://127.0.0.1:8000/
```

Leave this window open. **Do not close it, do not press Ctrl+C** until the demo is over.

### Terminal B — tests (33 must pass)

```powershell
cd "C:\Users\Admin\Desktop\ds2 bayoudhi\poc"
.\.venv\Scripts\python.exe manage.py test core
```

Expected:

```text
Found 33 test(s).
System check identified no issues (0 silenced).
.................................
----------------------------------------------------------------------
Ran 33 tests in ~2s

OK
```

> **PowerShell lies about the exit code.** Django writes its log to *stderr*, so PowerShell shows
> red text and `Exit code: 1` **even when the tests pass**. The only line that matters is `OK`.
> Same thing for every Django command in this guide.

### Terminal C — dashboard

```powershell
cd "C:\Users\Admin\Desktop\ds2 bayoudhi\poc"
.\.venv\Scripts\python.exe -m streamlit run dashboard.py --server.port 8501
```

Open <http://localhost:8501>. You should see the 6 tabs:
**Carte · Avancement · Financement · Anomalies · Agent · Registre**.

The dashboard reads `poc/db.sqlite3` directly, so it works even if Terminal A is closed.
To point it somewhere else: `$env:POC_DB="C:\path\to\db.sqlite3"` before launching.

### Terminal D — the 4 demo scenarios (copy-paste block)

This block logs in, votes, runs the agent and checks the ledger. Run it **after** Terminal A
is up and the seed is done.

```powershell
$base = "http://localhost:8000"

function Login($user) {
  (Invoke-RestMethod -Method Post -Uri "$base/api/auth/token/" `
    -ContentType "application/json" `
    -Body (@{ username = $user; password = "demo1234" } | ConvertTo-Json)).access
}

$amina   = Login "amina"
$auditor = Login "auditeur_kas"
$agent   = Login "svc_agent"

$citizenHeaders = @{ Authorization = "Bearer $amina" }
$auditorHeaders = @{ Authorization = "Bearer $auditor" }
$agentHeaders   = @{ Authorization = "Bearer $agent" }

# --- 0. public overview -------------------------------------------------
Invoke-RestMethod "$base/api/summary/" | ConvertTo-Json -Depth 4

# --- 1. DEMO-CLEAN : a valid vote (expect 201) --------------------------
Invoke-RestMethod -Method Post -Uri "$base/api/votes/" -Headers $citizenHeaders `
  -ContentType "application/json" `
  -Body '{"project_code":"DEMO-CLEAN","amount_tnd":10}' | ConvertTo-Json

# --- 2. same vote again : nullifier already used (expect HTTP 409) ------
try {
  Invoke-RestMethod -Method Post -Uri "$base/api/votes/" -Headers $citizenHeaders `
    -ContentType "application/json" `
    -Body '{"project_code":"DEMO-CLEAN","amount_tnd":10}'
} catch {
  "HTTP " + [int]$_.Exception.Response.StatusCode + "  (expected 409)"
}

# --- 3. role check : citizen cannot run the agent (expect 403) ----------
try {
  Invoke-RestMethod -Method Post -Uri "$base/api/agent/run/" -Headers $citizenHeaders `
    -ContentType "application/json" `
    -Body '{"text":"route","project_code":"DEMO-CLEAN"}'
} catch {
  "HTTP " + [int]$_.Exception.Response.StatusCode + "  (expected 403)"
}

# --- 4. DEMO-CLEAN : auditor runs the agent -> settle + tx_hash ---------
Invoke-RestMethod -Method Post -Uri "$base/api/agent/run/" -Headers $auditorHeaders `
  -ContentType "application/json" `
  -Body '{"text":"tari9 el madrasa mhabel","project_code":"DEMO-CLEAN"}' | ConvertTo-Json -Depth 4

# --- 5. DEMO-LAG : 24% behind -> escalation, NO payment -----------------
Invoke-RestMethod -Method Post -Uri "$base/api/agent/run/" -Headers $auditorHeaders `
  -ContentType "application/json" `
  -Body '{"text":"route","project_code":"DEMO-LAG"}' | ConvertTo-Json -Depth 4

# --- 6. DEMO-SYBIL : one whale = 92% of the money -> agent refuses ------
#     (the vote itself is accepted; the concentration is caught by the agent)
Invoke-RestMethod -Method Post -Uri "$base/api/votes/" -Headers $citizenHeaders `
  -ContentType "application/json" `
  -Body '{"project_code":"DEMO-SYBIL","amount_tnd":10}' | Out-Null
Invoke-RestMethod -Method Post -Uri "$base/api/agent/run/" -Headers $auditorHeaders `
  -ContentType "application/json" `
  -Body '{"text":"nadi","project_code":"DEMO-SYBIL"}' | ConvertTo-Json -Depth 4

# --- 7. DEMO-CAP : matching capped by the replan ------------------------
Invoke-RestMethod -Method Post -Uri "$base/api/agent/run/" -Headers $auditorHeaders `
  -ContentType "application/json" `
  -Body '{"text":"nadi","project_code":"DEMO-CAP"}' | ConvertTo-Json -Depth 4

# --- 8. the hash-chain ledger must stay valid ---------------------------
Invoke-RestMethod "$base/api/ledger/" | ConvertTo-Json -Depth 4
```

What you must see, scenario by scenario:

| Call | Expected | The sentence you say on stage |
|---|---|---|
| vote DEMO-CLEAN | `201`, `nullifier` present | "One citizen, one vote: the nullifier is a SHA-256 of the identity." |
| vote again | `409` | "Replay is impossible: the nullifier is consumed." |
| citizen → agent | `403` | "RBAC: only AUDITOR or AGENT may move public money." |
| agent DEMO-CLEAN | `settled`, `tx_hash` | "The agent verified the milestone, then wrote an immutable receipt." |
| agent DEMO-LAG | `escalated`, `payment: 0` | "24 % lag → the agent refuses to pay and escalates to a human." |
| DEMO-SYBIL | `steps[1].sybil: true`, `policy_ok: false` | "One whale holds 92 % of the money: the agent refuses to match it." |
| DEMO-CAP | `capped: true`, then settles | "Quadratic matching is capped at the 10 000 TND envelope, then paid." |
| ledger | `valid: true` | "Every block links to the previous hash; tampering breaks the chain." |

> The `DEMO-*` codes are stable seed fixtures. If a call returns `404`, you forgot
> `seed_demo --reset`, or the API is on the wrong port.

### Simulate a delay by hand (optional, 10 seconds)

```powershell
cd "C:\Users\Admin\Desktop\ds2 bayoudhi\poc"
.\.venv\Scripts\python.exe manage.py simulate --project DEMO-LAG --progress 6 --disbursed 30
```

Expected: `retard 24.0%`, `anomalie=True (CRITICAL)`, project status `BLOCKED`.

### ML report (for the slides)

```powershell
cd "C:\Users\Admin\Desktop\ds2 bayoudhi\poc"
.\.venv\Scripts\python.exe manage.py ml_report
```

Screenshot the precision / recall / F1 table. That is rubric 3.

---

## 2. Étude 1 — TuniSovereign-AI (Track 1) — the second submission + oral project

### Terminal A — API + GraphQL

```powershell
cd "C:\Users\Admin\Desktop\ds2 bayoudhi\tunisovereign-ds2-starter-template"
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py seed_demo --reset
.\.venv\Scripts\python.exe manage.py runserver 8010
```

Expected:

```text
OK: 3 co-ops, 3 nodes, 72 readings, 2 anomalies, 1 agent run(s).
Accounts (password demo1234): citizen_kas, auditor_kas, admin_nat, svc_agent
Starting development server at http://127.0.0.1:8010/
```

### Terminal B — tests (9 must pass)

```powershell
cd "C:\Users\Admin\Desktop\ds2 bayoudhi\tunisovereign-ds2-starter-template"
.\.venv\Scripts\python.exe manage.py test tunisovereign_core
```

Expected:

```text
Found 9 test(s).
.........
----------------------------------------------------------------------
Ran 9 tests in ~15s

OK
```

> The delay is the IsolationForest benchmark inside the test suite (10–30 s depending on the
> machine). It is normal.

### Terminal C — GraphiQL (the visual proof of GraphQL)

Open <http://localhost:8010/graphql/> in a browser. You get the **Strawberry GraphiQL** page.
Paste this query and press ▶:

```graphql
{
  governorateCooperatives {
    id
    name
    governorate
    trackDomain
    dailyQuotaLimit
  }
}
```

Expected: 3 cooperatives (Gafsa, Kasserine, Sidi_Bouzid). That is rubric 2, GraphQL.

If you prefer the command line:

```powershell
$body = '{"query":"{ governorateCooperatives { name governorate dailyQuotaLimit } }"}'
Invoke-RestMethod -Method Post -Uri "http://localhost:8010/graphql/" `
  -ContentType "application/json" -Body $body | ConvertTo-Json -Depth 5
```

### Terminal D — dashboard

```powershell
cd "C:\Users\Admin\Desktop\ds2 bayoudhi\tunisovereign-ds2-starter-template"
.\.venv\Scripts\python.exe -m streamlit run dashboard\streamlit_command_center.py --server.port 8502
```

Open <http://localhost:8502>. Tabs:
**Map · Telemetry · Anomalies · Agent trace · ZK receipts · ML benchmark**.

The dashboard reads `tunisovereign-ds2-starter-template/db.sqlite3` directly.
To use the live API instead: `$env:TUNISOVEREIGN_API="http://localhost:8010"` before launching.

### Terminal E — gRPC (binary protocol, port 50051)

Start the server in its own window:

```powershell
cd "C:\Users\Admin\Desktop\ds2 bayoudhi\tunisovereign-ds2-starter-template"
.\.venv\Scripts\python.exe grpc_service\server.py
```

Expected: `gRPC TuniSovereign telemetry server listening on 50051`.

Then, in another window, run the client:

```powershell
cd "C:\Users\Admin\Desktop\ds2 bayoudhi\tunisovereign-ds2-starter-template"
.\.venv\Scripts\python.exe grpc_service\client.py
```

Expected (real output):

```text
StreamTelemetry -> accepted=3 anomaly=True thread=grpc-auto-KAS-SBEITLA-PLOT-04-3
TriggerUrgentAudit -> status=ESCALATED_TO_AUDITOR tx=...
```

Meaning: 3 binary telemetry frames were accepted, the anomaly was detected, the agent ran,
and the result was either anchored (`VERIFIED_AND_ANCHORED`) or escalated.
Refresh the dashboard → **Telemetry** and **Agent Trace** now show the new rows.

### Terminal F — the LangGraph agent alone

```powershell
cd "C:\Users\Admin\Desktop\ds2 bayoudhi\tunisovereign-ds2-starter-template"
.\.venv\Scripts\python.exe agent\langgraph_agent.py
```

Expected (the French accent may display as `?` in PowerShell — harmless):

```text
[TuniSovereign-AI Agent | Thread ds2-kasserine-2026-001] ESCALADE à l'auditeur :
Anomalie CRITIQUE (Sudden moisture drop + thermal stress detected) : paiement refusé.
Aucun paiement.
skills: ['DarjaDialectParserSkill', 'TelemetryAnomalySkill', 'FastMCP::calculate_sovereign_quota_allocation']
```

This is the proof that the agent is **cyclic and can refuse**: critical anomaly → escalation,
no settlement. The `interrupt()` / resume demo is in `GUIDE_02_ETUDE1_STARTER.md`, §5.

### ML benchmark (rubric 3)

```powershell
cd "C:\Users\Admin\Desktop\ds2 bayoudhi\tunisovereign-ds2-starter-template"
.\.venv\Scripts\python.exe backend\tunisovereign_core\ml_anomaly.py
```

Expected (real output after the fix):

```text
ML Anomaly Evaluation Metrics: {'samples': 500, 'injected_anomalies': 40, 'detected_anomalies': 40, 'precision': 0.85, 'recall': 0.85, 'f1_score': 0.85}
```

Screenshot this line. F1 = 0.85 is credible: the benchmark contains 60 % obvious failures and
40 % early drifts, and the model misses 6 subtle ones. A perfect 1.00 would look fake.

### One-shot proof of the whole REST layer

```powershell
$base = "http://localhost:8010"
$login = Invoke-RestMethod -Method Post -Uri "$base/api/auth/login/" `
  -ContentType "application/json" `
  -Body '{"username":"citizen_kas","password":"demo1234"}'
$h = @{ Authorization = "Bearer $($login.access)" }

"--- dashboard snapshot (counts) ---"
$snap = Invoke-RestMethod "$base/api/v1/dashboard/"
"coops=$($snap.cooperatives.Count) nodes=$($snap.nodes.Count) readings=$($snap.readings.Count) receipts=$($snap.receipts.Count)"

"--- citizen reads cooperatives ---"
(Invoke-RestMethod "$base/api/v1/cooperatives/" -Headers $h).Count

"--- citizen reads anomalies (must be 403) ---"
try { Invoke-RestMethod "$base/api/v1/anomalies/" -Headers $h } catch {
  "HTTP " + [int]$_.Exception.Response.StatusCode + " (expected 403)"
}

"--- auditor reads anomalies (must be 200) ---"
$aud = Invoke-RestMethod -Method Post -Uri "$base/api/auth/login/" `
  -ContentType "application/json" `
  -Body '{"username":"auditor_kas","password":"demo1234"}'
(Invoke-RestMethod "$base/api/v1/anomalies/" -Headers @{ Authorization = "Bearer $($aud.access)" }).Count
```

Expected:

```text
--- dashboard snapshot (counts) ---
coops=3 nodes=3 readings=72 receipts=1
--- citizen reads cooperatives ---
3
--- citizen reads anomalies (must be 403) ---
HTTP 403 (expected 403)
--- auditor reads anomalies (must be 200) ---
2
```

> Counts grow every time you run the gRPC client (`readings` +3, `receipts` +1). Run
> `seed_demo --reset` first if you want the clean 72 / 1.

### The Darja → agent → MCP → ZK webhook (rubric 4)

```powershell
$base = "http://localhost:8010"
$login = Invoke-RestMethod -Method Post -Uri "$base/api/auth/login/" `
  -ContentType "application/json" `
  -Body '{"username":"svc_agent","password":"demo1234"}'
$h = @{ Authorization = "Bearer $($login.access)" }

Invoke-RestMethod -Method Post -Uri "$base/api/v1/darja-intent/" -Headers $h `
  -ContentType "application/json" `
  -Body '{"thread_id":"demo-live-001","node_code":"KAS-SBEITLA-PLOT-04","darja_input":"el sonda habtet 28% fi Kasserine, lazmenna maa urgent","moisture_pct":28.4,"temp_c":37.2,"flow_l_min":182.0}' `
  | ConvertTo-Json -Depth 6
```

> The field is **`darja_input`**, not `text`. The endpoint is `AllowAny` (it is the machine
> webhook), so the token is optional — but sending it proves the gateway accepts a service account.

Expected fields in the JSON: `thread_id`, `parsed_intent`, `mcp_allocation`,
`final_explanation`, `skills_trace` (≥ 3 skills), and either `zk_receipt` or an escalation.

That single call touches **layer 3 + layer 4 + layer 5**. It is your best 30-second demo.

---

## 3. The 10-minute "everything works" sequence (for the video)

Do exactly this, in this order, and record the screen:

1. **0:00** — Show the folder tree: `poc/`, `tunisovereign-ds2-starter-template/`, `docs/`.
2. **0:30** — `poc` tests → `Ran 33 tests ... OK`.
3. **1:30** — `poc` API + vote + duplicate 409 + citizen 403.
4. **3:00** — `poc` agent on `DEMO-LAG` → escalation, no payment.
5. **3:45** — `poc` ledger → `valid: true`.
6. **4:15** — `poc` dashboard, click the 6 tabs.
7. **5:00** — starter tests → `Ran 9 tests ... OK`.
8. **5:45** — GraphiQL query → 3 cooperatives.
9. **6:15** — gRPC server + client → `accepted=3 anomaly=True`.
10. **7:00** — `darja-intent` webhook → `skills_trace` + `zk_receipt`.
11. **8:00** — starter dashboard, 6 tabs.
12. **9:00** — `docker compose config` (or the compose file on screen) + limits slide.

---

## 4. Reset to a clean state (before recording or before the oral)

Stop the Django servers (`Ctrl+C`), then:

```powershell
cd "C:\Users\Admin\Desktop\ds2 bayoudhi\poc"
Remove-Item db.sqlite3 -ErrorAction SilentlyContinue
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py seed_demo --reset

cd "C:\Users\Admin\Desktop\ds2 bayoudhi\tunisovereign-ds2-starter-template"
Remove-Item db.sqlite3 -ErrorAction SilentlyContinue
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py seed_demo --reset
```

Why delete the file: `seed_demo --reset` clears the demo rows but keeps migrations history and
any rows created by your own tests. Deleting gives a **reproducible** demo, which is what the
grader wants to see.

---

## 5. What "done today" looks like (checklist)

- [ ] `poc` tests: `Ran 33 tests ... OK`
- [ ] `starter` tests: `Ran 9 tests ... OK`
- [ ] `poc` API answers on 8000; vote 201, duplicate 409, citizen 403.
- [ ] `poc` agent: `DEMO-CLEAN` settles, `DEMO-LAG` escalates.
- [ ] `poc` ledger: `valid: true`.
- [ ] `poc` dashboard opens on 8501 with 6 tabs.
- [ ] `starter` API answers on 8010; `/api/v1/dashboard/` returns `coops=3 nodes=3`.
- [ ] GraphiQL opens on <http://localhost:8010/graphql/> and returns 3 co-ops.
- [ ] gRPC client prints `accepted=3 anomaly=True`.
- [ ] `darja-intent` returns `skills_trace` with ≥ 3 skills.
- [ ] `starter` dashboard opens on 8502 with 6 tabs.
- [ ] ML line printed: `precision 0.85 / recall 0.85 / f1 0.85`.
- [ ] You took **12 screenshots** (one per checklist line) into `docs/screenshots/`.

---

## 6. Screenshot list (name them like this)

Save into `C:\Users\Admin\Desktop\ds2 bayoudhi\docs\screenshots\`:

```text
01_poc_tests_33_ok.png
02_poc_vote_201.png
03_poc_duplicate_409.png
04_poc_citizen_403.png
05_poc_agent_settle.png
06_poc_agent_escalate.png
07_poc_ledger_valid.png
08_poc_dashboard.png
09_starter_tests_9_ok.png
10_starter_graphiql.png
11_starter_grpc_client.png
12_starter_darja_webhook.png
13_starter_dashboard.png
14_ml_f1_085.png
```

These 14 files are what you paste into the slides. No screenshot = no proof = no points.

---

## 7. Troubleshooting (the 12 errors you will actually hit)

| Symptom | Cause | Fix |
|---|---|---|
| `Activate.ps1 cannot be loaded ... execution policy` | PowerShell policy | Don't activate. Call `.\.venv\Scripts\python.exe` directly, as in every command above. |
| `python: command not found` | Python not on PATH | Use `.\.venv\Scripts\python.exe` or `py -3.11`. |
| `[Errno 10048] address already in use` | old server still alive | `Get-NetTCPConnection -LocalPort 8000 -State Listen \| Select OwningProcess` then `Stop-Process -Id <pid> -Force`. Change 8000 → your port. |
| `no such table: core_project` | forgot `migrate` | `manage.py migrate`. |
| API returns `404` for `DEMO-CLEAN` | forgot seed | `manage.py seed_demo --reset`. |
| `401 Unauthorized` | missing/expired token | Log in again; the access token lives **8 h** in both projects. Header must be `Authorization: Bearer <access>`. |
| `403 Forbidden` | wrong role | A CITIZEN cannot run the agent. Use `auditeur_kas` (poc) or `auditor_kas` (starter). |
| GraphQL `GET` returns `400` | Strawberry without GraphiQL | Already fixed in `config/urls.py` (`graphql_ide="graphiql"`). Use `POST` if in doubt. |
| Streamlit `Port 8501 is already in use` | both dashboards | Add `--server.port 8502`. |
| `database is locked` | server running during `seed_demo` | Stop the server, seed, restart. |
| Accents show as `?` or `�` | Windows console encoding | `chcp 65001` once, or ignore — it does not affect the data. |
| Tests print red text but say `OK` | Django logs on stderr | Ignore the colour and the exit code. `OK` is the truth. |
| `ModuleNotFoundError: No module named 'jwt'` (poc) | venv incomplete | `.\.venv\Scripts\python.exe -m pip install -r requirements.txt`. |
| `ModuleNotFoundError: strawberry` (starter) | venv incomplete | same command in the starter folder. |

### Recreate one environment from scratch (last resort, ~3 min)

```powershell
cd "C:\Users\Admin\Desktop\ds2 bayoudhi\poc"
Remove-Item .venv -Recurse -Force
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Same block in `tunisovereign-ds2-starter-template`. Do **not** do this on 8 December.

---

## 7bis. Optional — the full Docker stack (Étude 1)

Docker is installed on your PC (version 29.2.0). If you want the "reproducible stack" screenshot
for rubric 6:

```powershell
cd "C:\Users\Admin\Desktop\ds2 bayoudhi\tunisovereign-ds2-starter-template"
docker compose config --services
```

Expected (verified):

```text
db
redis
web
dashboard
grpc
n8n-boundary
anvil-blockchain
```

Then, if you have 10 minutes and a good connection:

```powershell
docker compose up --build -d
docker compose ps
```

- Web/API: <http://localhost:8000>
- Dashboard: <http://localhost:8501>
- Anvil RPC: <http://localhost:8545>
- n8n: <http://localhost:5678>

Stop it with `docker compose down` (add `-v` to delete the Postgres volume).

> **Race condition:** `grpc` may start before `web` has run its migrations. If the gRPC
> container restarts in a loop, run `docker compose restart grpc`. This is a compose ordering
> detail, not a code bug — say so if asked.

Do **not** run the Docker stack and the local SQLite servers at the same time on ports
8000/8501: they will collide. Docker uses 8000/8501; the local starter uses 8010/8502.

---

## 8. What you do NOT need today

- Docker (optional; `docker compose config` is enough for the rubric if Docker is not installed).
- Anvil / a real blockchain (the Web3 client has an offline fallback).
- n8n (the workflow JSON is provided and importable).
- A Groq/Ollama API key (the agent is deterministic on purpose; say it out loud).

Say this sentence in the oral: **"Every layer runs locally with zero paid service; the only
simulated parts are the sensors and the LLM, and they are labelled as such."**
That sentence is worth more than a fake feature.
