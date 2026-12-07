# GUIDE 02 — Étude 1: TuniSovereign-AI (Track 1), layer by layer

> Folder: `C:\Users\Admin\Desktop\ds2 bayoudhi\tunisovereign-ds2-starter-template`
> This is the project you show in the **oral** when the jury says *"prove it"*, because every
> rubric layer is executable in under 30 seconds.
>
> Rule: **one command → one expected output → one sentence of explanation.** Learn the pairs.

---

## 0. The 60-second pitch (memorise this)

> "TuniSovereign-AI is a six-layer platform for water and agricultural quotas in the Tunisian
> interior. A sensor sends telemetry over **gRPC**; **IsolationForest** detects a drought
> anomaly; a **LangGraph** agent parses a Darja request, calls a **FastMCP** tool to compute a
> quota, refuses to pay if the anomaly is critical, and otherwise anchors a **zero-knowledge
> commitment** on a local **Solidity** ledger. **Django 6** exposes the same data over **REST**
> and **GraphQL with a DataLoader**, behind a **JWT** gateway with four roles. Everything is
> visible in a **Streamlit** command center and reproducible with **Docker Compose**."

That is 92 words. It names all six layers and the three protocols. Say it once, slowly.

---

## 1. File map — what each file proves

```text
tunisovereign-ds2-starter-template/
├── manage.py                         # Django entry point
├── config/
│   ├── settings.py                   # SQLite by default, JWT, CORS, INSTALLED_APPS
│   └── urls.py                       # every door: /api, /graphql, /admin
├── backend/tunisovereign_core/
│   ├── models.py                     # 7 ORM models + StakeholderUser (4 roles)
│   ├── api_rest.py                   # DRF ViewSets + JWT claims + RBAC + Darja webhook
│   ├── schema_graphql.py             # Strawberry schema + DataLoader (N+1 killer)
│   ├── ml_anomaly.py                 # IsolationForest + Precision/Recall/F1 harness
│   ├── tests.py                      # 9 tests
│   ├── admin.py                      # back-office
│   └── management/commands/seed_demo.py
├── protos/tunisovereign.proto        # contract-first proto3 (2 RPCs)
├── grpc_service/
│   ├── server.py                     # binary gRPC server on 50051, persists to ORM
│   ├── client.py                     # demo client: 3 frames + urgent audit
│   └── tunisovereign_pb2*.py         # generated stubs
├── simulator/tunisian_simulator.py   # 24 h diurnal packets + HMAC signature
├── agent/
│   ├── langgraph_agent.py            # cyclic StateGraph, MemorySaver, interrupt()
│   └── skills/tunisovereign_skills.py# 3 skills: Darja, Anomaly, ZK settlement
├── mcp_server/tunisovereign_mcp.py   # 2 resources + 2 tools + 1 prompt
├── contracts/
│   ├── TuniSovereignLedger.sol       # Solidity ^0.8.20 quota check
│   └── web3_zk_client.py             # salted SHA-256 commitment, Anvil + offline fallback
├── dashboard/streamlit_command_center.py  # 6 tabs, SQLite or live API
├── workflows/tunisovereign_n8n_boundary_workflow.json
├── scripts/
│   ├── prove_dataloader.py           # prints "SQL queries executed: 1"
│   └── prove_interrupt.py            # approve → settle, reject → escalate
├── docker-compose.yml                # db, redis, anvil, web, grpc, dashboard, n8n
├── requirements.txt
└── README.md
```

> `app/` at the root of the repository is a **partial duplicate** of the backend, kept for
> history. Ignore it. Say: *"The live code is `backend/tunisovereign_core`."*

---

## 2. The 7 models (rubric 1 — UML)

| # | Model | Key fields | Relationship |
|---:|---|---|---|
| 1 | `StakeholderUser` | `role`, `governorate`, `wallet_address`, `preferred_dialect` | extends Django `AbstractUser` |
| 2 | `CooperativeUnit` | `name`, `governorate`, `daily_quota_limit`, `contract_address` | 1 → N nodes |
| 3 | `ResourceNodePlot` | `node_code`, `crop_or_sector_type`, `allocated_share_pct` | N → 1 coop, N → 1 owner |
| 4 | `TelemetryReading` | `timestamp`, `metric_type`, `value`, `ingestion_protocol` | N → 1 node |
| 5 | `AnomalyAndForecastEvent` | `severity`, `isolation_forest_score`, `forecasted_deficit_24h` | N → 1 node |
| 6 | `AgentLoopExecution` | `thread_id`, `parsed_intent_json`, `skills_executed`, `confidence_score` | 1 → 1 receipt |
| 7 | `OnChainZKReceipt` | `zk_commitment_hash`, `tx_hash`, `block_number`, `is_verified_on_chain` | 1 → 1 execution |

The four roles:

| Role | Can do | Cannot do |
|---|---|---|
| `COOP_MEMBER` | read co-ops, telemetry, receipts | read anomalies, admin |
| `REGIONAL_AUDITOR` | read anomalies, run agent, read everything | admin |
| `NATIONAL_ADMIN` | everything, including admin | — |
| `AGENT_SERVICE` | machine-to-machine: anomalies + agent | admin |

**UML sentence:** *"A cooperative owns plots; a plot emits readings and anomalies; an agent
execution produces exactly one on-chain receipt. The user is the owner of plots and the actor
of every audited action."*

Draw it in <https://app.diagrams.net> (free) or PlantUML. Export **PNG + PDF**.

---

## 3. Layer 1 — Django 6, JWT, RBAC (rubric 2)

### 3.1 Start clean

```powershell
cd "C:\Users\Admin\Desktop\ds2 bayoudhi\tunisovereign-ds2-starter-template"
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py seed_demo --reset
.\.venv\Scripts\python.exe manage.py runserver 8010
```

Expected seed line:

```text
OK: 3 co-ops, 3 nodes, 72 readings, 2 anomalies, 1 agent run(s).
Accounts (password demo1234): citizen_kas, auditor_kas, admin_nat, svc_agent
```

### 3.2 Log in and read the claims

```powershell
$base = "http://localhost:8010"
$login = Invoke-RestMethod -Method Post -Uri "$base/api/auth/login/" `
  -ContentType "application/json" `
  -Body '{"username":"citizen_kas","password":"demo1234"}'

$payload = $login.access.Split(".")[1]
$payload = $payload.Replace("-","+").Replace("_","/")
while ($payload.Length % 4) { $payload += "=" }
[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($payload)) | ConvertFrom-Json
```

Expected: a JSON with `role: "COOP_MEMBER"`, `governorate: "Kasserine"`,
`preferred_dialect: "ar-TN"`, `token_type: "access"`.

**Say:** *"The role is not looked up on every request; it is signed inside the JWT, so the
gateway is stateless and horizontally scalable."*

### 3.3 Prove RBAC with two tokens

```powershell
$c = (Invoke-RestMethod -Method Post -Uri "$base/api/auth/login/" -ContentType "application/json" `
  -Body '{"username":"citizen_kas","password":"demo1234"}').access
$a = (Invoke-RestMethod -Method Post -Uri "$base/api/auth/login/" -ContentType "application/json" `
  -Body '{"username":"auditor_kas","password":"demo1234"}').access

"citizen -> anomalies:"
try { Invoke-RestMethod "$base/api/v1/anomalies/" -Headers @{Authorization="Bearer $c"} } catch {
  "HTTP " + [int]$_.Exception.Response.StatusCode + " (expected 403)"
}

"auditor -> anomalies:"
(Invoke-RestMethod "$base/api/v1/anomalies/" -Headers @{Authorization="Bearer $a"}).Count
```

Expected: `403 (expected 403)` then `2`.

**Say:** *"Authorisation is a permission class, not an `if` in a view. `IsRegionalAuditor`
accepts `REGIONAL_AUDITOR`, `NATIONAL_ADMIN`, `AGENT_SERVICE`; everyone else gets 403."*

---

## 4. Layer 2 — REST (DRF)

### 4.1 The endpoint map

| Method | URL | Role | Purpose |
|---|---|---|---|
| POST | `/api/auth/login/` | public | JWT access + refresh |
| POST | `/api/auth/refresh/` | public | rotate access |
| GET/POST | `/api/v1/cooperatives/` | any authenticated | co-op CRUD |
| GET/POST | `/api/v1/telemetry/` | any authenticated | sensor readings |
| GET/POST | `/api/v1/anomalies/` | auditor/admin/agent | anomaly events |
| GET | `/api/v1/zk-receipts/` | any authenticated | on-chain proofs (read-only) |
| GET | `/api/v1/dashboard/` | public | one-shot snapshot for the UI |
| POST | `/api/v1/darja-intent/` | public webhook | Darja → agent → MCP → ZK |

### 4.2 The snapshot (the dashboard's single source of truth)

```powershell
$snap = Invoke-RestMethod "http://localhost:8010/api/v1/dashboard/"
"coops=$($snap.cooperatives.Count) nodes=$($snap.nodes.Count) readings=$($snap.readings.Count) receipts=$($snap.receipts.Count)"
```

Expected (after a fresh seed): `coops=3 nodes=3 readings=72 receipts=1`.

> After running the gRPC client it becomes `readings=75 receipts=2`. That is normal: the demo
> **writes** to the database. Say it before the jury notices.

### 4.3 Pagination / filtering (one sentence)

DRF ViewSets give you `?page=`, `?search=`, `?ordering=` for free through `DefaultRouter`.
Show it:

```powershell
(Invoke-RestMethod "$base/api/v1/telemetry/?ordering=-timestamp" -Headers @{Authorization="Bearer $c"}).Count
```

**Say:** *"I did not hand-write CRUD: the router + serializer + permission class generate it,
which is why the REST layer is 200 lines, not 2 000."*

---

## 5. Layer 2b — GraphQL + DataLoader (rubric 2.3, the N+1 proof)

### 5.1 Open GraphiQL

Browser: <http://localhost:8010/graphql/>

```graphql
{
  governorateCooperatives(governorate: "Kasserine") {
    name
    governorate
    dailyQuotaLimit
  }
  telemetry(nodeCode: "KAS-SBEITLA-PLOT-04", limit: 3) {
    timestamp
    metricType
    value
  }
}
```

Expected: one cooperative (`GDA Sbeitla Water Co-op`) and 3 readings.

### 5.2 Prove the DataLoader with a real SQL count

```powershell
cd "C:\Users\Admin\Desktop\ds2 bayoudhi\tunisovereign-ds2-starter-template"
.\.venv\Scripts\python.exe scripts\prove_dataloader.py
```

Real output on your machine:

```text
thread ids requested: 3
HTTP status: 200
SQL queries executed: 1
  1. SELECT "tunisovereign_core_agentloopexecution"."id", ...
rows returned: 5

Expected: 1 query for the executions (the DataLoader batch), ...
```

**This is the money slide.** One SQL query for N thread ids.

**Say:** *"Without a DataLoader, each `threadId` would trigger its own `SELECT`: N+1 queries.
The batch function receives all keys at once and runs a single `WHERE thread_id IN (...)`.
The count stays at 1 when I add ids."*

**If the jury asks "where is the loader?"** open
`backend/tunisovereign_core/schema_graphql.py`, lines 78–93:

```python
async def batch_load_executions(keys: List[str]) -> List[List[AgentExecutionType]]:
    rows = AgentLoopExecution.objects.filter(thread_id__in=keys).select_related("zk_receipt")
    ...
```

---

## 6. Layer 2c — gRPC proto3 (rubric 2.4)

### 6.1 The contract

`protos/tunisovereign.proto`:

```proto
service TelemetryIngestService {
  rpc StreamTelemetry (stream TelemetryPacket) returns (IngestAck);
  rpc TriggerUrgentAudit (AuditRequest) returns (AuditResponse);
}
```

**Say:** *"The contract is written before the code. `StreamTelemetry` is client-streaming:
the sensor pushes many frames, the server answers once with an aggregate acknowledgement."*

### 6.2 Run it

Terminal 1:

```powershell
cd "C:\Users\Admin\Desktop\ds2 bayoudhi\tunisovereign-ds2-starter-template"
.\.venv\Scripts\python.exe grpc_service\server.py
```

Expected: `gRPC TuniSovereign telemetry server listening on 50051`.

Terminal 2:

```powershell
cd "C:\Users\Admin\Desktop\ds2 bayoudhi\tunisovereign-ds2-starter-template"
.\.venv\Scripts\python.exe grpc_service\client.py
```

Expected:

```text
StreamTelemetry -> accepted=3 anomaly=True thread=grpc-auto-KAS-SBEITLA-PLOT-04-3
TriggerUrgentAudit -> status=ESCALATED_TO_AUDITOR tx=...
```

Then prove persistence:

```powershell
.\.venv\Scripts\python.exe manage.py shell -c "from tunisovereign_core.models import TelemetryReading, AgentLoopExecution, OnChainZKReceipt; print('readings', TelemetryReading.objects.count(), 'runs', AgentLoopExecution.objects.count(), 'receipts', OnChainZKReceipt.objects.count())"
```

Expected: counts increased by 3 / 2 / 1.

**Say:** *"gRPC is binary HTTP/2. The payload is smaller than JSON and the stream is typed.
The servicer does not just print: it writes `TelemetryReading`, runs the agent, and stores the
receipt in the same ORM as REST."*

### 6.3 Regenerate the stubs (if asked)

```powershell
.\.venv\Scripts\python.exe -m grpc_tools.protoc -I./protos --python_out=./grpc_service --grpc_python_out=./grpc_service ./protos/tunisovereign.proto
```

> On Windows the generated `tunisovereign_pb2_grpc.py` may import `tunisovereign_pb2` without a
> package prefix. It already works here; if you regenerate, run the server from the repo root.

### 6.4 The simulator

```powershell
.\.venv\Scripts\python.exe simulator\tunisian_simulator.py
```

Expected: `Generated 24 signed Tunisian telemetry packets ...` and
`Injected critical anomaly packets (<35% moisture): N`.

**Be honest:** *"The simulator generates and signs packets; the client is what sends them.
In production the simulator would hold the gRPC channel open."*

---

## 7. Layer 3 — IsolationForest + P/R/F1 (rubric 3)

```powershell
cd "C:\Users\Admin\Desktop\ds2 bayoudhi\tunisovereign-ds2-starter-template"
.\.venv\Scripts\python.exe backend\tunisovereign_core\ml_anomaly.py
```

Real output:

```text
ML Anomaly Evaluation Metrics: {'samples': 500, 'injected_anomalies': 40, 'detected_anomalies': 40, 'precision': 0.85, 'recall': 0.85, 'f1_score': 0.85}
```

**Say:** *"500 points, 40 injected anomalies: 60 % obvious failures and 40 % early drifts.
The model catches every obvious one but misses 6 subtle ones, so precision = recall = F1 =
0.85. A perfect 1.00 would mean the benchmark is too easy, not that the model is perfect."*

### The live modification (almost certainly asked)

```powershell
.\.venv\Scripts\python.exe -c "import sys; sys.path.insert(0,'backend'); from tunisovereign_core.ml_anomaly import TunisianTelemetryAnomalyEngine; print(TunisianTelemetryAnomalyEngine(contamination=0.20).fit_and_evaluate_synthetic_benchmark())"
```

Real output:

```text
{'samples': 500, 'injected_anomalies': 40, 'detected_anomalies': 100, 'precision': 0.38, 'recall': 0.95, 'f1_score': 0.5429}
```

**Explain:** *"`contamination` is the expected proportion of outliers. At 0.20 the model flags
100 points instead of 40: recall rises to 0.95 but precision collapses to 0.38 because of 60
false alarms. In production a false alarm costs an auditor's time, so we keep 0.08."*

That single exchange demonstrates: you know the parameter, the trade-off, and the cost.

---

## 8. Layer 4 — LangGraph + FastMCP + 3 skills (rubric 4)

### 8.1 The graph

`agent/langgraph_agent.py` builds a real `StateGraph`:

```text
intake → anomaly → mcp_alloc → policy_gate ─┬─(ok)────────────→ settle → END
                                            ├─(critical+human)→ approval ─┬ approve → settle
                                            └─(violation)─────→ replan → policy_gate
                                                                  └─(retry≥1)→ escalate → END
```

- `MemorySaver` checkpoints every step under `thread_id`.
- `interrupt()` pauses for a human auditor.
- `Command(resume=...)` resumes the **same** thread.

### 8.2 Escalation (critical anomaly, no payment)

```powershell
cd "C:\Users\Admin\Desktop\ds2 bayoudhi\tunisovereign-ds2-starter-template"
.\.venv\Scripts\python.exe agent\langgraph_agent.py
```

Expected:

```text
[TuniSovereign-AI Agent | Thread ds2-kasserine-2026-001] ESCALADE à l'auditeur :
Anomalie CRITIQUE (...) : paiement refusé. Aucun paiement.
skills: ['DarjaDialectParserSkill', 'TelemetryAnomalySkill', 'FastMCP::calculate_sovereign_quota_allocation']
```

**Say:** *"The agent is not a chatbot: it is a state machine that can refuse. A critical
anomaly produces zero payment — that is the policy gate, not a prompt instruction."*

### 8.3 Human-in-the-loop (interrupt → approve / reject)

```powershell
.\.venv\Scripts\python.exe scripts\prove_interrupt.py
```

Real output (abridged):

```text
=== decision: approve | thread: interrupt-demo-approve-... ===
status: awaiting_approval
question shown to the auditor: Anomalie CRITICAL : approuver le décaissement ?
severity: CRITICAL
final_explanation: ... Anchored ZK Commitment 0xdaa35e94aa364700... in Tx 0x356ce5b68fb89b82...
zk_receipt anchored: True

=== decision: reject | thread: interrupt-demo-reject-... ===
status: awaiting_approval
final_explanation: ... ESCALADE à l'auditeur : Anomalie CRITIQUE ... Aucun paiement.
zk_receipt anchored: False
```

**Say:** *"The graph is paused in the database-like checkpointer, not in a Python `sleep`. The
auditor can answer minutes later; `Command(resume=...)` continues exactly where it stopped.
Approve → settlement; reject → escalation. Same graph, two outcomes."*

### 8.4 The 3 skills

| Skill | Input | Output | Why it is a skill |
|---|---|---|---|
| `DarjaDialectParserSkill` | Tunisian Darja text | governorate, intent, units | isolates NLP/dialect logic |
| `TelemetryAnomalySkill` | moisture, temp, flow | severity + diagnosis | wraps the ML thresholds |
| `ZKContractSettlementSkill` | approved units, quota | commitment + tx hash | wraps Web3/ledger |

**Say:** *"A skill is a pure, testable unit with a `skill_name`, an `execute()` and a JSON
output. The agent composes skills; it does not contain them."*

### 8.5 FastMCP — 2 resources + 2 tools

Show the decorators:

```powershell
Select-String -Path mcp_server\tunisovereign_mcp.py -Pattern "@mcp"
```

Expected: `@mcp.resource(...quota-policy)`, `@mcp.tool()` (allocation),
`@mcp.resource(...critical-thresholds)`, `@mcp.tool()` (ZK compliance), `@mcp.prompt()`.

Call them without a transport:

```powershell
.\.venv\Scripts\python.exe -c "import sys; sys.path.insert(0,'mcp_server'); from tunisovereign_mcp import *; print(get_governorate_quota_policy('Kasserine')); print(get_governorate_thresholds('Kasserine')); print(calculate_sovereign_quota_allocation('Kasserine',28.4,37.2,3200)); print(verify_zk_quota_compliance(3705.6,4200))"
```

Real output:

```text
{'max_daily_quota': 4200.0, 'critical_threshold': 35.0, 'priority_tier': 'Priority-A (Interior Aquifer)'}
{'governorate': 'Kasserine', 'critical_threshold': 35.0, 'max_daily_quota': 4200.0, 'rule': 'MOISTURE < critical_threshold OR TEMP > 35C => CRITICAL anomaly'}
{'governorate': 'Kasserine', ..., 'recommended_units': 3705.6, 'max_daily_quota': 4200.0, 'within_quota': True, 'utilization_ratio': 0.8823}
{'approved_units': 3705.6, 'max_quota': 4200, 'compliant': True, ...}
```

**Say:** *"MCP is the boundary between the agent and the institution. The agent cannot invent a
quota: it must ask the `calculate_sovereign_quota_allocation` tool, which reads the official
governorate policy. Two resources expose policy and thresholds; two tools compute and verify."*

### 8.6 The full Darja → agent → MCP → ZK path (the best 30-second demo)

Happy path (settles):

```powershell
$body = '{"thread_id":"demo-happy","node_code":"KAS-SBEITLA-PLOT-04","darja_input":"el sonda mrigla fi Kasserine, n7ebbou quota 2000","moisture_pct":55.0,"temp_c":25.0,"flow_l_min":120.0}'
Invoke-RestMethod -Method Post -Uri "http://localhost:8010/api/v1/darja-intent/" `
  -ContentType "application/json" -Body $body | ConvertTo-Json -Depth 6
```

Expected: `policy_ok: true`, `zk_receipt` with `zk_commitment_hash` + `tx_hash`,
`skills_trace` = 4 skills.

Critical path (escalates):

```powershell
$body = '{"thread_id":"demo-critical","node_code":"KAS-SBEITLA-PLOT-04","darja_input":"el sonda habtet 28% fi Kasserine, lazmenna maa urgent","moisture_pct":28.4,"temp_c":37.2,"flow_l_min":182.0}'
Invoke-RestMethod -Method Post -Uri "http://localhost:8010/api/v1/darja-intent/" `
  -ContentType "application/json" -Body $body | ConvertTo-Json -Depth 6
```

Expected: `anomaly_report.severity = "CRITICAL"`, `policy_ok: false`, `zk_receipt: {}`,
`final_explanation` contains `ESCALADE`.

**Say:** *"Same endpoint, two inputs, two governance outcomes: pay with proof, or refuse and
escalate. That is the whole project in one request."*

---

## 9. Layer 5 — Solidity + ZK (rubric 5)

### 9.1 The offline proof (no Anvil needed)

```powershell
cd "C:\Users\Admin\Desktop\ds2 bayoudhi\tunisovereign-ds2-starter-template"
.\.venv\Scripts\python.exe contracts\web3_zk_client.py
```

Expected:

```text
Anchored ZK Receipt: {'zk_commitment_hash': '0x...', 'tx_hash': '0x...', 'block_number': 1024, 'network': 'Foundry-Anvil-Local (Simulated Offline Mode)', 'public_inputs': {'governorate': 'Kasserine', 'approved_units': 3150.0, 'max_quota': 4200.0, 'range_proof_valid': True}}
```

**Say:** *"The commitment is a salted SHA-256 of `(node, approved_units, max_quota)`. The chain
only sees the hash and the public inputs; the plot coordinates and the citizen identity never
leave the database. Without Anvil the client degrades to a deterministic simulated network —
labelled as such, never hidden."*

### 9.2 With Anvil (optional, 2 minutes)

If Docker is installed:

```powershell
cd "C:\Users\Admin\Desktop\ds2 bayoudhi\tunisovereign-ds2-starter-template"
docker compose up -d anvil-blockchain
$env:WEB3_RPC_URL = "http://localhost:8545"
.\.venv\Scripts\python.exe contracts\web3_zk_client.py
```

Expected: `network` becomes `Foundry-Anvil-Live (ChainID 31337)` and `block_number` is the real
block height.

### 9.3 The contract

Open `contracts/TuniSovereignLedger.sol`. The only rule that matters:

```solidity
require(approvedUnits <= maxQuota, "Quota exceeded");
```

**Say:** *"The range check is enforced twice: off-chain by the MCP tool before signing, and
on-chain by the contract. Defence in depth: a bug in the agent cannot mint a quota."*

---

## 10. Layer 6 — Dashboard, n8n, Docker (rubric 6)

### 10.1 Dashboard

```powershell
cd "C:\Users\Admin\Desktop\ds2 bayoudhi\tunisovereign-ds2-starter-template"
.\.venv\Scripts\python.exe -m streamlit run dashboard\streamlit_command_center.py --server.port 8502
```

Open <http://localhost:8502>. Six tabs:

1. **Map** — 3 co-ops on a Tunisia map.
2. **Telemetry** — 24 h moisture curves per node.
3. **Anomalies** — CRITICAL / MEDIUM table.
4. **Agent trace** — `thread_id`, parsed intent, skills, recommendation.
5. **ZK receipts** — commitment, tx hash, block, verified flag.
6. **ML benchmark** — precision / recall / F1.

**Say:** *"The dashboard reads the same SQLite file as Django, so it works even if the API is
down; setting `TUNISOVEREIGN_API=http://localhost:8010` switches it to the live REST snapshot.
Same code, two data sources."*

### 10.2 n8n

The workflow is `workflows/tunisovereign_n8n_boundary_workflow.json`.

```powershell
# only if Docker is installed
docker compose up -d n8n-boundary
```

Open <http://localhost:5678>, *Import from file*, choose the JSON.
**Say:** *"n8n is the no-code boundary: when an anomaly is CRITICAL, the workflow calls the
webhook and notifies the auditor. It is deliberately outside the Python code so a non-developer
can change the escalation policy."*

If Docker is not installed, show the JSON and say it is importable. Do not fake a running n8n.

### 10.3 Docker Compose

```powershell
cd "C:\Users\Admin\Desktop\ds2 bayoudhi\tunisovereign-ds2-starter-template"
docker compose config
```

Expected: the fully resolved YAML with 7 services (`db`, `redis`, `anvil-blockchain`, `web`,
`grpc`, `dashboard`, `n8n-boundary`).

**Say:** *"One command reproduces the stack: Postgres 16, Redis 7, Anvil, the Django web,
the gRPC server, the dashboard and n8n. The local SQLite path exists only so a student without
Docker can still run everything."*

> If Docker is not installed, `docker compose config` fails. Then show the file and say:
> *"The compose file is part of the deliverable; the demo runs on SQLite to avoid a 2 GB
> download on the exam machine."* That is honest and defensible.

---

## 11. Five live modifications the jury can ask for

Practise each until it takes < 60 seconds.

### Drill 1 — Filter GraphQL by governorate

```graphql
{ governorateCooperatives(governorate: "Gafsa") { name governorate } }
```

Expected: one row, `Gafsa Oasis Dispatch Pool`.
**Explain:** the resolver adds `.filter(governorate=...)`; no new endpoint.

### Drill 2 — Raise ML sensitivity

```powershell
.\.venv\Scripts\python.exe -c "import sys; sys.path.insert(0,'backend'); from tunisovereign_core.ml_anomaly import TunisianTelemetryAnomalyEngine; print(TunisianTelemetryAnomalyEngine(contamination=0.20).fit_and_evaluate_synthetic_benchmark())"
```

Expected: `precision 0.38, recall 0.95, f1 0.5429`.
**Explain:** the precision/recall trade-off and the operational cost of false alarms.

### Drill 3 — Change a role and watch the 403 become 200

```powershell
.\.venv\Scripts\python.exe manage.py shell -c "from tunisovereign_core.models import StakeholderUser; u=StakeholderUser.objects.get(username='citizen_kas'); u.role='REGIONAL_AUDITOR'; u.save(); print(u.role)"
```

Now reuse the **old** citizen token → `/api/v1/anomalies/` still returns **403**. Log in again
as `citizen_kas` → the new token returns **200**.
**Explain:** the role is a claim in the token; changing the DB does **not** change an existing
token. That is the correct, secure behaviour: a stolen old token cannot gain the new role.

Restore it:

```powershell
.\.venv\Scripts\python.exe manage.py shell -c "from tunisovereign_core.models import StakeholderUser; u=StakeholderUser.objects.get(username='citizen_kas'); u.role='COOP_MEMBER'; u.save()"
```

### Drill 4 — Change the JWT lifetime

Open `config/settings.py`, find `SIMPLE_JWT`, change `"ACCESS_TOKEN_LIFETIME": timedelta(hours=8)`
to `timedelta(seconds=10)`, restart, log in, wait 11 s, call an endpoint → 401.
**Explain:** stateless expiry; the refresh token is the recovery path.

### Drill 5 — Change the gRPC port

In `grpc_service/server.py` change `50051` to `50052`; in `client.py` change the channel target
to `localhost:50052`. Restart both. It still works.
**Explain:** the port is configuration, not architecture; in Docker it is an env var.

---

## 12. Twelve questions the jury will ask about Track 1

1. **Why gRPC and not REST for telemetry?**
   Binary + HTTP/2 + typed contract + client streaming: less bandwidth and no schema drift for
   high-frequency sensors. REST stays for humans and the dashboard.
2. **Why GraphQL if you already have REST?**
   The dashboard needs a nested snapshot (co-op → nodes → readings) in one round trip. GraphQL
   avoids over-fetching; the DataLoader avoids N+1.
3. **Where is the N+1?**
   `executionsByThread` would query once per thread id. `batch_load_executions` groups them into
   one `WHERE thread_id IN (...)`.
4. **Why four roles and not two?**
   Separation of duties: a coop member must not read regional anomalies; an auditor must not
   administer users; the agent service must not browse admin.
5. **Is the agent an LLM?**
   No. It is a deterministic LangGraph state machine. The Darja parser is rule-based; an LLM can
   be plugged into `intake`/`replan` behind the same state contract. Determinism is a feature for
   an audited payment system.
6. **What happens if the anomaly is critical?**
   `policy_gate` returns `policy_ok=False`; the graph replans once, then escalates. No settlement.
7. **What is `interrupt()` for?**
   Human-in-the-loop: a critical case pauses, an auditor approves or rejects, `Command(resume=)`
   continues the same thread from the checkpoint.
8. **Where is the zero-knowledge part?**
   The chain stores a salted SHA-256 commitment and the public inputs (`approved_units`,
   `max_quota`, `valid`). It never stores the plot coordinates or the citizen identity. The
   contract checks the range without seeing the private witness.
9. **Is the blockchain real?**
   The contract is real Solidity; the client talks to Anvil when it is up, and falls back to a
   labelled simulated network offline. We never claim a mainnet deployment.
10. **Why SQLite in the demo?**
    Zero install, reproducible on any exam machine. `docker-compose.yml` switches to Postgres 16
    with the same ORM code.
11. **How do you know the ML works?**
    500 labelled synthetic points, precision/recall/F1 printed by the harness; the confusion is
    explained (6 missed early drifts).
12. **What is simulated?**
    Sensors (simulator), the LLM (absent by design), the chain when Anvil is down. Everything
    else — auth, REST, GraphQL, gRPC, ML, agent, MCP, ledger, dashboard — is real code.

---

## 13. Limits to state before the jury asks

Put these on one slide (`LIMITS.md`):

- The dataset is synthetic (500 points) and the anomalies are injected; no real SONEDE feed.
- The Darja parser is rule-based, not a fine-tuned model; it handles the demo vocabulary.
- ZK is a salted commitment + range check, not a full zk-SNARK circuit.
- Anvil is local; no testnet deployment in the submitted archive.
- The simulator generates packets; the client sends them (no long-lived sensor daemon).
- n8n is provided as an importable workflow, not a hosted instance in the archive.

**Say:** *"We deliver a reproducible proof of concept with every layer executable. We do not
pretend to run a national platform; we prove the architecture works end-to-end."*

That sentence is worth points, not deductions.
