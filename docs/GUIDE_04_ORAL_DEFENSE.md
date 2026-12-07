# GUIDE 04 — Oral defense, video script, and the 30 questions

> **5 of the 20 points are the individual oral.** That is more than GraphQL, gRPC and ZK
> combined. This guide is the highest-return document of the pack.
>
> Orals: **9–11 December 2026**. Format in the subject: live code walkthrough, parameter
> modification, individual Q&A. Assume **5–10 minutes per student**.

---

## 1. What the jury is actually scoring

They are not checking whether you memorised the code. They are checking four things:

1. **Do you know where you are in your own repository?** (Can you open the right file in 10 s?)
2. **Can you change one parameter and predict the effect?** (Not "run the demo" — *modify* it.)
3. **Do you know the boundary between real and simulated?** (Maturity.)
4. **Can you explain a trade-off, not just a definition?** ("Why this and not that?")

So the preparation is not "read the code". It is:

- one **2-minute pitch** per layer,
- one **live modification** per layer,
- one **honest limit** per layer.

---

## 2. The white-board map (draw this from memory)

```text
                    ┌──────────────────────────────┐
                    │  Layer 6 — Command center    │
                    │  Streamlit · n8n · Docker    │
                    └──────────────┬───────────────┘
                                   │ REST / GraphQL / SSE
                    ┌──────────────▼───────────────┐
                    │  Layer 1 — Django 6 + JWT    │
                    │  REST · GraphQL · gRPC edge  │
                    └───┬──────────┬──────────┬────┘
                        │          │          │
          ┌─────────────▼──┐  ┌────▼─────┐  ┌─▼──────────────┐
          │ Layer 2 — ML   │  │ Layer 3  │  │ Layer 4 — MCP  │
          │ IsolationForest│  │ LangGraph│  │ 2 res + 2 tools│
          │ + z-score      │  │ + skills │  │                │
          └────────────────┘  └────┬─────┘  └────────────────┘
                                   │ commitment
                    ┌──────────────▼───────────────┐
                    │  Layer 5 — Solidity + ZK     │
                    │  Anvil · Web3.py · hash-chain│
                    └──────────────────────────────┘
```

If you can draw this in 60 seconds and name one file per box, you have already won the visual
part of the oral.

---

## 3. The five 2-minute pitches (one per team member)

Each pitch has the same shape: **problem → mechanism → proof → limit**. Learn your own, and
learn the one-line version of the other four.

### M1 — Models, migrations, roles, JWT, Docker, UML

> "The domain has seven entities. A cooperative owns plots; a plot emits readings and anomalies;
> an agent execution produces exactly one on-chain receipt. The user is a custom `StakeholderUser`
> with four roles — coop member, regional auditor, national admin, agent service — because the
> separation of duties is the security model: a farmer must not read regional anomalies, an
> auditor must not administer users, the agent must not browse the admin.
>
> Authentication is JWT: the role and the governorate are signed **inside** the token, so the API
> is stateless. Authorisation is a DRF permission class, not an `if` in a view.
>
> **Proof:** I log in as `citizen_kas`, call `/api/v1/anomalies/`, and get 403; the same call with
> `auditor_kas` returns 200.
>
> **Limit:** the access token lives 8 hours and cannot be revoked before expiry; a real
> deployment would shorten it, add refresh rotation and a denylist."

**Files to open:** `backend/tunisovereign_core/models.py` (lines 6–16), `api_rest.py` (45–67),
`config/settings.py` (`SIMPLE_JWT`), `docker-compose.yml`.

### M2 — REST, GraphQL, DataLoader

> "The same data is exposed twice, on purpose. REST is for CRUD and for the dashboard's simple
> calls. GraphQL is for the nested view: one cooperative, its plots, their readings, in one round
> trip — no over-fetching, no under-fetching.
>
> The risk of GraphQL is N+1: one SQL query per thread id. I wrote a DataLoader: the batch
> function receives all keys and runs a single `WHERE thread_id IN (...)`. The proof script
> prints **SQL queries executed: 1** for three thread ids. Add ids, the count stays at 1.
>
> **Proof:** `scripts/prove_dataloader.py`.
>
> **Limit:** I did not add persisted queries or depth limiting; a public GraphQL endpoint would
> need both to resist abusive queries."

**Files:** `schema_graphql.py` (78–93), `api_rest.py` (114–136), `config/urls.py`.

### M3 — proto3, gRPC, simulator, ML, P/R/F1

> "Telemetry is high-frequency and typed, so it does not use JSON. The contract is a `.proto`
> file written before the code: `StreamTelemetry` is client-streaming — the sensor pushes frames,
> the server answers once with an aggregate acknowledgement.
>
> The server does not just print: it persists each reading, runs the agent on the batch, and
> stores the receipt, all in the same ORM as REST.
>
> The ML layer has two signals: a rolling z-score and a lag threshold **decide**, because they
> are explainable; IsolationForest **corroborates**, because it catches slow drifts that never
> cross a threshold. On 500 points with 40 injected anomalies, F1 = 0.85.
>
> **Proof:** `grpc_service/client.py` prints `accepted=3 anomaly=True`; `ml_anomaly.py` prints
> the P/R/F1 line.
>
> **Limit:** the anomalies are injected; there is no real SONEDE feed. And if I raise
> `contamination` to 0.20, precision collapses to 0.38 — false alarms cost auditors' time."

**Files:** `protos/tunisovereign.proto`, `grpc_service/server.py`, `ml_anomaly.py`.

### M4 — LangGraph, checkpointer, interrupt, FastMCP, skills

> "The agent is a cyclic state graph, not a chatbot. Intake parses the Darja request, anomaly
> checks the ML report, MCP computes the quota, the policy gate decides, and the graph either
> settles, replans once, or escalates.
>
> Two properties matter. First, `MemorySaver` checkpoints every step under a `thread_id`, so the
> execution is replayable and auditable. Second, `interrupt()` pauses a critical case for a human
> auditor; `Command(resume='approve')` continues the same thread, `reject` escalates. Same graph,
> two outcomes.
>
> MCP is the institutional boundary: the agent cannot invent a quota, it must call the
> `calculate_sovereign_quota_allocation` tool, which reads the official governorate policy.
> Two resources, two tools.
>
> **Proof:** `scripts/prove_interrupt.py` shows approve → receipt, reject → escalation.
>
> **Limit:** the LLM is optional and off by default; the policy is code, never a prompt."

**Files:** `agent/langgraph_agent.py` (165–200, 224–240), `mcp_server/tunisovereign_mcp.py`.

### M5 — Solidity, Web3, ZK, dashboard, SSE, n8n

> "The chain must verify a quota without seeing the citizen. The client builds a salted SHA-256
> commitment of `(node, approved_units, max_quota)`; only the hash and the public inputs go
> on-chain. The Solidity contract enforces `approvedUnits <= maxQuota`, so the check happens
> twice: off-chain in the MCP tool, on-chain in the contract. Defence in depth.
>
> The dashboard is the command center: map, telemetry, anomalies, agent trace, receipts, ML.
> It reads the same SQLite file as Django, so it survives an API crash, and switches to the live
> REST snapshot with one env var.
>
> **Proof:** `web3_zk_client.py` prints the commitment and the tx hash; the dashboard shows the
> six tabs.
>
> **Limit:** Anvil is local; there is no testnet deployment. The ZK part is a commitment plus a
> range check, not a full zk-SNARK circuit — and I say so."

**Files:** `contracts/web3_zk_client.py`, `TuniSovereignLedger.sol`,
`dashboard/streamlit_command_center.py`, `workflows/*.json`.

---

## 4. The 30 questions (with answers you can actually say)

### Architecture

**1. Why six layers?**
Separation of concerns: protocol edge, intelligence, agent, trust, and presentation can evolve
and be tested independently. A change in the ML model does not touch the API contract.

**2. Why Django and not FastAPI?**
Django gives the ORM, migrations, admin, auth and DRF in one coherent stack. For a 4-week
capstone, that is less glue code and fewer failure points. FastAPI would be better for a pure
inference microservice.

**3. Monolith or microservices?**
A modular monolith for the core, with gRPC and the dashboard as separate processes. That is the
right trade-off at this scale: one database, one deploy, but clean boundaries.

**4. What is the single point of failure?**
The database. In Docker Compose it is Postgres with a volume; in the demo it is SQLite. A real
deployment needs replication and backups.

**5. How would you scale to 24 governorates?**
Stateless Django behind a load balancer, Postgres with read replicas, Redis for cache and
channels, gRPC ingestion partitioned by governorate, and the agent workers on a queue.

### Django / REST

**6. What is a ViewSet?**
A class that groups list/create/retrieve/update/destroy for one model; the router generates the
URLs. It removes boilerplate but keeps explicit permissions.

**7. Where is pagination?**
DRF's default pagination on the ViewSets (`?page=`), configured in `REST_FRAMEWORK`. I did not
hand-roll it.

**8. How do you validate input?**
Serializers. `VoteInputSerializer` validates `project_code` and `amount_tnd` before the view
runs; invalid input never reaches the business logic.

**9. Why custom JWT claims?**
The role and governorate are needed on every request. Signing them avoids a DB lookup per call
and makes the token self-describing. The cost: a role change only applies at the next login.

**10. How do you test permissions?**
`APITestCase` with `force_authenticate` or a real token; assert 403 for the wrong role and 200
for the right one. That is one of the 33 tests.

### GraphQL

**11. REST and GraphQL in the same project — isn't that redundant?**
They serve different clients. REST is stable and cacheable for integrations; GraphQL is flexible
for the dashboard's nested reads. Both sit on the same ORM and the same permissions.

**12. What is N+1?**
One query to list N parents, then N queries for their children. In GraphQL it appears when a
resolver is called per item.

**13. How does your DataLoader fix it?**
It batches all keys of one tick into a single `WHERE id IN (...)` and returns results in the
same order as the keys. The proof script counts the SQL: 1 query for 3 ids.

**14. What is the cost of GraphQL?**
Query complexity and abuse. You need depth limits, cost analysis and persisted queries in
production. I state it as a limit.

### gRPC

**15. Why not REST for telemetry?**
Binary protobuf is smaller than JSON, HTTP/2 multiplexes, and the contract is typed and
versioned. For thousands of frames per minute, that matters.

**16. What is client streaming?**
The client sends many `TelemetryPacket` frames and the server answers once with an `IngestAck`.
It fits a sensor batch: one acknowledgement for a batch of readings.

**17. How do you handle a schema change?**
Add fields with new tag numbers, never reuse a tag. Protobuf is backward-compatible by design.

**18. Is gRPC encrypted?**
In production, TLS. Locally it is plaintext on localhost, which is fine for a demo and stated as
such.

### ML

**19. Why IsolationForest and not a classifier?**
We have almost no labelled anomalies. IsolationForest is unsupervised: it isolates rare points.
A classifier would need labels we do not have.

**20. What do precision and recall mean here?**
Precision: of the alerts, how many are real. Recall: of the real anomalies, how many we caught.
A false alarm costs an auditor's time; a miss costs public money.

**21. Why is F1 0.85 and not 1.00?**
Because the benchmark contains early drifts with one weak signal. A perfect score would mean the
benchmark is trivial, not that the model is perfect.

**22. What is `contamination`?**
The expected proportion of outliers. At 0.20 the model flags 100 points instead of 40: recall
0.95, precision 0.38. We keep 0.08 because false alarms are expensive.

**23. How do you avoid overfitting?**
The model is unsupervised (no labels), and the evaluation uses a held-out sample with a different
seed. On real data: time-based split and cross-validation.

### Agent / MCP

**24. Why LangGraph and not a simple function chain?**
Because the policy has a cycle: replan → re-check. And because a critical case must pause for a
human and resume later. A linear chain cannot do either cleanly.

**25. What is a checkpointer?**
A persistence layer for graph state, keyed by `thread_id`. It enables replay, audit, and
resume-after-interrupt.

**26. What is `interrupt()`?**
A pause primitive: the graph stops, surfaces a question, and waits. `Command(resume=value)`
continues from the checkpoint. It is not a `sleep` and not a blocking thread.

**27. What is MCP?**
Model Context Protocol: a standard way to expose resources (read) and tools (act) to an agent.
It prevents the agent from inventing institutional data: it must ask the tool.

**28. Could the agent be manipulated by the Darja text?**
The text only selects a category and an intent; the quota comes from the MCP tool, and the
policy gate is code. A malicious sentence cannot bypass the quota check.

### Blockchain / ZK

**29. Is this real zero-knowledge?**
No. It is a salted commitment plus a range check. A real zk-SNARK would prove
`approved_units <= max_quota` without revealing the units. We implement the commitment and the
contract check; we label the rest as a limit.

**30. Why a blockchain at all?**
Because the receipt must be verifiable by a third party who does not trust the municipality's
database. A hash-chain or a public chain gives that external verifiability. In the PoC it is a
hash-chain; in Track 1 it is Anvil + Web3.py.

---

## 5. The ten live drills (practise until < 60 s each)

| # | Drill | Command / action | What you say |
|---:|---|---|---|
| 1 | RBAC | citizen → `/anomalies/` → 403; auditor → 200 | "Permission class, not an if." |
| 2 | DataLoader | `scripts/prove_dataloader.py` | "1 SQL query for 3 ids." |
| 3 | GraphQL filter | `governorateCooperatives(governorate:"Gafsa")` | "One resolver, one filter." |
| 4 | ML sensitivity | `contamination=0.20` | "Precision 0.38, recall 0.95: the trade-off." |
| 5 | Interrupt | `scripts/prove_interrupt.py` | "Approve settles, reject escalates." |
| 6 | MCP tool | call `calculate_sovereign_quota_allocation` | "The agent cannot invent a quota." |
| 7 | ZK | `web3_zk_client.py` | "Only the hash and public inputs go on-chain." |
| 8 | Double vote | vote twice → 409 | "The nullifier is consumed." |
| 9 | Lag | agent on `DEMO-LAG` | "24 % lag → refuse, no payment." |
| 10 | Chain tamper | edit a ledger payload → `valid:false` | "One field breaks every downstream hash." |

If you can do all ten, you can survive almost any question, because every question maps to one
of them.

---

## 6. The video script (5–10 minutes)

Record at 1080p, 30 fps, with a clean desktop. Close Slack, Discord, notifications. Use a
microphone; bad audio loses more points than bad video.

### Scene 0 — Title (0:00–0:15)

**On screen:** title slide with project name, track, section, group members.
**Narration:** *"DS2 2026–2027, Track 4 Baladiya-Trust and Track 1 TuniSovereign-AI. We present
the architecture, then we run it live."*

### Scene 1 — Problem (0:15–0:45)

**On screen:** one slide, three bullets: opaque municipal budgets, contractor delays, citizen
distrust.
**Narration:** *"A citizen cannot see where the municipal budget goes, and a contractor can be
paid for work that is not done. Baladiya-Trust makes the vote quadratic, the payment conditional,
and the receipt verifiable."*

### Scene 2 — Architecture (0:45–1:45)

**On screen:** the six-layer diagram.
**Narration:** walk the layers bottom-up in one sentence each. Do not read the diagram; point at
it.

### Scene 3 — Tests (1:45–2:15)

**On screen:** terminal, `manage.py test core`.
**Narration:** *"33 tests cover the quadratic formula, the nullifier, the roles, the detection,
the chain and the four scenarios."* Let the `OK` appear, then cut.

### Scene 4 — Vote + nullifier (2:15–3:15)

**On screen:** PowerShell, login, vote, duplicate.
**Narration:** *"Amina votes 10 dinars. The server returns a nullifier. She tries again: 409.
The database constraint, not a Python `if`, is the guarantee."*

### Scene 5 — Agent refuses a delay (3:15–4:30)

**On screen:** agent on `DEMO-LAG`.
**Narration:** *"The site is 6 % done but 30 % paid: 24 points of lag. The agent refuses the
tranche and escalates. No ledger entry is created."* Show `policy_ok: false` and `ledger: {}`.

### Scene 6 — Agent caps the matching (4:30–5:15)

**On screen:** agent on `DEMO-CAP`.
**Narration:** *"47 600 of raw matching against a 10 000 envelope. The replan node caps it and
retries; this time it settles. The cycle is visible in the steps."*

### Scene 7 — Ledger (5:15–5:45)

**On screen:** `/api/ledger/`, then the Registre tab.
**Narration:** *"Each block stores the previous commitment. The verifier recomputes the chain and
returns valid."*

### Scene 8 — Track 1 protocols (5:45–7:30)

**On screen:** GraphiQL query, then gRPC client.
**Narration:** *"The same architecture, a second domain. GraphQL returns the nested co-op view
with one SQL query thanks to the DataLoader. gRPC ingests three binary frames and triggers the
agent."*

### Scene 9 — Interrupt (7:30–8:15)

**On screen:** `prove_interrupt.py`.
**Narration:** *"A critical anomaly pauses the graph. Approve: settlement. Reject: escalation.
Same thread, same checkpoint."*

### Scene 10 — Limits and conclusion (8:15–9:00)

**On screen:** the limits slide.
**Narration:** *"What is simulated: sensors, the LLM, and the chain when Anvil is down. What is
real: auth, REST, GraphQL, gRPC, ML, agent, MCP, ledger, dashboard. We deliver a reproducible
proof of concept, not a national platform — and every layer runs on a laptop with no paid
service."*

**End card:** repository structure, contact, thank you.

> Record the terminal at a readable font size (16–18 pt). Zoom the browser to 125 %. Do not
> scroll fast. Cut dead time in editing; keep the `OK` and the JSON visible for 2 seconds.

---

## 7. Delivery rules (the 5 points are often lost here)

1. **Never say "I don't know" and stop.** Say: *"I don't know off the top of my head, but here is
   how I would find out"* — then open the file or run the command.
2. **Never bluff a feature.** If it is not implemented, say "not implemented; here is the
   design". Bluffing is the fastest way to lose the jury.
3. **Name the file.** "In `agent/langgraph_agent.py`, the `interrupt()` is at line 126." That
   proves ownership.
4. **Predict before running.** "If I set contamination to 0.20, precision should drop." Then run.
   Prediction + verification is the signature of an engineer.
5. **Keep one hand on the keyboard.** Do not read slides. The jury is watching your hands.
6. **Answer in 30 seconds, then stop.** A long answer invites more questions.
7. **If two of you disagree, say "we chose X for this reason".** Never argue in front of the jury.

---

## 8. The day-before checklist

- [ ] Both projects run from a **fresh** clone/zip on a clean folder (no `.venv`).
- [ ] Both test suites pass (`33 OK`, `9 OK`).
- [ ] The 14 screenshots exist in `docs/screenshots/`.
- [ ] The video plays on another machine (codec H.264 + AAC).
- [ ] The slides exist as `.pptx` **and** `.pdf`.
- [ ] `LIMITS.md` is one page and honest.
- [ ] Each member can do their **2-minute pitch** without notes.
- [ ] Each member can do **3 drills** from §5.
- [ ] Each member can answer **10 questions** from §4.
- [ ] The archive contains no `.venv`, no `db.sqlite3`, no `.env`, no `__pycache__`.
- [ ] The email is ready with the exact subject line, and you send it **before 18:00 on 8 Dec**.

---

## 9. If you are alone (no team)

You will be asked all five pitches. Prioritise:

1. **M1 + M2** (models, JWT, REST, GraphQL) — the most likely questions.
2. **M4** (agent, interrupt, MCP) — the most impressive demo.
3. **M3 + M5** at demo level: run the commands, explain the output, state the limits.

Say once, early: *"I built and tested every layer myself; the parts I would extend first are the
real sensor feed and a zk-SNARK circuit."* That is a strong, honest position.

---

## 10. The one sentence to end on

> **"Every layer you saw runs locally, with no paid service, and every claim in this defense can
> be reproduced by one command in the README."**

If that sentence is true when you say it, you have earned the 5 points.
