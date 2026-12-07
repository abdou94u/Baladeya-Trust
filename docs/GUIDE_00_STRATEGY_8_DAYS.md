# GUIDE 00 — Strategy & 8-day plan (read this first)

> **Deadline: Tuesday 8 December 2026, 23:59 (Tunis).**
> Today is **Monday 30 November 2026**. You have **9 days** (Nov 30 + Dec 1→8).
> Oral defenses: **Dec 9–11**. Submission email: `homework.isg@gmail.com`.

---

## 1. What you have right now (verified on your PC)

I ran both projects on your machine. This is the real status, not the documentation's:

| Layer (rubric) | Track 1 — `tunisovereign-ds2-starter-template` | Track 4 — `poc` (Baladiya-Trust) |
|---|---|---|
| Django 6 + 7 models + 4 roles | ✅ working | ✅ working |
| JWT + RBAC | ✅ working | ✅ working |
| REST (DRF) | ✅ working | ✅ working |
| GraphQL + DataLoader | ✅ working (real DB) | ❌ to add |
| gRPC proto3 + DB persistence | ✅ working | ❌ to add |
| ML IsolationForest + P/R/F1 | ✅ working | ✅ working |
| LangGraph cyclic + checkpointer + interrupt | ✅ working | ✅ working |
| FastMCP (2 resources + 2 tools) | ✅ working | ❌ to add |
| Solidity + Web3.py | ✅ contract + client (offline fallback) | ⚠️ contract only |
| Streamlit dashboard | ✅ 6 tabs | ✅ 6 tabs |
| Tests | **9 pass** | **33 pass** |
| Docker Compose | ✅ db, redis, anvil, web, grpc, dashboard, n8n | ❌ not included |

**So you are not starting from zero.** The starter template was a skeleton; it now runs.
The Baladiya PoC was already ~90 % finished; its requirements were missing two packages
(now fixed).

---

## 2. The honest truth

Two complete 20-point capstones, built from scratch by a beginner, in 9 days, is **not possible**.
What *is* possible:

- **Track 4 (Baladiya)** is already a complete, tested, demonstrable project. Use it as your
  **main submission**: 33 tests, 4 named demo scenarios, dashboard, JWT, ML, LangGraph, ledger.
- **Track 1 (starter)** now runs end-to-end with every layer. Use it as your **second submission**
  and as the project you explain in the oral, because you can show every protocol live.

**Rule: never sacrifice the working demo for a missing feature.** A 15/20 with a video that plays
beats a 20/20 that crashes on stage.

---

## 3. Which project is "étude 1" and which is "étude 2"?

You told me you must do **both**. Treat them like this:

| | Étude 1 | Étude 2 |
|---|---|---|
| Folder | `tunisovereign-ds2-starter-template/` | `poc/` |
| Domain | Track 1 — water / agriculture (Kasserine, Sidi Bouzid, Gafsa) | Track 4 — municipal budget / public works |
| State | full stack, 9 tests | full stack, 33 tests |
| Your job | understand + defend + record | run + defend + extend if time |

They share the same 6 layers. **Learn a layer once, explain it twice.** That is the only way
to survive the workload.

---

## 4. Where the 20 points are

| Rubric | Points | Your status |
|---|---:|---|
| 1. UML + architecture justification | 2.50 | ❌ **you must draw 2 diagrams** |
| 2. Django core + JWT + REST + GraphQL + gRPC | 4.00 | ✅ code done, need screenshots |
| 3. ML anomaly + P/R/F1 | 2.50 | ✅ code done, need the metrics table |
| 4. LangGraph + MCP + 3 skills | 3.00 | ✅ code done, need the trace screenshot |
| 5. Solidity + ZK | 1.50 | ✅ code done, need the tx proof |
| 6. Dashboard + SSE + n8n + Docker | 1.50 | ✅ dashboard + Docker, n8n JSON ready |
| 7. **Individual oral defense** | **5.00** | ❌ **the real danger — prepare this** |

**The 5 oral points are worth more than any missing feature.** Spend at least 2 full days on
`GUIDE_04_ORAL_DEFENSE.md`.

---

## 5. Calendar (Nov 30 → Dec 8)

### Day 0 — Monday 30 Nov (today, 3 h)
- [ ] Run both projects with `GUIDE_01_TODAY_COMMANDS.md`.
- [ ] Fix anything that breaks (the guide has the fixes).
- [ ] Decide your **main** project for the video (recommended: Track 4).
- [ ] Create the Git branches: `git checkout -b etude1` and `git checkout -b etude2`.
- [ ] Write 5 questions for tomorrow.

### Day 1 — Tuesday 1 Dec (4 h) — Track 1, layers 1–2
- [ ] Read `backend/tunisovereign_core/models.py` and explain the 7 models in 2 min.
- [ ] Prove the 403: citizen token → `/api/v1/anomalies/` → 403; auditor → 200.
- [ ] Run the GraphQL query and count SQL queries (see Guide 02).
- [ ] Draw the **UML class diagram** (7 models + 4 roles).
- [ ] Draw the **sequence diagram** (Darja → agent → MCP → ZK → ledger).

### Day 2 — Wednesday 2 Dec (4 h) — Track 1, layers 3–4
- [ ] Run `python grpc_service/server.py` + `python grpc_service/client.py`.
- [ ] Show the 3 new rows in the DB (`readings`, `agent_runs`, `receipts`).
- [ ] Run `python backend/tunisovereign_core/ml_anomaly.py` and screenshot P/R/F1.
- [ ] Change `contamination=0.08` to `0.20` and explain what happens.

### Day 3 — Thursday 3 Dec (4 h) — Track 1, layers 5–6
- [ ] Run `agent/langgraph_agent.py` (escalation case).
- [ ] Run the `interrupt()` demo (`run_with_human_approval` + `resume_with_approval`).
- [ ] Show the MCP 2 resources + 2 tools.
- [ ] Run the dashboard, screenshot all 6 tabs.
- [ ] `docker compose config` (if Docker is installed) or explain the compose file.

### Day 4 — Friday 4 Dec (4 h) — Track 4 (Baladiya)
- [ ] `seed_demo --reset`, run the 4 scenarios (`DEMO-CLEAN`, `DEMO-LAG`, `DEMO-SYBIL`, `DEMO-CAP`).
- [ ] Run the 33 tests and screenshot the OK line.
- [ ] Record a 2-min screen capture of each scenario (raw material for the video).
- [ ] If time: add GraphQL or gRPC to the PoC (Guide 03, optional).

### Day 5 — Saturday 5 Dec (5 h) — slides + README
- [ ] 12–15 slides: problem, architecture, UML, protocols, ML metrics, agent trace, ZK proof,
      dashboard, demo, limits, conclusion.
- [ ] Export `.pptx` **and** `.pdf`.
- [ ] Update each `README.md` with the exact run commands.
- [ ] Put screenshots in `docs/screenshots/`.

### Day 6 — Sunday 6 Dec (4 h) — video
- [ ] Record a **5–10 min** `.mp4` using the script in Guide 04.
- [ ] Watch it once with the sound off: if it is understandable, it is good.
- [ ] Upload a private copy as backup (YouTube unlisted / Drive).

### Day 7 — Monday 7 Dec (4 h) — oral rehearsal
- [ ] 5 white defenses, 2 min each, chrono.
- [ ] Each member answers 10 questions from Guide 04.
- [ ] Fix the 3 weakest answers.

### Day 8 — Tuesday 8 Dec (2 h) — submit
- [ ] Clean the archive (no `.venv`, no `db.sqlite3`, no `.env`, no `__pycache__`).
- [ ] Name it exactly:
      `[DS2 2026-2027 - Track #X] Track Name - [Section] - [Group N & members].zip`
- [ ] Send to `homework.isg@gmail.com` **before 18:00** (not 23:59 — email delays happen).
- [ ] Keep the sent email as proof.

---

## 6. If you are a team of 4–5

Use the official split from the documentation (M1–M5). Each person owns one layer and must be
able to run + modify it alone:

| Person | Owns | Must be able to show |
|---|---|---|
| M1 | models, migrations, 4 roles, JWT, Docker, UML | change a role → 403 |
| M2 | REST, GraphQL, DataLoader, pagination | 1 SQL query for N items |
| M3 | proto, gRPC server, simulator, IsolationForest, P/R/F1 | inject an anomaly → CRITICAL |
| M4 | LangGraph, checkpointer, interrupt, FastMCP, 3 skills | replay a thread, resume an interrupt |
| M5 | Solidity, Web3, ZK, dashboard, SSE, n8n | show a tx hash + no private data on-chain |

If you are alone: do M1 + M2 + M4 well, demo M3 and M5, and say honestly what is simulated.

---

## 7. Submission checklist

Archive must contain:

- [ ] Source code (both projects or the one you submit).
- [ ] `README.md` with: install, migrate, seed, run, test, demo commands.
- [ ] `.env.example` (never `.env`).
- [ ] `docker-compose.yml` + `Dockerfile`.
- [ ] Slides `.pptx` + `.pdf` (UML, architecture, comparison matrices, screenshots, F1).
- [ ] Video `.mp4` 5–10 min.
- [ ] `docs/` with your UML exports and screenshots.
- [ ] A `LIMITS.md` (1 page): what is real, what is simulated. This earns maturity points.

**Never include:** `.venv/`, `db.sqlite3`, `__pycache__/`, `.env`, API keys.

PowerShell to build a clean archive (from the parent folder):

```powershell
cd "C:\Users\Admin\Desktop\ds2 bayoudhi"
Compress-Archive -Path "tunisovereign-ds2-starter-template","poc","docs" `
  -DestinationPath "DS2_2026-2027_Track4_Baladiya_et_Track1.zip" -Force
```

> Before zipping, delete `db.sqlite3` and `.venv` from the copies, or exclude them with
> `Get-ChildItem` + `Compress-Archive` on a cleaned copy.

---

## 7bis. The guide pack (read in this order)

| File | What it is | When |
|---|---|---|
| `GUIDE_00_STRATEGY_8_DAYS.md` | this page: strategy, calendar, submission | first |
| `GUIDE_01_TODAY_COMMANDS.md` | every command, expected output, troubleshooting | today, then every rehearsal |
| `GUIDE_02_ETUDE1_STARTER.md` | Track 1 layer by layer + live modifications + Q&A | days 1–3 |
| `GUIDE_03_ETUDE2_BALADIYA.md` | Track 4 run/demo + 4 scenarios + Q&A | day 4 |
| `GUIDE_04_ORAL_DEFENSE.md` | 5 pitches, 30 questions, 10 drills, video script | days 6–8 |

Verified on 30 Nov 2026: **33 tests OK** (PoC), **9 tests OK** (starter), GraphQL DataLoader
**1 SQL query**, interrupt approve/reject both work.

---

## 8. Fallback if you only have 3 days

1. Submit **Track 4 only** (33 tests, 4 scenarios, dashboard). It is the most complete.
2. Slides: 10 pages, no decoration.
3. Video: 6 minutes, 7 scenes from `docs/POC_7_JOURS.md` (but use the JWT commands from Guide 03).
4. Oral: learn Guide 04 by heart for the layers you own.
5. Say clearly: "We deliver a proof of concept, not the full platform" — that is a defensible,
   mature position.
