# Track 4 — Baladiya-Trust : plan détaillé, tâche par tâche, personne par personne

> **Débutant ? Lisez d'abord [`00_START_HERE.md`](./00_START_HERE.md).** Revenez ensuite ici pour votre page.
> Complément opérationnel de [`TRACK4_BALADIYA_TRUST_5P.md`](./TRACK4_BALADIYA_TRUST_5P.md)
> Équipe de 5 — sprint du **dimanche 29/11 au mardi 08/12/2026**
> Charge cible : **7 h/jour × 9 jours ≈ 63 h par personne**

---

## 1. Le projet en 10 lignes

Une plateforme Django 6 où un habitant d'une municipalité soumet une proposition de travaux
**en darja**, où les citoyens votent selon un **financement quadratique**, où un **agent LangGraph**
vérifie que le chantier avance vraiment (photos + télémétrie), où une **preuve ZK de résidence**
empêche le vote multiple, et où chaque tranche décaissée est **ancrée on-chain** avec un `tx_hash`
vérifiable — sans jamais exposer l'identité ou l'adresse d'un citoyen.

**Les 3 parcours qui doivent marcher le jour de la démo :**

| Parcours | Acteur | Résultat attendu |
|---|---|---|
| A. Proposition | Citoyen | Texte darja → proposition créée, dédupliquée, coût estimé |
| B. Vote + audit | Citoyen + Auditeur | Vote QF accepté, 2ᵉ vote rejeté (nullifier), alerte si retard > 20 % |
| C. Décaissement | Auditeur | Tranche libérée, `tx_hash` visible dans le dashboard en SSE |

---

## 2. Architecture cible et flux

```
                     ┌──────────────────────────── Django 6 (ASGI) ────────────────────────────┐
  Simulateur gRPC ──►│ grpc_service/server.py ──► ORM ──► ml/ (IsolationForest + z-score)      │
  (M3)               │                                                                          │
                     │ api/ (DRF)  ◄── darja-intent ──► agents/ (LangGraph + checkpointer)      │
  Citoyen / Auditeur │ graphql_api/ (Strawberry + DataLoader)                                   │
  (REST + GraphQL)   │ realtime/ (SSE)                                                          │
                     └───────────────┬──────────────────────────────┬───────────────────────────┘
                                     │ MCP JSON-RPC                 │ Web3.py
                              mcp_server/ + skills/ (M4)      blockchain/ (M5) ──► Anvil
                                     │                              │
                              dashboard/ (Streamlit + Plotly) ◄──────┘  + n8n webhooks
```

**Règle d'architecture :** aucun module n'appelle directement la base d'un autre. Tout passe par
`core/services.py` (fonctions Python pures, testables sans HTTP).

---

## 3. Arborescence du dépôt et propriétaire de chaque fichier

> Un seul propriétaire par fichier. Toute modification croisée passe par une PR relue par le propriétaire.

```
baladiya-trust/
├── docker-compose.yml                    M1
├── .env.example                          M1
├── Makefile                              M1
├── README.md                             M1 (rédaction) + tous (section de sa couche)
├── config/
│   ├── settings/{base,dev,test}.py       M1
│   ├── urls.py                           M1
│   └── asgi.py                           M1
├── accounts/
│   ├── models.py                         M1   (StakeholderUser)
│   ├── views.py  serializers.py          M1   (register / login / refresh / me)
│   ├── permissions.py                    M1   (4 classes de rôle)
│   └── tests/                            M1
├── core/
│   ├── models.py                         M1   (6 modèles)
│   ├── services.py                       M1   (contrat de service, section 5)
│   ├── management/commands/seed_demo.py  M1
│   └── admin.py                          M1
├── api/
│   ├── serializers.py  views.py  filters.py  urls.py   M2
│   └── tests/                                          M2
├── graphql_api/
│   ├── schema.py  types.py  loaders.py                 M2
│   └── tests/                                          M2
├── grpc_service/
│   ├── protos/works_progress.proto       M3  (figé J1)
│   ├── server.py  auth.py                M3
│   └── generated/                        M3
├── simulator/
│   ├── generate_telemetry.py             M3
│   └── inject_anomalies.py               M3
├── ml/
│   ├── isolation_forest.py  rolling_zscore.py  audit.py   M3
│   ├── evaluate.py                                        M3
│   └── tests/                                             M3
├── agents/
│   ├── state.py  graph.py  run.py        M4
│   ├── nodes/*.py                        M4
│   ├── checkpointer.py                   M4
│   └── tests/                            M4
├── mcp_server/baladiya_treasury_mcp.py   M4
├── skills/
│   ├── base.py  darja_clusterer.py  quadratic_funding.py  zk_residency_voter.py   M4
│   └── tests/                                                                     M4
├── blockchain/
│   ├── contracts/BaladiyaTreasury.sol    M5
│   ├── foundry.toml  test/BaladiyaTreasury.t.sol   M5
│   ├── zk/merkle.py                      M5
│   ├── scripts/deploy.py  services.py    M5
│   └── tests/                            M5
├── realtime/consumers.py  urls.py        M5 (+ M2 pour l'émission)
├── dashboard/app.py  pages/              M5
├── workflows/n8n/baladiya_alerts.json    M5
└── docs/
    ├── uml/class.puml  uml/sequence.puml  architecture.png   M1
    ├── metrics.md                                            M3
    ├── demo-script.md                                        M5
    └── slides/                                               M2
```

---

## 4. À figer le jour 1 (J1, dimanche 29/11) — 2 h en commun

Tant que ces 4 contrats ne sont pas commités sur `main`, **personne ne code en parallèle**.
M4 rédige, M2 et M5 relisent, M1 merge.

### 4.1 `grpc_service/protos/works_progress.proto`

```proto
syntax = "proto3";
package baladiya;

service WorksProgressService {
  rpc StreamProgress(stream ProgressPacket) returns (IngestAck);
  rpc AuditMilestone(AuditRequest) returns (AuditResponse);
}

message ProgressPacket {
  string site_code        = 1;   // ex: KAS-EL-07
  string proposal_code    = 2;   // ex: PROP-2026-0142
  string metric_type      = 3;   // PROGRESS | PHOTO | GEO | SPEND
  double value            = 4;
  string photo_hash       = 5;   // keccak256 de la photo, jamais la photo
  string geo_hash         = 6;   // H(lat|lng|salt)
  string iso_timestamp    = 7;
  string signature_hmac   = 8;
}

message IngestAck      { int32 accepted_count = 1; bool anomaly_triggered = 2; string agent_thread_id = 3; }
message AuditRequest   { string proposal_code = 1; string reason = 2; }
message AuditResponse  { string status = 1; string tx_hash = 2; string thread_id = 3; }
```

### 4.2 Schéma GraphQL (SDL de référence)

```graphql
type Query {
  municipality(code: String!): Municipality
  proposals(municipality: String, category: String): [ProjectProposal!]!
  agentExecution(threadId: String!): AgentLoopExecution
}

type Municipality {
  code: String!  name: String!  governorate: String!
  annualBudgetTnd: Decimal!
  projects: [ProjectProposal!]!
  anomalies(limit: Int = 10): [AnomalyEvent!]!
}

type ProjectProposal {
  code: String!  titleFr: String  category: String!
  estimatedCostTnd: Decimal!
  readings(limit: Int = 50): [Reading!]!
  votes: VoteSummary!
  zkReceipt: ZKReceipt
}

type VoteSummary { count: Int!  totalTnd: Decimal!  matchingTnd: Decimal!  capped: Boolean! }
type Reading     { timestamp: DateTime!  metricType: String!  value: Float! }
type AgentLoopExecution {
  threadId: String!  triggerSource: String!
  steps: [String!]!  confidence: Float!  receipt: ZKReceipt
}
type ZKReceipt { commitment: String!  txHash: String!  blockNumber: Int!  verified: Boolean! }
type AnomalyEvent { severity: String!  anomalyType: String!  score: Float!  detectedAt: DateTime! }
```

### 4.3 ABI Solidity (signatures exactes)

```solidity
function setRegistryRoot(bytes32 root) external;                                    // admin
function castVote(bytes32 nullifier, bytes32 leaf, bytes32[] calldata proof,
                  uint256 proposalId, uint256 amountMillimes) external;             // citoyen
function releaseTranche(uint256 proposalId, bytes32 commitment,
                        uint256 amountMillimes) external;                           // auditeur
function verifyResidency(bytes32 leaf, bytes32[] calldata proof) external view returns (bool);
event VoteCast(uint256 indexed proposalId, bytes32 nullifier);
event TrancheReleased(uint256 indexed proposalId, bytes32 commitment, uint256 amount, uint256 ts);
```

### 4.4 Signatures MCP et Skills (contrat Python)

```python
# mcp_server/baladiya_treasury_mcp.py
@mcp.resource("baladiya://municipality/{code}/budget-envelope")
def budget_envelope(code: str) -> dict: ...
@mcp.resource("baladiya://municipality/{code}/qf-rules")
def qf_rules(code: str) -> dict: ...
@mcp.tool()
def compute_quadratic_matching(contributions: list[float], budget: float, envelope: float) -> dict: ...
@mcp.tool()
def estimate_works_cost(category: str, surface_m2: float, governorate: str) -> dict: ...

# skills/base.py
class BaseAgentSkill(ABC):
    name: str
    version: str = "1.0.0"
    @abstractmethod
    def run(self, **kwargs) -> dict: ...
    def to_trace(self) -> dict: ...     # {"skill": name, "version": version, "ok": bool}
```

---

## 5. Le contrat de service partagé (`core/services.py`)

Ces 5 fonctions sont la **seule** couture entre les couches. Elles existent en `NotImplementedError`
dès J1 pour que tout le monde puisse coder contre elles.

```python
def create_proposal_from_intent(intent: dict, author) -> "ProjectProposal": ...      # M1
def audit_proposal(proposal_code: str, window_days: int = 7) -> dict: ...            # M3
def run_agent_loop(text: str, source: str, thread_id: str) -> dict: ...              # M4
def anchor_settlement(execution, commitment: str, amount_millimes: int) -> dict: ...  # M5
def emit_event(municipality_code: str, event: str, payload: dict) -> None: ...       # M5
```

**Interdits :**
- M2 n'écrit jamais dans `models.py` (PR vers M1).
- M3 n'appelle jamais le contrat.
- M4 n'écrit jamais de `Model.objects...` : il appelle `core.services`.
- M5 ne modifie pas `BaladiyaState` : il expose des fonctions que M4 appelle.

---

# FICHE M1 — Domain & Platform Architect

**Mission :** rendre le projet démarrable en une commande, et garantir que les données et les rôles
sont justes. **3.00 pts** (2.1 + 2.2 + 6.2).

### Fichiers possédés
`docker-compose.yml`, `.env.example`, `Makefile`, `config/**`, `accounts/**`, `core/models.py`,
`core/services.py`, `core/management/commands/seed_demo.py`, `docs/uml/**`

### Tâches exactes

| Jour | Tâche | Fichier / commande | Fini quand |
|---|---|---|---|
| J1 29/11 | Compose : `postgres:16`, `redis:7`, `anvil` (port 8545) | `docker-compose.yml` | `docker compose up -d` → 3 conteneurs `healthy` |
| J1 | Settings splittés + `.env.example` + `python-decouple` | `config/settings/*.py` | `python manage.py check` OK |
| J2 30/11 | `StakeholderUser` + 6 modèles + index + `TextChoices` | `accounts/models.py`, `core/models.py` | `makemigrations` + `migrate` sans warning |
| J2 | JWT : `register`, `login`, `refresh`, `me` ; claims `role`, `governorate`, `wallet_address` | `accounts/views.py` | `curl login` renvoie un access token décodable avec `role` |
| J3 01/12 | 4 permissions DRF : `IsCitizen`, `IsMunicipalAuditor`, `IsNationalAdmin`, `IsAgentService` | `accounts/permissions.py` | citoyen → endpoint auditeur = **403** (test) |
| J3 | `seed_demo` : 3 municipalités, 200 citoyens, 20 projets, 7 jours de readings, 5 anomalies étiquetées | `core/management/commands/seed_demo.py` | `--reset` idempotent, < 20 s |
| J4 02/12 | UML classes + séquence (PlantUML) + PNG architecture | `docs/uml/*.puml` | 1 classe UML par modèle, cardinalités exactes |
| J4 | `Makefile` (`up`, `migrate`, `seed`, `test`, `grpc`, `dash`, `chain`) + README quickstart | `Makefile`, `README.md` | un tiers démarre en < 10 min |
| J5 03/12 | CI : `ruff` + `pytest` + `manage.py check` | `.github/workflows/ci.yml` | pipeline vert |
| J6 04/12 | Intégration : résoudre les conflits de migrations, brancher `core/services.py` | — | `pytest` global vert |
| J7 05/12 | Durcissement : `SECURE_*`, CORS, throttling, `DEBUG=False` en prod | `config/settings/prod.py` | `check --deploy` sans critique |
| J8 06/12 | Séquence UML du loop agent + captures pour les slides | `docs/uml/sequence.puml` | export PNG dans `docs/` |
| J9 07/12 | Répétition : scénario « je change un rôle, le 403 tombe » | — | 2 min chrono |
| J10 08/12 | Archive + envoi avant 18:00 | — | accusé de réception |

### Tests à écrire (obligatoires)
```python
# accounts/tests/test_auth.py
def test_login_returns_role_claim(): ...
def test_refresh_rotates_token(): ...
def test_citizen_cannot_access_auditor_endpoint(): ...   # 403
def test_agent_service_cannot_login_with_password(): ...  # 403
# core/tests/test_models.py
def test_proposal_code_unique(): ...
def test_reading_index_exists(): ...                     # introspection
```

### Critères d'acceptation (à coller dans la PR)
```bash
docker compose up -d && python manage.py migrate && python manage.py seed_demo --reset
pytest accounts core -q          # 0 échec
curl -s -X POST localhost:8000/api/auth/login/ -d '{"username":"citoyen1","password":"demo1234"}' \
  | python -c "import sys,json,base64; t=json.load(sys.stdin)['access']; \
  p=t.split('.')[1]; print(json.loads(base64.urlsafe_b64decode(p+'=='))['role'])"   # -> CITIZEN
```

### Soutenance (2 min)
Montrer `models.py` → le diagramme UML → le test 403 → le `seed_demo`. Question piège :
« pourquoi `AbstractUser` et pas un `Profile` ? » (réponse : un seul `auth_user`, pas de jointure
supplémentaire, et `role` est nécessaire dès le token JWT).

### Plan B
Si Docker est indisponible en salle : `settings/dev_sqlite.py` + `anvil` en binaire local, et un
`docker-compose.yml` conservé pour la note 6.2.

---

# FICHE M2 — API Gateway Engineer

**Mission :** exposer les données en REST et en GraphQL, sans N+1, avec une doc utilisable.
**2.25 pts** (1.1 + 1.2).

### Fichiers possédés
`api/**`, `graphql_api/**`, `docs/slides/**`

### Tâches exactes

| Jour | Tâche | Fichier | Fini quand |
|---|---|---|---|
| J1 29/11 | Relire et valider le SDL GraphQL + les URLs REST | — | SDL commité |
| J2 30/11 | Serializers : `ProjectProposal`, `Vote`, `Reading`, `Anomaly`, `ZKReceipt` + validateurs métier | `api/serializers.py` | `estimated_cost_tnd > 0` refusé sinon 400 |
| J2 | ViewSets + routeur + pagination `PageNumber` + `django-filter` | `api/views.py`, `urls.py` | `/api/v1/proposals/?category=voirie` filtre |
| J3 01/12 | `POST /api/v1/votes/` : contrôle enveloppe + anti-double-vote applicatif | `api/views.py` | 2ᵉ vote même citoyen → 409 |
| J3 | `POST /api/v1/darja-intent/` : appelle `core.services.run_agent_loop` | `api/views.py` | renvoie `thread_id` + `status` |
| J4 02/12 | Types Strawberry + resolvers + `DataLoader` readings/votes | `graphql_api/types.py`, `loaders.py` | requête imbriquée OK |
| J4 | OpenAPI + Swagger UI (`drf-spectacular`) | `config/urls.py` (PR M1) | `/api/schema/swagger-ui/` s'ouvre |
| J5 03/12 | Tests N+1 : `django_assert_num_queries` constant | `graphql_api/tests/test_n_plus_1.py` | 20 projets = **même** nombre de requêtes que 2 |
| J6 04/12 | Brancher SSE : `emit_event` consommé par le dashboard | `api/views.py` | événement reçu côté client |
| J7 05/12 | Durcissement : throttling, pagination max 100, erreurs normalisées | `api/` | 429 après 100 req/min |
| J8 06/12 | Slides : matrices comparatives REST/GraphQL/gRPC | `docs/slides/` | 3 slides prêtes |
| J9 07/12 | Répétition : requête GraphQL live + preuve N+1 | — | 2 min chrono |
| J10 | Archive | — | — |

### Extraits de code attendus

```python
# graphql_api/loaders.py
class ReadingsByProjectLoader(DataLoader):
    async def batch_load_fn(self, project_ids):
        rows = WorksProgressReading.objects.filter(project_id__in=project_ids) \
            .order_by("project_id", "-timestamp")
        buckets = defaultdict(list)
        for r in rows: buckets[r.project_id].append(r)
        return [buckets.get(pid, [])[:50] for pid in project_ids]
```

```python
# api/serializers.py — validation métier
def validate(self, attrs):
    env = attrs["proposal"].municipality.annual_budget_tnd
    if attrs["amount_tnd"] > env * Decimal("0.10"):
        raise serializers.ValidationError("Contribution > 10 % du budget municipal.")
    return attrs
```

### Tests obligatoires
```python
def test_proposals_filter_by_category(): ...
def test_vote_twice_same_citizen_returns_409(): ...
def test_darja_intent_creates_agent_thread(): ...
def test_graphql_nested_query_uses_constant_queries(): ...
def test_graphql_rejects_query_over_depth_10(): ...
```

### Critères d'acceptation
```bash
pytest api graphql_api -q
curl -s localhost:8000/graphql/ -H 'Content-Type: application/json' \
  -d '{"query":"{ municipality(code:\"KAS\"){ projects { code votes { count matchingTnd } } } }"}' | jq
```

### Soutenance (2 min)
Requête GraphQL imbriquée en direct, puis montrer le compteur de requêtes SQL avant/après le
`DataLoader`. Question piège : « pourquoi garder REST si GraphQL existe ? » (webhooks, gRPC-like
clients mobiles, cache HTTP, et le `POST` d'intention qui n'est pas une lecture).

### Plan B
Si `strawberry-graphql-django` bloque : `strawberry.Schema` pur + resolvers manuels sur l'ORM
(même note, code plus long).

---

# FICHE M3 — Telemetry & ML Engineer

**Mission :** produire de la télémétrie réaliste, la faire entrer en gRPC, et prouver les anomalies
avec des métriques. **3.25 pts** (1.3 + 3.1 + 3.2).

### Fichiers possédés
`grpc_service/**`, `simulator/**`, `ml/**`, `docs/metrics.md`

### Tâches exactes

| Jour | Tâche | Fichier | Fini quand |
|---|---|---|---|
| J1 29/11 | Figer le `.proto` + cible `make proto` (`grpc_tools.protoc`) | `grpc_service/protos/` | `generated/` versionné, imports OK |
| J2 30/11 | Serveur gRPC : `django.setup()`, `sync_to_async`, port 50051 | `grpc_service/server.py` | `grpcurl list` répond |
| J2 | Simulateur : profil diurne (pompage 6h–18h), saisonnalité, bruit | `simulator/generate_telemetry.py` | 1 000 paquets en < 5 s |
| J3 01/12 | Injection d'anomalies **reproductibles** (`--seed 42 --inject 5`) | `simulator/inject_anomalies.py` | mêmes anomalies à chaque run |
| J3 | `IsolationForest` : features `[progress_pct, delta_24h, spend_ratio, photo_dup]` | `ml/isolation_forest.py` | `.fit()` sur 30 jours, `contamination=0.02` |
| J4 02/12 | Rolling z-score 14 jours + fusion des deux scores | `ml/rolling_zscore.py` | alerte si `|z| > 3` ou `if_score < -0.1` |
| J4 | `audit_proposal()` branché dans `core/services.py` | `ml/audit.py` | retourne `{is_anomaly, score, lag_pct, severity}` |
| J5 03/12 | Harnais d'évaluation : P/R/F1 + matrice de confusion + latence | `ml/evaluate.py` | `docs/metrics.md` généré |
| J6 04/12 | Intégration : le gRPC déclenche le loop agent sur `CRITICAL` | `grpc_service/server.py` | `IngestAck.anomaly_triggered=true` |
| J7 05/12 | Optimisation : batch insert `bulk_create`, index vérifiés | `ml/audit.py` | 10 k readings < 10 s |
| J8 06/12 | Courbe Figure 3 (Plotly) pour les slides | `ml/evaluate.py` | PNG + HTML exportés |
| J9 07/12 | Répétition : injection live d'un retard de 24 % | — | alerte en < 5 s |
| J10 | Archive | — | — |

### Détails techniques imposés

```python
# ml/isolation_forest.py
FEATURES = ["progress_pct", "delta_24h", "spend_ratio", "photo_dup"]

def score_proposal(proposal_code: str) -> dict:
    X = build_matrix(proposal_code, days=30)
    model = IsolationForest(n_estimators=200, contamination=0.02, random_state=42).fit(X)
    raw = model.decision_function(X)[-1]          # négatif = anormal
    z = rolling_zscore(X[:, 0], window=14)[-1]
    lag = max(0.0, expected_pct(proposal_code) - actual_pct(proposal_code))
    return {"if_score": float(raw), "z": float(z), "lag_pct": lag,
            "is_anomaly": raw < -0.1 or abs(z) > 3.0 or lag > 20.0}
```

**Seuils officiels du PDF à respecter :** retard > **20 %** vs tranche décaissée ; `|z| > 3` sur la
moyenne mobile 14 jours. Ne pas inventer d'autres seuils sans le noter dans `metrics.md`.

### Tests obligatoires
```python
def test_simulator_is_deterministic_with_seed(): ...
def test_injected_anomaly_is_detected(): ...          # rappel attendu = 1.0 sur les 5 injectées
def test_normal_week_has_no_false_positive(): ...     # <= 1 FP
def test_grpc_stream_ack_counts_packets(): ...
def test_audit_returns_lag_over_20(): ...
```

### Critères d'acceptation
```bash
make proto && python grpc_service/server.py &      # port 50051
python simulator/generate_telemetry.py --days 7 --inject 5 --seed 42
python ml/evaluate.py --report docs/metrics.md     # Precision/Recall/F1 affichés
pytest ml grpc_service -q
```

**Objectif chiffré :** Recall ≥ 0.90, Precision ≥ 0.85, F1 ≥ 0.87 sur le jeu injecté. Si en dessous,
c'est un point perdu en 3.2 — ajuster `contamination` et le seuil `lag`.

### Soutenance (2 min)
Lancer le simulateur, montrer le graphe, expliquer **pourquoi deux détecteurs** (IsolationForest =
multivarié non supervisé ; z-score = dérive lente interprétable par un auditeur). Question piège :
« sur quoi il est entraîné, votre modèle ? » → sur 30 jours de données **normales** synthétiques
seedées, pas sur les anomalies.

### Plan B
Si `grpcio` pose problème sous Windows : serveur gRPC en conteneur Docker Linux (déjà dans le
compose). Si le temps manque : garder `StreamProgress` + `AuditMilestone`, abandonner le unary
supplémentaire — la note 1.3 reste acquise.

---

# FICHE M4 — Agentic Orchestrator

**Mission :** remplacer tout `if/else` par un vrai graphe cyclique avec checkpoint, MCP et 3 skills
testés. **4.00 pts** (4.1 + 4.2 + 4.3). **Chemin critique — aucune tâche d'intégration.**

### Fichiers possédés
`agents/**`, `mcp_server/**`, `skills/**`

### Tâches exactes

| Jour | Tâche | Fichier | Fini quand |
|---|---|---|---|
| J1 29/11 | Figer `BaladiyaState` + signatures MCP/Skills | `agents/state.py` | commité sur `main` |
| J2 30/11 | `StateGraph` 7 nœuds + arêtes conditionnelles + `END` | `agents/graph.py` | `graph.get_graph().draw_mermaid()` lisible |
| J2 | `PostgresSaver` + table de checkpoints | `agents/checkpointer.py` | reprise après redémarrage OK |
| J3 01/12 | Nœuds `intake` (texte) et `context_mcp` (appel MCP) | `agents/nodes/` | trace JSON par étape |
| J3 | `BaseAgentSkill` + `DarjaProposalClustererSkill` (normalisation + similarité) | `skills/` | 2 textes proches → même `cluster_id` |
| J4 02/12 | `QuadraticFundingMathSkill` en **entiers** (`math.isqrt`, millimes) | `skills/quadratic_funding.py` | plafonnement + normalisation testés |
| J4 | `FastMCP` : 2 resources + 2 tools | `mcp_server/` | `python -m mcp_server.baladiya_treasury_mcp` démarre |
| J5 03/12 | Nœuds `ml_verify` (appelle M3) + `policy_gate` | `agents/nodes/` | violation → branche `replan` |
| J5 | `replan` : max 2 tours puis `interrupt()` d'escalade humaine | `agents/nodes/replan.py` | 3ᵉ tour → pause, pas de boucle infinie |
| J6 04/12 | Nœuds `zk_prove` + `settle` (appellent M5) | `agents/nodes/` | `tx_hash` persisté dans `OnChainZKReceipt` |
| J6 | `run.py` CLI + persistance `AgentLoopExecution` (steps, skills, MCP tools) | `agents/run.py` | une ligne par exécution en base |
| J7 05/12 | Tests : chaque skill + graphe complet avec LLM mocké | `*/tests/` | `pytest` vert **sans clé API** |
| J8 06/12 | Trace viewer (JSON exporté pour le dashboard M5) | `agents/run.py --export-trace` | fichier consommable par Streamlit |
| J9 07/12 | Répétition : rejeu d'un `thread_id` devant le jury | — | 2 min chrono |
| J10 | Archive | — | — |

### Le graphe exact à implémenter

```python
# agents/graph.py
g = StateGraph(BaladiyaState)
g.add_node("intake", intake_node)
g.add_node("context_mcp", context_mcp_node)
g.add_node("ml_verify", ml_verify_node)
g.add_node("policy_gate", policy_gate_node)
g.add_node("zk_prove", zk_prove_node)
g.add_node("settle", settle_node)
g.add_node("replan", replan_node)

g.set_entry_point("intake")
g.add_edge("intake", "context_mcp")
g.add_edge("context_mcp", "ml_verify")
g.add_edge("ml_verify", "policy_gate")
g.add_conditional_edges("policy_gate", route_policy,
    {"ok": "zk_prove", "violation": "replan"})
g.add_edge("zk_prove", "settle")
g.add_edge("settle", END)
g.add_conditional_edges("replan", route_replan,
    {"retry": "context_mcp", "escalate": END})

graph = g.compile(checkpointer=PostgresSaver.from_conn_string(DATABASE_URL))
```

**`route_policy` doit être une fonction pure testable** — c'est ce que le jury remplacera par un
`if/else` pour vérifier que ce n'est pas un `if/else` déguisé.

### MCP — contenu minimum

```python
@mcp.resource("baladiya://municipality/{code}/budget-envelope")
def budget_envelope(code: str) -> dict:
    """Enveloppe annuelle, consommée, disponible, par catégorie (TND)."""

@mcp.resource("baladiya://municipality/{code}/qf-rules")
def qf_rules(code: str) -> dict:
    """Barème : plafond citoyen, ratio de matching, budget total."""

@mcp.tool()
def compute_quadratic_matching(contributions: list[float], budget: float, envelope: float) -> dict:
    """QF en millimes : racines entières, plafond, normalisation, retourne le détail par projet."""

@mcp.tool()
def estimate_works_cost(category: str, surface_m2: float, governorate: str) -> dict:
    """Barème au m² par catégorie et coefficient régional."""
```

### QF en entiers (à recopier tel quel)

```python
def qf_matching(contribs_millimes: list[int], envelope_millimes: int) -> int:
    root_sum = sum(math.isqrt(c) for c in contribs_millimes)
    raw = root_sum * root_sum - sum(contribs_millimes)
    return min(raw, envelope_millimes)
```

### Tests obligatoires
```python
def test_clusterer_groups_darja_variants(): ...
def test_qf_matches_known_example(): ...              # 3 contributeurs -> valeur de référence
def test_qf_caps_at_envelope(): ...
def test_nullifier_reuse_blocks_second_vote(): ...    # via skill, pas via contrat
def test_graph_reaches_settle_on_clean_case(): ...
def test_graph_escalates_after_two_replans(): ...
def test_mcp_tool_is_discoverable(): ...              # liste des tools
```

### Critères d'acceptation
```bash
python -m agents.run --text "n7ebbou tari9 fikrina" --municipality KAS --thread demo-1
python -m agents.run --thread demo-1 --resume        # reprise depuis le checkpoint
pytest agents skills mcp_server -q                   # vert sans GROQ_API_KEY (LLM mocké)
```

### Soutenance (2 min)
`draw_mermaid` du graphe → rejeu du thread `demo-1` → montrer les 2 tours de `replan` → montrer le
checkpoint en base. Question piège : « où est le LLM là-dedans ? » (nœuds `intake` et `replan` ;
le reste est déterministe — c'est volontaire et c'est ce qui rend le système auditable).

### Plan B
Groq rate-limité : `LLM_PROVIDER=ollama` avec `llama3.1:8b`. Si PostgresSaver bloque : `MemorySaver`
en démo + capture d'écran du checkpoint Postgres pour la note.

---

# FICHE M5 — Trust & Experience Engineer

**Mission :** prouver sans révéler, et rendre visible. **2.50 pts** (5.1 + 5.2 + 6.1).
C'est le siège qui n'existe pas dans une équipe de 4.

### Fichiers possédés
`blockchain/**`, `realtime/**`, `dashboard/**`, `workflows/n8n/**`, `docs/demo-script.md`

### Tâches exactes

| Jour | Tâche | Fichier | Fini quand |
|---|---|---|---|
| J1 29/11 | `BaladiyaTreasury.sol` squelette + `foundry.toml` + Anvil dans le compose | `blockchain/` | `forge build` OK |
| J2 30/11 | `castVote` : Merkle + nullifier + `usedNullifiers` | `.sol` | `forge test` : double vote → revert |
| J2 | `merkle.py` : build tree, proof, verify (keccak256) | `blockchain/zk/merkle.py` | 1 000 feuilles, preuve vérifiée |
| J3 01/12 | `releaseTranche` : plafond, tranche unique, `onlyAuditor` | `.sol` | dépassement → revert |
| J3 | `deploy.py` + `services.py` : ancrage + création `OnChainZKReceipt` | `blockchain/scripts/` | `tx_hash` en base |
| J4 02/12 | Dashboard v1 : carte des municipalités (pydeck) + courbes (Plotly) | `dashboard/app.py` | 3 municipalités affichées |
| J4 | Page « Agent Trace » : lit l'export de M4 | `dashboard/pages/` | 7 nœuds visibles |
| J5 03/12 | SSE : `/events/municipality/{code}/` | `realtime/` | `curl -N` reçoit `anomaly`, `agent_step`, `tx_anchored` |
| J5 | Vérificateur on-chain : hash → statut + lien explorateur | `dashboard/pages/` | tx lisible |
| J6 04/12 | n8n : workflow JSON (webhook → alerte) + `emit_event` | `workflows/n8n/` | import JSON OK, webhook reçu |
| J7 05/12 | Preuve ZK de bout en bout : résidence + nullifier + commitment | `blockchain/` | 3 cas testés |
| J8 06/12 | `docs/demo-script.md` + captures haute résolution | `docs/` | 7 scènes minutées |
| J9 07/12 | Répétition : montrer un **revert** en direct | — | 2 min chrono |
| J10 | Archive | — | — |

### Conception ZK exacte (à implémenter telle quelle)

```python
# blockchain/zk/merkle.py
def leaf(secret: str, municipality_code: str, salt: str) -> bytes:
    return keccak(text=f"{secret}|{municipality_code}|{salt}")

def nullifier(secret: str, proposal_id: int, election_id: str) -> bytes:
    return keccak(text=f"{secret}|{proposal_id}|{election_id}")

# arbre binaire, feuilles triées, nœuds = keccak(left ‖ right), racine publiée on-chain
```

- **Résidence :** le contrat vérifie `leaf` ∈ arbre de la municipalité → prouve l'appartenance sans
  révéler l'adresse. Le `municipality_code` est dans la feuille, donc on ne peut pas voter ailleurs.
- **Anti-sybil :** `nullifier` unique par `(citoyen, proposition, élection)` ; réutilisation → revert.
- **Commitment de dépense :** `C = keccak(proposal_id ‖ total ‖ matching ‖ salt)` ancré dans
  `TrancheReleased`, stocké dans `OnChainZKReceipt.zk_commitment_hash`.

### Tests Solidity obligatoires
```solidity
function test_DoubleVoteReverts() public;
function test_InvalidMerkleProofReverts() public;
function test_TrancheOverBudgetReverts() public;
function test_OnlyAuditorCanRelease() public;
function test_ValidResidencyProofReturnsTrue() public;
function test_EventEmitsCommitment() public;
```

### Tests Python obligatoires
```python
def test_merkle_proof_roundtrip(): ...
def test_deploy_and_anchor_creates_receipt(): ...      # contre anvil local
def test_sse_emits_tx_anchored(): ...
```

### Critères d'acceptation
```bash
anvil --port 8545 &                       # ou docker compose up anvil
forge test -vv                            # 6/6
python blockchain/scripts/deploy.py --network anvil    # affiche l'adresse
curl -N localhost:8000/events/municipality/KAS/        # flux SSE
streamlit run dashboard/app.py                         # 4 pages
pytest blockchain realtime -q
```

### Soutenance (2 min)
Montrer la base : aucune colonne ne contient de nom/adresse/GPS en clair → montrer la racine Merkle
→ voter deux fois → **revert** → montrer le `tx_hash` dans le dashboard. Question piège :
« c'est du vrai ZK ? » → répondre honnêtement : *commitment + Merkle membership + nullifier*
(autorisé par le sujet §4.4) ; Circom/Groth16 est un stretch non nécessaire à la note.

### Plan B
Anvil indisponible : receipts pré-enregistrés en JSON + capture d'écran de `forge test`. Le contrat
reste la source de vérité pour la note 5.1.

---

## 6. Dépendances entre personnes (qui attend quoi, quand)

| Fournisseur → Consommateur | Objet | Date promise |
|---|---|---|
| M1 → M2 | `models.py` + migrations stables | J2 30/11, 12:00 |
| M1 → M4 | `core.services.create_proposal_from_intent` | J2 30/11, 18:00 |
| M2 → M4 | `POST /api/v1/darja-intent/` opérationnel | J3 01/12, 18:00 |
| M3 → M4 | `ml.audit.audit_proposal(code) -> dict` | J4 02/12, 12:00 |
| M4 → M5 | `settle()` renvoie `(commitment, amount)` | J6 04/12, 12:00 |
| M5 → M2 | lignes `OnChainZKReceipt` lisibles en GraphQL | J5 03/12, 18:00 |
| M4 → M5 | export de trace JSON pour Streamlit | J6 04/12, 18:00 |

**Règle :** si une dépendance est en retard de plus de 4 h, le consommateur code contre un **mock**
et on ne bloque pas. Le mock est remplacé en fin de journée.

---

## 7. Convention Git et rituels

```bash
# branches
main                  # protégée, merge uniquement via PR
feat/m1-platform      # une branche par personne, une PR par jour
feat/m2-api
feat/m3-telemetry-ml
feat/m4-agent
feat/m5-trust-ux
```

- **Commits :** `type(scope): message` → `feat(m4): add replan node with 2-turn cap`
- **PR :** titre = tâche du tableau, description = commande d'acceptation copiée + capture.
- **Revue :** le propriétaire du fichier touché approuve (voir §3).
- **9h00 :** stand-up 15 min — *hier / aujourd'hui / bloqué*.
- **18h00 :** démo 10 min sur `main` — chacun montre **sa** couche qui tourne.
- **Interdit :** `push` direct sur `main`, `models.py` modifié par un non-M1, secret commité.

`.gitignore` minimum : `.env`, `db.sqlite3`, `generated/`, `__pycache__/`, `*.pyc`, `node_modules/`,
`broadcast/`, `cache/`, `*.mp4` (via Git LFS si besoin).

---

## 8. Budget temps et critère de réussite

| Personne | Points | Charge estimée | Marge |
|---|---|---|---|
| M1 | 3.00 | 58 h | 5 h |
| M2 | 2.25 | 52 h | 11 h |
| M3 | 3.25 | 60 h | 3 h |
| M4 | 4.00 | 63 h | 0 h ⚠ |
| M5 | 2.50 | 56 h | 7 h |

**M4 est à 100 % de charge.** Deux conséquences :
1. M4 ne fait **aucune** revue de code hors de ses dossiers, aucune capture d'écran, aucune slide.
2. Si M4 dérape au J5, on lui retire la partie « replay/export de trace » (reprise par M5) — jamais
   le graphe ni les skills.

**Marge disponible :** M2 (11 h) et M5 (7 h) absorbent l'intégration du J6 et les imprévus.

---

## 9. Checklist finale par personne (à cocher le 07/12)

**M1** — `docker compose up` sur machine vierge ; 4 rôles ; 403 prouvé ; `seed_demo` idempotent ;
UML = modèles ; README en 10 min.

**M2** — GraphQL imbriqué ; N+1 prouvé constant ; Swagger ; 409 sur double vote ; 429 sur throttle.

**M3** — `make proto` ; 1 000 paquets ; 5 anomalies injectées détectées ; P/R/F1 ≥ 0.85/0.90 ;
courbe exportée.

**M4** — graphe 7 nœuds ; checkpoint rejoué ; 2 replans puis escalade ; MCP 2+2 ; 3 skills testés ;
aucune clé API requise pour `pytest`.

**M5** — 6 tests Foundry verts ; double vote revert ; preuve Merkle ; `tx_hash` en base ; SSE ;
dashboard 4 pages ; workflow n8n importable.

**Tous** — savent lancer **et** modifier leur couche en live, et expliquer une couche voisine en 60 s.
