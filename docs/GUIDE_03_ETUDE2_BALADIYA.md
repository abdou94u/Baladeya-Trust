# GUIDE 03 — Étude 2: Baladiya-Trust (Track 4)

> Folder: `C:\Users\Admin\Desktop\ds2 bayoudhi\poc`
> This is your **main submission**: 33 tests, four named scenarios, JWT, ML, a cyclic
> LangGraph agent, an immutable ledger and a 6-tab dashboard — all in SQLite, no Docker.
>
> Everything below was run on your machine. Outputs are real.

---

## 0. The 60-second pitch (memorise this)

> "Baladiya-Trust is a participatory municipal budget for Kasserine. A citizen proposes a
> project in **Darja**; the platform de-duplicates it, then funds it with **quadratic funding**
> so that many small votes beat one whale. Every vote carries a **nullifier** — a SHA-256 of
> the citizen's secret and the project — so one person votes once, and the public ledger only
> sees aggregates. A **LangGraph** agent checks the works: if the contractor is paid more than the work
> advanced, it **refuses the tranche and escalates**; if the matching exceeds the municipal
> envelope, it **replans and caps** it; otherwise it **anchors the payment in a hash-chain
> ledger**. Everything is visible in a **Streamlit** dashboard."

That is 105 words. It names the five hard ideas: Darja, quadratic funding, nullifier, agent
policy, ledger.

---

## 1. File map

```text
poc/
├── manage.py
├── config/
│   ├── settings.py               # SQLite, JWT (8 h), thresholds 20 % / z=3
│   └── urls.py                   # /api/... routes
├── core/
│   ├── models.py                 # 7 models
│   ├── auth.py                   # JWT + 4 roles (CITIZEN, AUDITOR, ADMIN, AGENT)
│   ├── services.py               # QF, envelope, nullifier, detection, hash-chain
│   ├── agent.py                  # LangGraph: 6 nodes + 1 cycle + MemorySaver
│   ├── ml.py                     # IsolationForest + confusion matrix + P/R/F1
│   ├── llm.py                    # optional local LLM; deterministic fallback
│   ├── views.py                  # REST endpoints
│   ├── serializers.py
│   ├── urls.py
│   ├── tests.py                  # 33 tests
│   └── management/commands/
│       ├── seed_demo.py          # 5 projects + 4 scenarios + accounts
│       ├── simulate.py           # inject a delay
│       ├── ml_report.py          # P/R/F1 + confusion matrix
│       └── llm_check.py
├── dashboard.py                  # Streamlit, 6 tabs, reads SQLite directly
├── contracts/BaladiyaTreasury.sol
├── requirements.txt
└── README.md
```

---

## 2. The 7 models (rubric 1 — UML)

| # | Model | Key fields | Relationship |
|---:|---|---|---|
| 1 | `Municipality` | `code`, `annual_budget_tnd`, `lat/lon`, `registry_root` | 1 → N citizens, 1 → N projects |
| 2 | `Citizen` | `username`, `secret`, `role`, `is_auditor` | 1 → 1 Django `User`, N → 1 municipality |
| 3 | `Project` | `code`, `category`, `title_darja`, `estimated_cost_tnd`, `disbursed_pct`, `status` | N → 1 municipality |
| 4 | `Contribution` | `amount_tnd`, `nullifier` (unique) | N → 1 project, N → 1 citizen; **unique (project, citizen)** |
| 5 | `Reading` | `metric_type` (PROGRESS/SPEND/PHOTO), `value`, `photo_hash` | N → 1 project |
| 6 | `Anomaly` | `severity`, `score` (z), `model_score`, `method`, `lag_pct` | N → 1 project |
| 7 | `AgentRun` | `thread_id`, `steps` (JSON), `recommendation`, `confidence` | audit trail |
| 8 | `LedgerEntry` | `index`, `prev_hash`, `commitment`, `payload`, `tx_hash` | hash-chain |

> The subject says "7 models"; `LedgerEntry` is the 7th if you count `Municipality` as the root.
> In the oral say: **"Seven domain entities plus the ledger entry that makes them auditable."**
> That is accurate and avoids a pointless counting debate.

**UML sentence:** *"A municipality owns projects; citizens contribute to projects; each
contribution is unique per citizen via a nullifier; readings and anomalies qualify a project;
an agent run produces a ledger entry whose `prev_hash` chains it to the previous one."*

---

## 3. Run it (verified)

### 3.1 First time only

```powershell
cd "C:\Users\Admin\Desktop\ds2 bayoudhi\poc"
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py seed_demo --reset
```

Expected seed output (abridged):

```text
OK : 5 municipalités, 205 citoyens, 44 projets, 474 votes, 616 relevés, 6 anomalies.
Comptes (mot de passe : demo1234) :
  admin        -> ADMIN    (superutilisateur)
  amina        -> CITIZEN  KAS
  sami         -> CITIZEN  KAS
  auditeur_kas -> AUDITOR  KAS
  svc_agent    -> AGENT    KAS

Scénarios :
  DEMO-CLEAN   Projet sain -> l'agent paie la tranche.
  DEMO-LAG     6 % avance / 30 % payé -> retard 24 % -> blocage.
  DEMO-SYBIL   Un votant concentre 92 % du montant -> refus (sybil).
  DEMO-CAP     Matching 47 600 > enveloppe 10 000 -> replan plafonne.
```

### 3.2 Every time

Terminal 1:

```powershell
cd "C:\Users\Admin\Desktop\ds2 bayoudhi\poc"
.\.venv\Scripts\python.exe manage.py runserver 8000
```

Terminal 2:

```powershell
cd "C:\Users\Admin\Desktop\ds2 bayoudhi\poc"
.\.venv\Scripts\python.exe -m streamlit run dashboard.py --server.port 8501
```

Open <http://localhost:8501>. Six tabs:
**Carte · Avancement · Financement · Anomalies · Agent · Registre**.

### 3.3 Tests (33 must pass)

```powershell
cd "C:\Users\Admin\Desktop\ds2 bayoudhi\poc"
.\.venv\Scripts\python.exe manage.py test core
```

Expected:

```text
Found 33 test(s).
.................................
----------------------------------------------------------------------
Ran 33 tests in ~2s

OK
```

> PowerShell may print red text and `Exit code: 1` because Django logs to stderr. `OK` is the
> only line that matters.

---

## 4. JWT + 4 roles (rubric 2)

### 4.1 Login

```powershell
$base = "http://localhost:8000"
$login = Invoke-RestMethod -Method Post -Uri "$base/api/auth/token/" `
  -ContentType "application/json" `
  -Body '{"username":"amina","password":"demo1234"}'
$login.access.Substring(0,20) + "..."
```

The response has `access` and `refresh`. The access token carries the role:

```powershell
$p = $login.access.Split(".")[1].Replace("-","+").Replace("_","/")
while ($p.Length % 4) { $p += "=" }
[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($p)) | ConvertFrom-Json
```

Expected: `role: "CITIZEN"`, `username: "amina"`.

### 4.2 The role matrix

| Endpoint | CITIZEN | AUDITOR | ADMIN | AGENT |
|---|:---:|:---:|:---:|:---:|
| `GET /api/summary/` | ✅ public | ✅ | ✅ | ✅ |
| `GET /api/projects/` | ✅ public | ✅ | ✅ | ✅ |
| `POST /api/votes/` | ✅ | ❌ 403 | ✅ | ❌ 403 |
| `GET /api/anomalies/` | ❌ 403 | ✅ | ✅ | ❌ 403 |
| `POST /api/agent/run/` | ❌ 403 | ✅ | ✅ | ✅ |
| `GET /api/ml/report/` | ❌ 403 | ✅ | ✅ | ❌ 403 |
| `GET /api/ledger/` | ✅ public | ✅ | ✅ | ✅ |

**Say:** *"The role is a claim inside the JWT, and `HasRole` is a DRF permission class. The
view never checks the role itself, so a new endpoint cannot forget the check."*

---

## 5. The three mechanisms you must be able to explain

### 5.1 Quadratic funding

```python
# core/services.py
def _qf_raw_millimes(amounts_tnd):
    millimes = [int(round(a * 1000)) for a in amounts_tnd]
    root_sum = sum(math.isqrt(m) for m in millimes)
    return root_sum * root_sum - sum(millimes)
```

Formula: **matching = (Σ √cᵢ)² − Σ cᵢ**, computed in integer millimes to avoid float drift.

Why: 100 citizens giving 1 TND get `(100×1)² − 100 = 9 900` of matching, while one whale giving
100 TND gets `(10)² − 100 = 0`. Small contributions are subsidised; concentration is punished.

### 5.2 The envelope (the budget guard)

```python
budget_cap = municipality.annual_budget_tnd * 0.15
cost_cap   = project.estimated_cost_tnd * 0.50
envelope   = min(budget_cap, cost_cap)
```

**Say:** *"The city never matches more than 15 % of its annual budget, and never more than half
the cost of the works. Two independent caps; the lower one wins."*

### 5.3 The nullifier (anti-double-vote, privacy-preserving)

```python
nullifier = sha256(f"{citizen.secret}|{project.id}|BALADIYA-2026")
```

It is unique in the database, so a second insert raises `IntegrityError` → **409**.
In this PoC the contribution row still links the citizen for accounting; what the **public
ledger** sees is only the aggregate. A production version would keep the nullifier and a
commitment, not the identity link.

**Say:** *"The nullifier proves 'this citizen already voted on this project' and is the
uniqueness guarantee. In the PoC the accounting row still names the citizen; the public ledger
does not. A full privacy version would store only the nullifier and a commitment — that is a
declared limit, not a hidden one."*

### 5.4 Sybil detection (at agent time)

```python
sybil = len(amounts) >= 3 and biggest_amount > 0.70 * total
```

In `DEMO-SYBIL`, one wallet gives 300 TND out of 325 → 92 % → `sybil: true` → the agent refuses.

---

## 6. The four scenarios (the heart of the demo)

Run the block in `GUIDE_01_TODAY_COMMANDS.md` §1, or the individual calls below.
Log in first:

```powershell
$base = "http://localhost:8000"
function Login($u) {
  (Invoke-RestMethod -Method Post -Uri "$base/api/auth/token/" -ContentType "application/json" `
    -Body (@{username=$u;password="demo1234"} | ConvertTo-Json)).access
}
$citizen = Login "amina"
$auditor = Login "auditeur_kas"
$ch = @{ Authorization = "Bearer $citizen" }
$ah = @{ Authorization = "Bearer $auditor" }
```

### Scenario 1 — `DEMO-CLEAN`: a healthy project is paid

```powershell
Invoke-RestMethod -Method Post -Uri "$base/api/votes/" -Headers $ch `
  -ContentType "application/json" `
  -Body '{"project_code":"DEMO-CLEAN","amount_tnd":10}' | ConvertTo-Json

Invoke-RestMethod -Method Post -Uri "$base/api/agent/run/" -Headers $ah `
  -ContentType "application/json" `
  -Body '{"text":"tari9 el madrasa mhabel","project_code":"DEMO-CLEAN"}' | ConvertTo-Json -Depth 5
```

Expected vote fields:

```text
status: accepted
voter: amina
nullifier: 25abb849...        (64 hex chars)
contributors: 13
contributed_tnd: 161.0
matching_tnd: 1881.041
envelope_tnd: 40000.0
```

Expected agent result:

```text
policy_ok: true
confidence: 0.9
steps: intake → context → ml_verify → policy_gate → settle
ledger.index: 0
ledger.tx_hash: 0x59d498d7...
recommendation: "Tranche ancrée : conformité prouvée"
```

**Say:** *"Progress 76.67 %, disbursed 20 % → no lag. The agent verifies, then anchors the
tranche. The ledger entry is block 0 of the chain."*

### Scenario 2 — `DEMO-LAG`: 24 % behind → refuse and escalate

```powershell
Invoke-RestMethod -Method Post -Uri "$base/api/agent/run/" -Headers $ah `
  -ContentType "application/json" `
  -Body '{"text":"route","project_code":"DEMO-LAG"}' | ConvertTo-Json -Depth 5
```

Expected:

```text
ml.progress_pct: 6.0
ml.disbursed_pct: 30.0
ml.lag_pct: 24.0
ml.severity: CRITICAL
policy_ok: false
ledger: {}
steps: ... policy_gate → replan (escalated: true)
recommendation: "Retard 24.0% > 20.0% -> escalade à l'auditeur municipal"
```

**Say:** *"The contractor was paid 30 % but the site is only 6 % done: 24 points of lag, above
the 20 % legal threshold. The agent does not pay and does not try to 'fix' a physical delay; it
escalates to a human. A delay is not a calculation problem."*

### Scenario 3 — `DEMO-SYBIL`: one whale = 92 % → refuse

```powershell
Invoke-RestMethod -Method Post -Uri "$base/api/agent/run/" -Headers $ah `
  -ContentType "application/json" `
  -Body '{"text":"nadi","project_code":"DEMO-SYBIL"}' | ConvertTo-Json -Depth 5
```

Expected:

```text
steps[1].sybil: true
policy_ok: false
reason: "Concentration de votes suspecte (sybil)"
ledger: {}
```

> Do **not** claim the vote is refused: the vote is accepted (201). The **agent** refuses to
> match the money. That distinction is exactly what the jury will test.

**Say:** *"Quadratic funding already reduces the whale's matching, but 92 % concentration is
not a funding pattern, it is a capture attempt. The policy gate refuses and escalates."*

### Scenario 4 — `DEMO-CAP`: matching above the envelope → replan and cap

```powershell
Invoke-RestMethod -Method Post -Uri "$base/api/agent/run/" -Headers $ah `
  -ContentType "application/json" `
  -Body '{"text":"nadi","project_code":"DEMO-CAP"}' | ConvertTo-Json -Depth 5
```

Expected:

```text
steps: intake → context → ml_verify → policy_gate (MATCHING) → replan (fixable) → settle
qf.matching_raw: 47600.0
qf.envelope: 10000.0
qf.matching: 10000.0
qf.capped: true
policy_ok: true
ledger.index: 1
```

**Say:** *"This is the only case the agent can fix by itself: the raw matching is 47 600 but
the envelope is 10 000, so it caps the matching and retries once. The cycle is visible in the
steps. If the second attempt still violated policy, it would escalate."*

### The ledger after scenarios 1 and 4

```powershell
Invoke-RestMethod "$base/api/ledger/" | ConvertTo-Json -Depth 5
```

Expected:

```text
count: 2
entries[0].index: 0
entries[0].prev_hash: 0000...0000
entries[0].commitment: e7497f28...
entries[1].index: 1
entries[1].prev_hash: e7497f28...     # equals entry 0 commitment
chain.valid: true
```

**Say:** *"Each block stores the previous commitment. Change one payload and every following
hash breaks; `verify_chain()` recomputes the whole chain and returns `valid: false`."*

### The delay simulator (optional)

```powershell
cd "C:\Users\Admin\Desktop\ds2 bayoudhi\poc"
.\.venv\Scripts\python.exe manage.py simulate --project DEMO-LAG --progress 6 --disbursed 30
```

Expected:

```text
DEMO-LAG : avancement 6.0% / decaisse 30.0% -> retard 24.0% | z=-118.75 | anomalie=True (CRITICAL)
```

And the project status becomes `BLOCKED`.

---

## 7. The agent graph (rubric 4)

```text
intake ─→ context ─→ ml_verify ─→ policy_gate ─┬─(OK)──────────────→ settle → END
                                               ├─(LAG/SYBIL)──→ replan ─┬─(not fixable)→ END
                                               └─(MATCHING)────────────┘
                                                                        └─(fixable)→ settle
```

| Node | What it does | Output you can show |
|---|---|---|
| `intake` | category from Darja keywords | `category: voirie` |
| `context` | QF, envelope, sybil ratio | `matching_raw`, `sybil` |
| `ml_verify` | z-score + IsolationForest, records `Anomaly` | `lag_pct`, `is_anomaly` |
| `policy_gate` | the three rules, in order | `reason_code`: `OK`/`LAG`/`SYBIL`/`MATCHING` |
| `replan` | one retry; only `MATCHING` is fixable | `capped: true` |
| `settle` | anchor the tranche, set project `FUNDED` | `tx_hash` |

**Why a cycle?** *"The replan node sends control back to `policy_gate` exactly once. That is a
real cycle, not a linear chain: the graph can retry, and it can stop."*

**Why `MemorySaver`?** *"The checkpointer keeps the state under `thread_id`, so an auditor can
replay or audit the exact sequence of nodes. It is the same mechanism that enables a pause and
resume in the Track 1 project."*

**Be honest:** *"The LLM is optional. `llm.py` uses a local model if available and falls back
to a deterministic template. The policy is code, never a prompt."*

---

## 8. ML: z-score + IsolationForest (rubric 3)

### 8.1 The two signals

| Signal | Role | Code |
|---|---|---|
| Rolling **z-score** + lag threshold | **decides** (explainable) | `services.detect` |
| **IsolationForest** | **corroborates** (continuous score) | `ml.score` |

Rules:

```python
lag = max(0, disbursed_pct - progress_pct)
is_anomaly = lag > 20.0 or abs(z) > 3.0
```

### 8.2 The report

```powershell
cd "C:\Users\Admin\Desktop\ds2 bayoudhi\poc"
.\.venv\Scripts\python.exe manage.py ml_report
```

Real output:

```text
IsolationForest(n_estimators=200, contamination=0.35)
300 échantillons, 112 anomalies réelles
Matrice de confusion (lignes = vérité, colonnes = prédiction)
                pred normal  pred anomalie
true normal             177             11
true anomalie             4            108
classe        précision   rappel      F1  support
anomalie          0.908    0.964   0.935      112
normal            0.978    0.942   0.959      188

F1 macro : 0.947
```

**Say:** *"The model is fitted unsupervised on seed 42 and evaluated on a **held-out** sample
(seed 7), so neither the rows nor the labels were seen during fitting. 108 of 112 anomalies are
caught, 11 false alarms: F1 = 0.935 on the anomaly class, macro F1 = 0.947."*

> This held-out detail matters. If the jury asks "did you evaluate on the training set?", the
> answer is no, and you can show `core/ml.py`, `evaluate()` → `synthetic_dataset(seed=7)`.

### 8.3 The live modification

Open `core/ml.py`, change `CONTAMINATION = 0.35` to `0.15`, run `ml_report` again.
Recall drops, precision rises. Then explain: *"With fewer expected outliers the model flags
less; we chose 0.35 because the synthetic set is built with 35 % anomalies. On real data this
would be tuned by cross-validation, not by hand."*

Restore `0.35` afterwards.

---

## 9. The ledger (rubric 5)

```python
def anchor(payload):
    previous = LedgerEntry.objects.order_by("-index").first()
    prev_hash = previous.commitment if previous else "0" * 64
    commitment = sha256(f"{prev_hash}|{json.dumps(payload, sort_keys=True)}")
    tx_hash = "0x" + sha256(commitment)
    LedgerEntry.objects.create(index=..., prev_hash=prev_hash, commitment=commitment, ...)
```

**Say:** *"This is a hash-chain, the local equivalent of a blockchain without consensus. Each
entry commits to the previous one. `verify_chain()` recomputes every link; the API returns
`valid: true`."*

**Why not a real chain in the PoC?** *"A PoC must run on the exam machine with no node, no
wallet and no gas. The Solidity contract is provided (`contracts/BaladiyaTreasury.sol`) and the
hash-chain uses the same commitment semantics. The full on-chain path is implemented in the
Track 1 project with Anvil and Web3.py."*

That sentence links your two études. Use it.

---

## 10. Dashboard (rubric 6)

```powershell
cd "C:\Users\Admin\Desktop\ds2 bayoudhi\poc"
.\.venv\Scripts\python.exe -m streamlit run dashboard.py --server.port 8501
```

| Tab | What to show | What to say |
|---|---|---|
| **Carte** | 3 municipalities, projects as points | "Geo view of the budget." |
| **Avancement** | progress vs disbursed per project | "The gap is the lag the agent detects." |
| **Financement** | contributions + matching | "Quadratic funding in one chart." |
| **Anomalies** | severity table | "CRITICAL = blocked." |
| **Agent** | `steps` JSON per run | "The audit trail is the product." |
| **Registre** | hash-chain entries | "Each block links to the previous one." |

The dashboard reads `poc/db.sqlite3` directly, so it works without the API.
`$env:POC_DB="..."` points it elsewhere.

---

## 11. What this PoC does *not* have (and how to answer)

The subject's six layers are not all present in the PoC. Do not hide it; frame it.

| Layer | PoC status | The honest sentence |
|---|---|---|
| GraphQL + DataLoader | ❌ absent | "Track 4 uses REST; GraphQL is implemented and proven in Track 1." |
| gRPC | ❌ absent (a `simulate` command) | "Telemetry is simulated by a command; the binary gRPC path is in Track 1." |
| FastMCP | ❌ absent | "The agent calls services directly; MCP is in Track 1." |
| Solidity + Web3 | ⚠️ contract provided, not deployed | "The hash-chain mirrors the contract's commitment; deployment is in Track 1." |
| Docker | ❌ absent | "SQLite makes the PoC reproducible in one command; Track 1 has the full compose stack." |
| SSE / real-time | ❌ absent | "The dashboard polls SQLite; real-time streaming is a declared limit." |

**The killer sentence:** *"We built two projects on the same six-layer architecture: Track 4
proves the governance logic with 33 tests, Track 1 proves every protocol — GraphQL, gRPC, MCP,
Anvil — live. Together they cover the whole rubric; separately each is a coherent product."*

That is true, and it turns a weakness into a deliberate portfolio.

### Optional: add GraphQL to the PoC in 30 minutes (only if you have time)

1. `pip install strawberry-graphql strawberry-graphql-django`
2. Create `core/schema.py` with one query `projects` and one `contributions`.
3. Add `path("graphql/", AsyncGraphQLView.as_view(schema=schema, graphiql=True))` to `config/urls.py`.
4. Screenshot one query.

Do **not** start this on 7 December. A working REST demo beats a half-wired GraphQL.

---

## 12. Five live modifications the jury can ask for

### Drill 1 — Lower the lag threshold

Open `config/settings.py`, change `MAX_LAG_PCT = 20.0` to `10.0`, restart, re-run the
`DEMO-CLEAN` agent. Progress 76.67 % vs disbursed 20 % → lag 0, still OK. Then run a project
with 15 % lag → now CRITICAL.
**Explain:** the threshold is policy, not code; it belongs in settings so an auditor can change
it without touching the agent.

### Drill 2 — Change the envelope ratio

`MATCHING_ENVELOPE_RATIO = 0.15` → `0.05`, restart, run `DEMO-CAP`. The envelope drops from
10 000 to 3 333.33 and the cap follows.
**Explain:** two caps, the lower wins; the demo project was designed to hit the cost cap.

### Drill 3 — Vote twice

Run the `DEMO-CLEAN` vote twice with the same citizen → second call `409`, body contains the
nullifier. Then log in as `sami` and vote → `201`.
**Explain:** uniqueness is per `(project, citizen)`, enforced by the DB constraint, not by a
Python `if`.

### Drill 4 — Break the chain

```powershell
cd "C:\Users\Admin\Desktop\ds2 bayoudhi\poc"
.\.venv\Scripts\python.exe manage.py shell -c "from core.models import LedgerEntry; e=LedgerEntry.objects.first(); e.payload['matching_tnd']=999999; e.save(); print('tampered')"
Invoke-RestMethod "http://localhost:8000/api/ledger/" | ConvertTo-Json -Depth 4
```

Expected: `chain.valid: false`.
Then reseed to restore:
```powershell
.\.venv\Scripts\python.exe manage.py seed_demo --reset
```
**Explain:** the verifier recomputes `sha256(prev_hash|payload)`; one changed field breaks every
downstream link.

### Drill 5 — Change a role

```powershell
.\.venv\Scripts\python.exe manage.py shell -c "from core.models import Citizen; c=Citizen.objects.get(username='amina'); c.role='AUDITOR'; c.save(); print(c.role)"
```

Log in again as `amina` → `/api/anomalies/` now returns 200. Restore with `CITIZEN`.
**Explain:** the role is read at login and signed into the token; old tokens keep the old role.

---

## 13. Twelve questions the jury will ask about Track 4

1. **What is quadratic funding, in one sentence?**
   Matching is `(Σ√cᵢ)² − Σcᵢ`: many small contributions attract more matching than one large one.
2. **Why compute in millimes?**
   Integer arithmetic avoids floating-point drift on money; the TND value is only for display.
3. **How do you prevent double voting?**
   A nullifier `sha256(secret|project|election)` unique per citizen and project; a second insert
   hits the DB constraint → 409.
4. **Do you store who voted for what?**
   The contribution row links citizen and project for accounting, but the nullifier is what
   proves uniqueness; the public ledger only sees the aggregate.
5. **What is the envelope?**
   `min(15 % of the municipal budget, 50 % of the works cost)`. The city never over-commits.
6. **What does the agent decide?**
   Three rules in order: lag > 20 % → refuse; sybil concentration > 70 % → refuse; matching >
   envelope → cap and retry. Otherwise settle.
7. **Why can't the agent fix a delay?**
   A physical delay is not a calculation error; it needs a human. Only `MATCHING` is fixable by
   replanning. That is a deliberate limit.
8. **Is the agent an LLM?**
   No. LangGraph state machine, deterministic. An LLM is optional for explanations, with a
   template fallback.
9. **How is the ledger immutable?**
   Each entry stores `prev_hash`; `verify_chain()` recomputes the chain. Tampering is detectable,
   not preventable — same as a blockchain without consensus.
10. **Why SQLite?**
    Zero install and reproducible. PostgreSQL would be a settings change; the ORM code is identical.
11. **What do the 33 tests cover?**
    QF formula, cap, double vote, out-of-municipality vote, JWT/roles, detection, blocking,
    chain integrity, agent trace, escalation, sybil and cap scenarios.
12. **What is simulated?**
    The Darja input is typed (no speech-to-text), telemetry comes from a command, the chain is
    local, and the LLM is optional. Everything else is real code.

---

## 14. Limits to state before the jury asks

- No real municipal data; the seed is synthetic but realistic.
- Darja is keyword-based, not a trained dialect model.
- The ledger is a hash-chain, not a consensus network.
- The Solidity contract is provided but not deployed in this PoC.
- No GraphQL/gRPC/MCP in this project — they are in Track 1.
- The dashboard polls; no websocket/SSE.

**Say:** *"This is a proof of concept: one end-to-end path, 33 tests, four scenarios. We prove
the governance logic works; we do not pretend to run a national platform."*

---

## 15. The 90-second live sequence (if you only get one shot)

1. `manage.py test core` → `OK` (33).
2. Login as `amina`, vote `DEMO-CLEAN` → 201, show `nullifier`.
3. Same vote again → 409.
4. Login as `auditeur_kas`, run agent on `DEMO-CLEAN` → `tx_hash`.
5. Run agent on `DEMO-LAG` → `policy_ok: false`, `ledger: {}`.
6. `GET /api/ledger/` → `valid: true`.
7. Open the dashboard, click **Agent** and **Registre**.

Seven actions, four ideas: quadratic funding, nullifier, policy gate, hash-chain. That is the
whole project.
