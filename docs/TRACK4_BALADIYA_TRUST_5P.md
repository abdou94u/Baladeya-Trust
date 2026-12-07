# Track 4 — « Baladiya-Trust » : analyse & plan pour une équipe de 5

> DS2 2026–2027 — TuniSovereign-AI (ISG Tunis, Chaouki Bayoudhi)
> Domaine : budget participatif municipal, financement quadratique, preuve de résidence ZK
> **Deadline : mardi 8 décembre 2026, 23:59 (Tunis)** — il reste **10 jours** à partir du 29/11.
> **Détail opérationnel par personne :** [`TRACK4_PLAN_DETAILLE_5_PERSONNES.md`](./TRACK4_PLAN_DETAILLE_5_PERSONNES.md)

---

## 1. Ce que demande réellement le sujet (Track 4 décodé)

Le PDF impose **la même architecture en 6 couches pour les 8 tracks**. Choisir Track 4 ne réduit
donc pas le travail : seuls le domaine, les seuils ML et le contrat changent.

| Couche | Exigence générique | Traduction concrète pour Baladiya-Trust |
|---|---|---|
| 1. Backend & Auth | Django 6, `AbstractUser`, 4 rôles, SimpleJWT | Citoyen, Auditeur municipal, Admin ministère, Compte agent |
| 2. Multi-protocole | DRF + Strawberry GraphQL + gRPC proto3 | REST pour propositions/votes, GraphQL pour l'arbre budget→projets→tranches, gRPC pour la télémétrie de chantier |
| 3. Temps réel & UI | Channels (WS/SSE) + Streamlit/SPA | Carte des municipalités, avancement des chantiers, trace du loop agent, vérificateur de tx |
| 4. Agent | LangGraph cyclique + checkpointer + interrupt | Dédup Darja → QF → audit photo/télémétrie → preuve ZK → décaissement |
| 5. MCP + Skills | FastMCP (≥2 resources, ≥2 tools) + 3 skills testés | `BaladiyaTreasuryMCP` + 3 classes de skill |
| 6. ML | IsolationForest + rolling z-score + P/R/F1 | Retard d'avancement, votes sybil, photos dupliquées |
| 7. Chaîne & ZK | Solidity + Web3.py + commitment/ZK | `BaladiyaTreasury.sol` : tranches + nullifier anti-sybil |

### La boucle agent imposée par le sujet (Track 4)

```
Proposition citoyenne (Darja/Français)
   → Skill 1 : DarjaProposalClustererSkill      (dédup sémantique + estimation de coût)
   → MCP BaladiyaTreasuryMCP                    (enveloppes budgétaires, barème)
   → Skill 2 : QuadraticFundingMathSkill        (calcul du matching, plafonné)
   → Audit milestone : photo + télémétrie       (IsolationForest / z-score)
   → Skill 3 : ZKSoulboundResidencyVoterSkill   (résidence + nullifier)
   → BaladiyaTreasury.sol                       (décaissement de tranche + receipt)
```

### Seuils officiels à implémenter (Table 2 du PDF)

- **Retard d'avancement > 20 %** par rapport à la tranche déjà décaissée → anomalie.
- **Motif de vote sybil** (doublons de nullifier / même cluster) → rejet on-chain.
- Un projet dont le matching dépasse l'enveloppe est **plafonné**, pas rejeté.

---

## 2. Le vrai problème : 20 points, dont 5 en soutenance individuelle

| Bloc | Points | Conséquence pour l'équipe |
|---|---|---|
| Protocoles (REST/GraphQL/gRPC) | 3.5 | Le plus gros bloc « classique » : 2 personnes minimum |
| Modèles + JWT/RBAC | 2.5 | Fondation : doit être fini avant tout le reste |
| Simulateur + ML | 2.0 | Isolé, parallélisable, mais dépend des modèles |
| **LangGraph + MCP + Skills** | **4.0** | **Chemin critique** — ne jamais sous-staffer |
| Chaîne + ZK | 1.5 | Nouveauté à risque : prévoir un plan B (Merkle + nullifier) |
| Dashboard + SSE + n8n + Docker | 1.5 | Vitrine de la démo : c'est ce que le jury voit |
| **Soutenance individuelle** | **5.0** | Chaque membre doit savoir *exécuter et modifier* sa couche |

**Conclusion d'analyse :** avec 4 personnes, la couche 6 (chaîne/ZK + dashboard) est toujours
sacrifiée en dernier. **La 5ᵉ personne doit donc être un vrai propriétaire de cette couche**, pas un
renfort flottant. Sinon on paie 10 % de coordination en plus pour 0 point en plus.

---

## 3. Structure d'équipe à 5 (ownership vertical, pas horizontal)

Chaque personne possède **une tranche exécutable de bout en bout** + **un artefact de soutenance**.
Personne ne « aide » sur une couche dont il ne peut pas expliquer le code.

| # | Rôle | Périmètre technique | Points rubric | Livrable de soutenance |
|---|---|---|---|---|
| **M1** | Domain & Platform Architect | `models.py`, migrations, fixtures, `AbstractUser` + 4 rôles, SimpleJWT, permissions, `docker-compose.yml`, UML | 2.1 + 2.2 + 6.2 = **3.00** | Diagramme de classes + démo « je change un rôle, le 403 tombe » |
| **M2** | API Gateway Engineer | DRF ViewSets/serializers/filtres, Strawberry + DataLoader, OpenAPI, pagination | 1.1 + 1.2 = **2.25** | Requête GraphQL live + preuve « 1 requête SQL au lieu de N » |
| **M3** | Telemetry & ML Engineer | `tunisovereign.proto`, serveur gRPC, simulateur diurne/saisonnier, IsolationForest, rolling z-score, harnais P/R/F1 | 1.3 + 3.1 + 3.2 = **3.25** | Courbe de la Figure 3 + tableau de métriques |
| **M4** | Agentic Orchestrator | `StateGraph` (ReAct + Plan-and-Solve), checkpointer Postgres, `interrupt()` d'approbation, FastMCP (2 resources / 2 tools), 3 skills + tests | 4.1 + 4.2 + 4.3 = **4.00** | Trace du loop + rejeu d'un checkpoint + test d'un skill |
| **M5** | Trust & Experience Engineer | `BaladiyaTreasury.sol`, Web3.py, Anvil, Merkle + nullifier ZK, dashboard Streamlit/Plotly, SSE, webhooks n8n | 5.1 + 5.2 + 6.1 = **2.50** | `tx_hash` vérifié + preuve « aucune donnée perso on-chain » |

**Total : 15.00 pts techniques** (les 5 pts de soutenance se jouent individuellement sur ces mêmes tranches).

### Pourquoi ce découpage tient à 5

- M4 porte 4 pts : c'est assumé, c'est le cœur pédagogique et le chemin critique. Il est **libéré de
  toute tâche d'intégration**.
- M5 porte le moins de points mais le plus de risque : c'est le bon endroit pour la 5ᵉ personne, car
  c'est la couche qui saute quand on est 4.
- M2 et M5 se partagent la couche 3 (SSE) : M2 produit l'événement, M5 l'affiche.
- **Règle d'or :** chaque PR touchant une couche est relue par son propriétaire, même si elle vient d'un autre.

### Repli si le prof impose 4 personnes

Fusionner **M1 + M2** (backend/API, même chaîne d'outils) et garder M3, M4, M5. Le plan des jours
ci-dessous reste valable : M1 absorbe les tâches M2 à partir du jour 4.

---

## 4. Modèle de domaine spécifique Track 4

Le PDF fournit des modèles génériques (`CooperativeUnit`, `ResourceNodePlot`…). Voici la
traduction Baladiya, à garder aussi proche que possible du schéma imposé (le rubric 2.1 exige la
correspondance UML ↔ modèles).

```python
class StakeholderUser(AbstractUser):
    class Role(models.TextChoices):
        CITIZEN          = "CITIZEN",          "Citoyen / Habitant"
        MUNICIPAL_AUDITOR = "MUNICIPAL_AUDITOR", "Auditeur municipal"
        NATIONAL_ADMIN   = "NATIONAL_ADMIN",   "Admin ministère / tutelle"
        AGENT_SERVICE    = "AGENT_SERVICE",    "Agent IA & service MCP"

    role = models.CharField(max_length=24, choices=Role.choices, default=Role.CITIZEN)
    governorate = models.CharField(max_length=64, db_index=True, default="Kasserine")
    municipality_code = models.CharField(max_length=16, db_index=True, blank=True)
    wallet_address = models.CharField(max_length=42, blank=True, null=True)
    preferred_dialect = models.CharField(max_length=16, default="ar-TN")

class MunicipalityUnit(models.Model):          # ex-CooperativeUnit
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=120)
    governorate = models.CharField(max_length=64, db_index=True)
    annual_budget_tnd = models.DecimalField(max_digits=14, decimal_places=2)
    registry_merkle_root = models.CharField(max_length=66, blank=True)  # racine ZK
    contract_address = models.CharField(max_length=42, blank=True)

class ProjectProposal(models.Model):           # ex-ResourceNodePlot
    municipality = models.ForeignKey(MunicipalityUnit, on_delete=models.CASCADE, related_name="projects")
    author = models.ForeignKey(StakeholderUser, on_delete=models.CASCADE, related_name="proposals")
    proposal_code = models.CharField(max_length=32, unique=True)
    category = models.CharField(max_length=64)          # voirie, école, éclairage, déchets
    title_darja = models.TextField()
    title_fr = models.TextField(blank=True)
    estimated_cost_tnd = models.DecimalField(max_digits=12, decimal_places=2)
    allocated_share_pct = models.FloatField(default=0.0)
    is_tranche_active = models.BooleanField(default=False)

class WorksProgressReading(models.Model):      # ex-TelemetryReading
    class MetricType(models.TextChoices):
        PROGRESS_PCT = "PROGRESS", "Avancement physique (%)"
        PHOTO_HASH   = "PHOTO",    "Empreinte photo de chantier"
        GEO_FENCE    = "GEO",      "Présence géo du chantier"
        SPEND_TND    = "SPEND",    "Dépense engagée (TND)"
    project = models.ForeignKey(ProjectProposal, on_delete=models.CASCADE, related_name="readings")
    timestamp = models.DateTimeField(db_index=True)
    metric_type = models.CharField(max_length=16, choices=MetricType.choices)
    value = models.FloatField()
    ingestion_protocol = models.CharField(max_length=16, default="gRPC")
    class Meta:
        indexes = [models.Index(fields=["project", "metric_type", "-timestamp"])]
```

Plus les trois modèles imposés, inchangés dans leur esprit :
`AnomalyAndForecastEvent`, `AgentLoopExecution`, `OnChainZKReceipt`.

**Contraintes à ne pas oublier (rubric 2.1) :** `TextChoices` partout, index composites,
`unique=True` sur les hashes, `on_delete` explicite, et un diagramme UML qui correspond **ligne à ligne**.

---

## 5. Spécification de la boucle LangGraph

```python
class BaladiyaState(TypedDict):
    thread_id: str
    intake_text: str
    intake_source: str          # DARJA_VOICE | SMS | GRPC_ALERT | SCHEDULED_AUDIT
    intent: dict                # {category, municipality, cost_estimate, cluster_id}
    budget_context: dict        # enveloppes + barème QF (via MCP)
    ml_verdict: dict            # {is_anomaly, score, lag_pct, severity}
    qf_result: dict             # {contributions, matching, capped}
    zk_proof: dict              # {commitment, nullifier, merkle_path}
    policy_ok: bool
    recommendation: str
    confidence: float
    retries: int
```

| Nœud | Rôle | Sortie |
|---|---|---|
| `intake` | Whisper/Groq si audio, sinon texte ; normalise Darja → JSON | `intent` |
| `context_mcp` | `BaladiyaTreasuryMCP` : enveloppe, barème, historique | `budget_context` |
| `ml_verify` | IsolationForest + z-score sur avancement/votes | `ml_verdict` |
| `policy_gate` | `matching ≤ enveloppe` **et** pas de sybil **et** pas de retard > 20 % | `policy_ok` |
| `zk_prove` | Merkle + nullifier (ou Circom en stretch) | `zk_proof` |
| `settle` | Web3.py → `releaseTranche()` | `tx_hash` |
| `replan` | auto-correction : plafonne, alerte l'auditeur, `retries += 1` | retour `context_mcp` |

Arêtes : `intake → context_mcp → ml_verify → policy_gate`, puis
`policy_gate --ok--> zk_prove → settle → END` et `policy_gate --violation--> replan → context_mcp`.
**Maximum 2 replans** puis escalade humaine (`interrupt()`), sinon la démo boucle et le jury le voit.

Checkpointer : `PostgresSaver` en démo, `MemorySaver` en test. Le rubric 4.1 exige un vrai
`StateGraph`, un routage conditionnel **et** un checkpointing visible.

---

## 6. Surface MCP et les 3 skills

```
BaladiyaTreasuryMCP
├── resource  baladiya://municipality/{code}/budget-envelope
├── resource  baladiya://municipality/{code}/qf-rules
├── tool      compute_quadratic_matching(contributions: list[float], budget: float) -> dict
└── tool      estimate_works_cost(category: str, surface_m2: float, governorate: str) -> dict
```

```python
class DarjaProposalClustererSkill:      # dédup sémantique + normalisation Darja
    def run(self, text: str, municipality: str) -> dict: ...

class QuadraticFundingMathSkill:        # formule QF + plafonnement + arrondi entier
    def run(self, contributions: dict[str, float], envelope: float) -> dict: ...

class ZKSoulboundResidencyVoterSkill:   # Merkle inclusion + nullifier + commitment
    def run(self, citizen_secret: str, municipality: str, proposal_id: int) -> dict: ...
```

**Formule QF (à coder en entiers pour éviter les flottants on-chain) :**

```
matching_p = (Σ_i √c_ip)² − Σ_i c_ip
matching_p = min(matching_p, envelope_p)
matching_p = budget × matching_p / Σ_p' matching_p'      # normalisation si budget insuffisant
```

Chaque skill doit avoir **au moins 2 tests unitaires** (cas nominal + cas limite : enveloppe
dépassée, nullifier déjà consommé). Le rubric 4.3 note la réutilisabilité, pas la longueur.

---

## 7. Couche ZK : la version réaliste en 10 jours

Le PDF autorise explicitement les **« Python ZK Hash Commitments »** — inutile de sortir Circom
pour la soutenance. La conception la plus solide et la plus rapide :

1. **Registre municipal en arbre de Merkle.** `leaf_i = keccak256(secret_i ‖ municipality_code ‖ salt_i)`.
   La racine est publiée on-chain à l'initialisation. Aucune adresse, aucun nom.
2. **Preuve de résidence.** Le citoyen fournit `leaf` + chemin de Merkle ; le contrat vérifie
   l'appartenance à la racine de *sa* municipalité. Il prouve « j'habite ici » sans révéler où.
3. **Anti-sybil.** `nullifier = keccak256(secret_i ‖ proposal_id ‖ election_id)`. Le contrat stocke
   `usedNullifiers` : un second vote avec le même nullifier revert. C'est la preuve « soulbound ».
4. **Commitment de dépense.** `C = keccak256(proposal_id ‖ total_contrib ‖ matching ‖ salt)` ancré
   avec `tx_hash`, stocké dans `OnChainZKReceipt`.

**Stretch (seulement si tout est vert le 5/12) :** circuit Circom de range proof
`contribution ≤ plafond_citoyen`, ou Groth16 via SnarkJS. À ne pas tenter avant l'intégration.

---

## 8. Contrat Solidity (squelette)

```solidity
contract BaladiyaTreasury {
    struct Tranche { uint256 released; uint256 total; bytes32 commitment; uint256 ts; bool done; }

    bytes32 public registryRoot;
    mapping(bytes32 => bool) public usedNullifiers;   // anti-sybil
    mapping(uint256 => Tranche) public tranches;

    event VoteCast(uint256 indexed proposalId, bytes32 nullifier);
    event TrancheReleased(uint256 indexed proposalId, bytes32 commitment, uint256 amount, uint256 ts);

    function castVote(bytes32 nullifier, bytes32 leaf, bytes32[] calldata proof,
                      uint256 proposalId, uint256 amount) external;

    function releaseTranche(uint256 proposalId, bytes32 commitment, uint256 amount)
        external onlyAuditor;   // require amount <= tranche budget

    function verifyResidency(bytes32 leaf, bytes32[] calldata proof) public view returns (bool);
}
```

`releaseTranche` doit **revert** si `amount` dépasse l'enveloppe ou si la tranche est déjà libérée.
C'est le test que le jury demandera en live.

---

## 9. Surface API (à figer le jour 1)

| Protocole | Endpoints / messages |
|---|---|
| REST | `POST /api/auth/{register,login,refresh}/`, `POST /api/v1/darja-intent/`, `GET/POST /api/v1/proposals/`, `POST /api/v1/votes/`, `GET /api/v1/milestones/`, `GET /api/v1/anomalies/`, `GET /api/v1/zk-receipts/` |
| GraphQL | `municipality(code){ budget projects { milestones readings votes } agentExecutions { trace } zkReceipts { txHash commitment } }` + `DataLoader` sur `readings` et `votes` |
| gRPC | `service WorksProgressService { rpc StreamProgress(stream ProgressPacket) returns (IngestAck); rpc AuditMilestone(AuditRequest) returns (AuditResponse); }` |
| SSE | `/events/municipality/{code}/` : `anomaly`, `agent_step`, `tx_anchored` |

Le `ProgressPacket` doit contenir `site_code`, `progress_pct`, `photo_hash`, `geo_hash`,
`iso_timestamp`, `signature_hmac` — c'est ce qui alimente l'audit ML.

---

## 10. Plan de sprint : 29 novembre → 8 décembre (5 lanes en parallèle)

**Jour 0 (dim. 29/11) — tout le monde :** geler les contrats d'interface (proto, schéma GraphQL,
ABI du contrat, signatures MCP). Tant que ces 4 fichiers ne sont pas commités, personne ne code
en parallèle. Créer `docker-compose.yml` + `.env.example` + squelette Django.

| Jour | M1 Platform | M2 API | M3 Telemetry/ML | M4 Agent | M5 Trust/UX |
|---|---|---|---|---|---|
| **30/11** | modèles + migrations + admin | DRF serializers + ViewSets | `proto` + stubs générés | `StateGraph` squelette | Anvil + déploiement contrat vide |
| **01/12** | JWT + 4 rôles + permissions | GraphQL types + resolvers | serveur gRPC + simulateur | checkpointer Postgres | `castVote` + nullifier |
| **02/12** | fixtures + UML final | DataLoader + pagination | IsolationForest v1 | nœuds `intake`/`context_mcp` | dashboard v1 (carte + courbes) |
| **03/12** | docker + README + seed | OpenAPI + tests API | z-score + harnais P/R/F1 | MCP server + 3 skills | Web3.py + receipt Django |
| **04/12** | **intégration** : tous les endpoints sur la même DB | | | | |
| **05/12** | durcissement + CI | SSE + n8n webhooks | rapport métriques | replan loop + interrupt | preuve ZK de bout en bout |
| **06/12** | vidéo (scènes 1–3) | vidéo (scènes 4–5) | vidéo (scène 6) | vidéo (scène 7) | slides + captures |
| **07/12** | **répétition générale** + 5 soutenances blanches de 5 min | | | | |
| **08/12** | buffer, archive `.zip`, envoi **avant 18:00** | | | | |

**Règle de synchronisation :** stand-up de 15 min à 9h, démo de 10 min à 18h. Si une lane est
rouge deux jours de suite, on applique la liste de coupe (section 12), pas on ajoute des heures.

---

## 11. Définition de « terminé » par couche

- [ ] **M1** : `docker compose up` sur machine vierge → migrations OK, 4 utilisateurs de rôles différents, 403 prouvé.
- [ ] **M2** : requête GraphQL imbriquée < 200 ms et **nombre de requêtes SQL constant** quand on ajoute des projets.
- [ ] **M3** : 1 000 paquets simulés ingérés, P/R/F1 affichés, anomalie injectée détectée.
- [ ] **M4** : trace complète rejouable depuis `thread_id`, checkpoint visible, `interrupt()` déclenché sur violation.
- [ ] **M5** : `tx_hash` cliquable, nullifier réutilisé → revert, dashboard rafraîchi en SSE.

---

## 12. Liste de coupe (ordre exact, si retard au 4/12)

1. Circom/Groth16 → **Merkle + nullifier** (déjà le plan par défaut).
2. SPA React/Vue → **Streamlit seul**.
3. n8n → **webhook documenté + script Python** équivalent.
4. WebSockets → **SSE seul** (moins de code ASGI).
5. gRPC streaming → **unary + un seul stream client** (garder la note 1.3).
6. **Jamais** : le bloc agent (4.0), les 3 protocoles (3.5), la démo live.

---

## 13. Préparation à la soutenance (5 pts individuels)

Chaque membre doit pouvoir, **sans slides** : lancer sa couche, montrer le code, changer un
paramètre et expliquer l'effet. Questions les plus probables :

| Membre | Question piège probable |
|---|---|
| M1 | « Pourquoi `AbstractUser` et pas un profil séparé ? » / « Que se passe-t-il si je supprime un auditeur ? » |
| M2 | « Montrez que le DataLoader évite le N+1. » / « Pourquoi GraphQL *et* REST ? » |
| M3 | « Votre IsolationForest, il est entraîné sur quoi ? » / « Pourquoi un z-score en plus ? » |
| M4 | « Où est le checkpoint ? Rejouez le thread. » / « Que fait le `replan` au 3ᵉ tour ? » |
| M5 | « Prouvez qu'aucune donnée perso n'est on-chain. » / « Un citoyen revote, que se passe-t-il ? » |

**Exercice imposé le 7/12 :** chacun explique la couche d'un *autre* en 60 secondes. C'est la
meilleure protection contre la question « et toi, tu as fait quoi exactement ? ».

---

## 14. Risques

| Risque | Prob. | Impact | Mitigation |
|---|---|---|---|
| Anvil/Docker indisponible en salle | Moyenne | Démo morte | `anvil` en binaire local + receipts pré-enregistrés en JSON |
| Groq rate-limité pendant la démo | Moyenne | Agent muet | fallback Ollama local + trace pré-enregistrée |
| GraphQL N+1 non corrigé | Élevée | −1.25 pt | test qui compte les requêtes SQL dès le 2/12 |
| Sur-ingénierie ZK | Élevée | Retard global | Merkle + nullifier, Circom seulement en stretch |
| 5ᵉ personne sous-occupée | Moyenne | Conflits | M5 possède dashboard + chaîne + n8n : réellement 2.5 pts |
| Intégration du 4/12 qui déborde | Élevée | Pas de vidéo | figer les interfaces le 29/11, mocks dès le 30/11 |

---

## 15. Checklist de soumission (PDF §7.1)

- [ ] Archive `.zip`/`.rar` → `homework.isg@gmail.com`
- [ ] Objet : `[DS22026-2027-Track4]Baladiya-Trust-[Section]-[Groupe & membres]`
- [ ] Code exécutable complet + `docker-compose.yml`
- [ ] Slides `.pptx` **et** `.pdf` : UML classes, UML séquence, architecture multi-protocole, matrices comparatives, captures, tableau de métriques
- [ ] Vidéo 5–10 min `.mp4` : télémétrie gRPC → anomalie → boucle agent + MCP → settlement on-chain → dashboard temps réel
- [ ] Envoi le **8/12 avant 18:00** (marge de 6 h sur la deadline)

---

## 16. Script de démo (8 minutes, 7 scènes)

1. **0:00** — Login citoyen Darja, soumission d'une proposition (REST).
2. **1:00** — Le même texte soumis 3 fois → cluster de dédup (Skill 1).
3. **2:00** — GraphQL : budget → projets → votes en une requête (DataLoader visible).
4. **3:00** — gRPC : injection d'un paquet d'avancement ; IsolationForest lève une alerte (retard 24 %).
5. **4:30** — Loop LangGraph : `policy_gate` refuse, `replan` plafonne, checkpoint rejoué.
6. **6:00** — Preuve ZK : résidence + nullifier ; second vote → revert (montrer le revert).
7. **7:00** — `releaseTranche` → `tx_hash` dans le dashboard + SSE + alerte n8n.

---

### Résumé de la décision

Passer de 4 à 5 personnes ne vaut le coup **que** si la 5ᵉ siège sur la couche chaîne/ZK + dashboard,
qui est aujourd'hui le point de rupture. Le découpage ci-dessus donne 2.25–4.00 points de rubric par
personne, un chemin critique unique (M4) et une tranche exécutable par membre pour les 5 points de
soutenance individuelle.
