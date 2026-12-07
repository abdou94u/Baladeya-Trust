# Architecture — Baladiya-Trust (Track 4)

> Document de référence du PoC : couches, flux de données, correspondance avec
> le guide, et ce qui est réel vs simulé.

---

## 1. Vue d'ensemble

Baladiya-Trust est une chaîne de confiance pour le budget participatif d'une
municipalité tunisienne. Un citoyen propose un chantier en darja, la foule le
finance par **quadratic funding**, la télémétrie du chantier arrive en **gRPC**,
un **agent LangGraph** vérifie l'avancement avant de payer, une preuve de
résidence **ZK-style** protège le vote, et chaque tranche est ancrée dans un
**registre inviolable** (chaîne de hachages keccak + contrat Solidity optionnel).

```
┌──────────────┐   darja    ┌───────────────┐   QF + ZK   ┌──────────────┐
│  Citoyen     │ ─────────▶ │  REST / JWT   │ ──────────▶ │  PostgreSQL  │
│  (navigateur)│            │  (DRF)        │             │  / SQLite    │
└──────────────┘            └───────┬───────┘             └──────┬───────┘
                                    │                            │
                    ┌───────────────┴────────────┐               │
                    ▼                            ▼               │
            ┌──────────────┐            ┌──────────────┐         │
            │ GraphQL      │            │ Agent        │◀────────┘
            │ + DataLoader │            │ LangGraph    │
            │ (1 requête)  │            │ 6 nœuds      │
            └──────────────┘            └──────┬───────┘
                                               │ settle / escalate
                    ┌──────────────────────────┼──────────────────────┐
                    ▼                          ▼                      ▼
            ┌──────────────┐          ┌──────────────┐       ┌──────────────┐
            │ Registre     │          │ SSE broker   │       │ n8n webhook  │
            │ keccak + EVM │          │ /api/events/ │       │ (optionnel)  │
            └──────┬───────┘          └──────┬───────┘       └──────────────┘
                   │                         │
                   ▼                         ▼
            ┌──────────────┐          ┌──────────────┐
            │ Solidity     │          │ Dashboard    │
            │ (Anvil/      │          │ live HTML/JS │
            │  Ganache)    │          └──────────────┘
            └──────────────┘
```

### Télémétrie (chemin montant)

```
Simulateur ──gRPC stream──▶ grpc_service/server.py
   (HMAC)                        │
                                 ├─▶ Reading (bulk_create)
                                 ├─▶ detect_and_record()  (règles + IsolationForest)
                                 └─▶ si CRITIQUE : run_agent_loop() + emit_event("anomaly")
```

---

## 2. Couches et responsabilités

| Couche | Fichiers | Rôle |
|---|---|---|
| **Domaine** | `core/models.py` | 8 modèles : `Municipality`, `Citizen`, `Project`, `Contribution`, `Reading`, `Anomaly`, `LedgerEntry`, `AgentRun` |
| **Services** | `core/services.py` | Seam unique : QF, nullifier keccak, détection, registre, helpers du guide. Aucune vue n'écrit directement en base. |
| **Agent** | `core/agent.py` | Graphe LangGraph 6 nœuds + 1 cycle de correction, checkpointer mémoire, trace complète. |
| **REST** | `core/views.py`, `core/urls.py` | DRF + JWT, 4 rôles, votes, agent, registre, santé, dépôt de projet, télémétrie, approbation. |
| **GraphQL** | `graphql_api/` | Strawberry async + DataLoaders (preuve anti-N+1), limite de profondeur. |
| **gRPC** | `grpc_service/` | Ingestion télémétrie signée HMAC, audit de jalon. |
| **MCP** | `mcp_server/` | 2 ressources + 2 outils pour un agent LLM externe. |
| **Skills** | `skills/` | Darja clusterer, QF millimes, preuve ZK de résidence. |
| **Blockchain** | `blockchain/` | Merkle keccak, client Web3, déploiement solc, ABI. |
| **Temps réel** | `realtime/` | Broker SSE en mémoire + vue `StreamingHttpResponse`. |
| **Application** | `templates/dashboard/`, `core/assets.py` | SPA HTML/CSS/JS servie par Django : connexion, projets, votes, télémétrie, audit, registre. Les assets sont servis par une vue (ASGI ne sert pas `/static/`). |
| **Orchestration** | `docker-compose.yml`, `Dockerfile`, `entrypoint.sh` | web (uvicorn), gRPC, PostgreSQL, n8n, Anvil. |

---

## 3. Le seam `core/services.py`

Toute la logique métier passe par ce module. C'est ce qui permet de tester le
domaine sans HTTP, et de brancher l'agent sur des helpers stables.

| Fonction | Contrat |
|---|---|
| `qf_matching_raw(amounts_tnd)` | Matching brut `(Σ√cᵢ)² − Σcᵢ`, en millimes entiers |
| `qf_matching(amounts_tnd, envelope)` | Matching versé, plafonné par l'enveloppe |
| `qf_matching_millimes(c_millimes, env_millimes)` | Variante entière → `(versé, plafonné?)` |
| `normalize_matchings(matchings, budget)` | Répartition au prorata dans un budget global |
| `make_nullifier(secret, project_id, election)` | keccak `secret\|project\|election` (66 car., `0x…`) |
| `envelope_for(project)` | `min(15 % budget municipal, 50 % coût projet)` |
| `detect_and_record(project)` | Règles 20 % / z-score 3 + corroboration IsolationForest |
| `anchor(payload)` | Chaîne keccak locale + tentative on-chain (Anvil) |
| `verify_chain()` | Recalcule la chaîne, retourne `{valid, entries}` |
| `emit_event(muni, type, payload)` | SSE + webhook n8n (best-effort, jamais bloquant) |
| `run_agent_loop(...)` | Point d'entrée unique gRPC / n8n / REST |

**Invariants testés**
- `3 × 1 TND → 5 649 millimes` et `1 × 3 TND → 0` (guide).
- Un nullifier réutilisé est rejeté (contrainte `unique` + vérification).
- Toute modification d'une entrée du registre casse `verify_chain()`.

---

## 4. L'agent LangGraph

6 nœuds, un seul cycle de correction, `recursion_limit = 25`.

```
intake ──▶ context ──▶ ml_verify ──▶ policy_gate ──┬─ ok ──▶ settle ──▶ END
  │                          ▲                     │
  │                          └──── replan ◀────────┘ (1 seul retry)
  └─ (skill darja + QF)            │
                                   └─ escalade auditeur ──▶ END
```

| Nœud | Ce qu'il fait | Skills utilisés |
|---|---|---|
| `intake` | Normalise la darja, catégorise, détecte les doublons | `DarjaProposalClustererSkill` |
| `context` | Calcule l'enveloppe, le matching QF, le signal sybil, la preuve ZK | `QuadraticFundingMathSkill`, `ZKSoulboundResidencyVoterSkill` |
| `ml_verify` | Lit les lectures, calcule lag/z-score, corrobore IsolationForest | — |
| `policy_gate` | Décide : payer / replanifier / escalader | — |
| `replan` | Un seul retry ; si toujours hors politique → escalade | — |
| `settle` | Ancre la tranche (registre + EVM), statut `FUNDED`, événement SSE | — |

La trace est persistée dans `AgentRun.steps` et exposée par
`GET /api/agent/runs/<thread_id>/`.

---

## 5. Correspondance avec le guide (Phases 1–10)

Le PDF s'arrête à la Phase 10 (page 49). Les Phases 11+ (SSE, dashboard, n8n,
intégration, UML, slides, vidéo) ont été construites d'après l'architecture
décrite en section 0 du guide.

| Phase du guide | Livrable du PoC | État |
|---|---|---|
| 1. Docker, env, settings | `Dockerfile`, `docker-compose.yml`, `config/settings.py` | ✅ |
| 2. Modèles, JWT, rôles | `core/models.py`, `core/auth.py`, 4 rôles | ✅ |
| 3. `core/services.py` | seam complet + helpers | ✅ |
| 4. REST API | DRF + JWT + endpoints métier | ✅ |
| 5. `seed_demo` | 5 communes, 205 citoyens, 44 projets, 460 votes | ✅ |
| 6. GraphQL + DataLoader | Strawberry async, N+1 prouvé, profondeur limitée | ✅ |
| 7. gRPC + simulateur | proto, serveur HMAC, générateur déterministe | ✅ |
| 8. ML | IsolationForest + rapport P/R/F1 | ✅ |
| 9. Services, ZK, 3 skills | Merkle keccak, nullifier, 3 skills testés | ✅ |
| 10. MCP | 2 ressources + 2 outils (API `mcp` v2) | ✅ |
| 11+. SSE, dashboard, n8n | `realtime/`, `templates/dashboard/`, `n8n/` | ✅ (reconstruit) |
| UML / slides / vidéo | `docs/UML.md`, `docs/*.pptx`, `docs/VIDEO_SCRIPT.md` | ✅ |

### Adaptations de contrat

Le guide nomme `MunicipalityUnit` / `ProjectProposal` ; le PoC utilise
`Municipality` / `Project`. Les champs métier sont identiques. De même,
`mcp` v2 a renommé `FastMCP` en `MCPServer` ; le serveur gère les deux API.

---

## 6. Ce qui est réel vs simulé

| Élément | Réel | Simulé / simplifié |
|---|---|---|
| QF | formule exacte en millimes entiers | — |
| Nullifier | keccak réel, `unique` en base | — |
| Merkle | arbre keccak, paires triées, 1 000 feuilles testées | — |
| Registre | chaîne keccak recalculable | — |
| EVM | transaction réelle sur Ganache/Anvil (`on_chain=True`) | fallback hash local si pas de nœud |
| gRPC | serveur réel, signature HMAC vérifiée | télémétrie générée par simulateur |
| Agent | LangGraph réel, 6 nœuds, checkpointer | LLM optionnel (déterministe par défaut) |
| SSE | flux `text/event-stream` réel | broker en mémoire (1 processus) |
| STT darja | — | texte saisi (pas de reconnaissance vocale) |
| Embeds darja | similarité trigrammes + séquence | pas de modèle d'embedding |
| Preuve ZK | Merkle + nullifier (ZK-style) | pas de circuit zk-SNARK |

---

## 7. Démarrage (résumé)

```powershell
cd poc
.\.venv\Scripts\Activate.ps1
python manage.py migrate
python manage.py seed_demo --reset
python -m uvicorn config.asgi:application --host 127.0.0.1 --port 8000
```

Détails complets : `README.md`. Scénarios de démonstration : `docs/DEMO_SCENES.md`.
