# What was built, changed, and verified (30 November 2026)

> Read this before the oral: it tells you exactly what is your code, what was fixed, and what
> still belongs to you (UML, slides, video, submission).

---

## 1. Status in one table

| | Étude 1 — `tunisovereign-ds2-starter-template` | Étude 2 — `poc` |
|---|---|---|
| Domain | Track 1 — water/agriculture, Kasserine | Track 4 — municipal budget, Kasserine |
| Runs on | SQLite (default) or Postgres via Docker | SQLite |
| Tests | **9 OK** | **33 OK** |
| REST | ✅ | ✅ |
| GraphQL + DataLoader | ✅ 1 SQL query for N ids | ❌ (documented limit) |
| gRPC proto3 | ✅ server + client | ❌ (documented limit) |
| ML | ✅ F1 = 0.85 | ✅ F1 macro = 0.947 (held-out) |
| LangGraph | ✅ cyclic + `interrupt()` | ✅ 6 nodes + 1 cycle |
| FastMCP | ✅ 2 resources + 2 tools | ❌ (documented limit) |
| Solidity / Web3 | ✅ contract + offline fallback | ⚠️ contract only |
| Streamlit | ✅ 6 tabs | ✅ 6 tabs |
| Docker Compose | ✅ 7 services | ❌ (documented limit) |

**Strategy:** submit both. Track 4 is the mature product (33 tests, 4 scenarios). Track 1 is the
protocol showcase (GraphQL, gRPC, MCP, Anvil) and the best oral demo.

---

## 2. Étude 1 — what was added or fixed

The starter was a skeleton: it imported modules that did not exist and had no Django project.
It now runs end to end.

### 2.1 Created (project scaffold)

| Path | Role |
|---|---|
| `manage.py` | Django entry point |
| `config/__init__.py`, `settings.py`, `urls.py`, `wsgi.py`, `asgi.py` | project configuration, JWT, CORS, URL map |
| `backend/__init__.py`, `backend/tunisovereign_core/__init__.py` | packages |
| `backend/tunisovereign_core/apps.py` | app config |
| `backend/tunisovereign_core/admin.py` | back-office registration |
| `backend/tunisovereign_core/migrations/__init__.py` | migrations package |
| `backend/tunisovereign_core/tests.py` | **9 tests** |
| `backend/tunisovereign_core/management/commands/seed_demo.py` | reproducible Tunisian dataset |
| `agent/__init__.py`, `agent/skills/__init__.py` | packages |
| `grpc_service/__init__.py`, `client.py`, `tunisovereign_pb2.py`, `tunisovereign_pb2_grpc.py` | gRPC stubs + demo client |
| `mcp_server/__init__.py` | package |
| `scripts/prove_dataloader.py` | prints the SQL count (1 query for N ids) |
| `scripts/prove_interrupt.py` | approve → settle, reject → escalate |

### 2.2 Rewritten (real behaviour, not sample data)

| Path | Before | After |
|---|---|---|
| `backend/tunisovereign_core/schema_graphql.py` | static sample data | async resolvers on the real DB + `DataLoader` batching |
| `backend/tunisovereign_core/api_rest.py` | partial | JWT claims, RBAC, 4 ViewSets, dashboard snapshot, Darja webhook |
| `agent/langgraph_agent.py` | linear toy | real cyclic `StateGraph` + `MemorySaver` + `interrupt()`/`Command(resume=)` + reject path |
| `grpc_service/server.py` | printed only | registers the servicer and persists readings, agent runs, receipts |
| `mcp_server/tunisovereign_mcp.py` | 1 resource + 1 tool | 2 resources + 2 tools + 1 prompt |
| `dashboard/streamlit_command_center.py` | 1 tab | 6 tabs, SQLite or live API |
| `docker-compose.yml` | partial | db, redis, anvil, web, grpc, dashboard, n8n |
| `backend/tunisovereign_core/ml_anomaly.py` | trivial benchmark (F1 = 1.00) | realistic benchmark (F1 = 0.85) |
| `README.md` | promised a quickstart that failed | corrected commands + real sample output |
| `config/urls.py` | GraphQL GET returned 400 | `graphql_ide="graphiql"` → GraphiQL works |

### 2.3 Verified evidence (run these again if asked)

```powershell
cd "C:\Users\Admin\Desktop\ds2 bayoudhi\tunisovereign-ds2-starter-template"
.\.venv\Scripts\python.exe manage.py test tunisovereign_core        # Ran 9 tests ... OK
.\.venv\Scripts\python.exe scripts\prove_dataloader.py             # SQL queries executed: 1
.\.venv\Scripts\python.exe scripts\prove_interrupt.py              # approve -> receipt, reject -> escalation
.\.venv\Scripts\python.exe backend\tunisovereign_core\ml_anomaly.py# precision 0.85 / recall 0.85 / f1 0.85
.\.venv\Scripts\python.exe grpc_service\client.py                  # accepted=3 anomaly=True
```

> The gRPC client needs `grpc_service\server.py` running in another terminal.

---

## 3. Étude 2 — what was fixed

The PoC was already ~90 % complete. Three corrections were needed.

| Path | Change | Why |
|---|---|---|
| `requirements.txt` | added `djangorestframework-simplejwt>=5.3.1`, `scikit-learn>=1.5`, `numpy>=1.26` | the code imported them but they were missing |
| `README.md` | rewrote the demo commands with JWT | the old `curl` demo returned 401 |
| `core/ml.py` | evaluation on a **held-out** sample (`seed=7`) | the old code evaluated on the training rows; the docstring claimed otherwise |

### Verified evidence

```powershell
cd "C:\Users\Admin\Desktop\ds2 bayoudhi\poc"
.\.venv\Scripts\python.exe manage.py test core        # Ran 33 tests ... OK
.\.venv\Scripts\python.exe manage.py ml_report        # F1 macro 0.947, confusion matrix
```

The four scenarios were run end to end:

- `DEMO-CLEAN` → `policy_ok: true`, `tx_hash`, ledger index 0.
- `DEMO-LAG` → `lag_pct: 24.0`, `policy_ok: false`, `ledger: {}`.
- `DEMO-SYBIL` → `steps[1].sybil: true`, `policy_ok: false`, no ledger.
- `DEMO-CAP` → `matching_raw: 47600`, `envelope: 10000`, `capped: true`, settles.

---

## 4. What is still yours to do (the graded deliverables)

The code is not the whole grade. You still must produce:

- [ ] **UML class diagram** (7 models + 4 roles) — 2.5 points.
- [ ] **Sequence diagram** (Darja → agent → MCP → ZK → ledger) — 2.5 points.
- [ ] **Protocol comparison matrix** (REST vs GraphQL vs gRPC) and **agent comparison matrix**
      (LangGraph vs CrewAI vs AutoGen) — 2.5 points.
- [ ] **Slides** `.pptx` + `.pdf`, 12–15 pages, with screenshots and the F1 table.
- [ ] **5–10 min video** `.mp4` — script in `GUIDE_04_ORAL_DEFENSE.md` §6.
- [ ] **Screenshots** — list in `GUIDE_01_TODAY_COMMANDS.md` §6.
- [ ] **`LIMITS.md`** — one honest page.
- [ ] **Archive** without `.venv`, `db.sqlite3`, `.env`, `__pycache__`.
- [ ] **Email** to `homework.isg@gmail.com` before **18:00 on 8 Dec** (not 23:59).

I can help with the UML text, the matrices, the slides outline and the video script. I cannot
draw the diagrams for you in a way you can defend if you have not understood them — that is why
`GUIDE_02` and `GUIDE_03` explain each model and each layer.

---

## 5. If you commit to Git

The starter is a Git repository; the PoC is not. Suggested commits (from the starter folder):

```powershell
cd "C:\Users\Admin\Desktop\ds2 bayoudhi\tunisovereign-ds2-starter-template"
git checkout -b etude1-working
git add manage.py config backend agent grpc_service mcp_server dashboard scripts docker-compose.yml README.md
git commit -m "feat: make Track 1 starter run end-to-end (9 tests, GraphQL, gRPC, MCP, agent, dashboard)"
git log --oneline -1
```

Do not commit `.venv`, `db.sqlite3`, `.env`, `__pycache__` (already in `.gitignore`).
If the PoC matters for the archive, copy it as a folder; Git is optional there.

---

## 6. The honest sentence for the jury

> "The starter template was a skeleton; I completed the missing Django project, wired the real
> database into GraphQL, made the gRPC server persist, turned the agent into a real cyclic graph
> with human-in-the-loop, and built the dashboard. The Baladiya PoC was already functional; I
> corrected its dependencies, its JWT documentation, and its ML evaluation protocol, then
> verified the four scenarios end to end."

That is true, specific, and defensible. Say it once, then show the code.
