# UML — Baladiya-Trust (Track 4)

Diagrammes **Mermaid** (rendus sur GitHub / VS Code) et sources **PlantUML**
dans `docs/diagrams/` (rendus avec `plantuml` ou l'extension VS Code).

---

## 1. Diagramme de classes (domaine)

```mermaid
classDiagram
    class Municipality {
        +int id
        +str code
        +str name
        +str governorate
        +Decimal annual_budget_tnd
        +float lat
        +float lon
        +str registry_root
    }
    class Citizen {
        +int id
        +str username
        +str secret
        +str role
        +User user
    }
    class Project {
        +int id
        +str code
        +str category
        +str title_darja
        +str title_fr
        +Decimal estimated_cost_tnd
        +float disbursed_pct
        +str status
    }
    class Contribution {
        +int id
        +Decimal amount_tnd
        +str nullifier
        +datetime created_at
    }
    class Reading {
        +int id
        +str metric_type
        +float value
        +str photo_hash
        +datetime timestamp
    }
    class Anomaly {
        +int id
        +str anomaly_type
        +str severity
        +float score
        +float model_score
        +str method
        +float lag_pct
        +json details
    }
    class LedgerEntry {
        +int index
        +str prev_hash
        +str commitment
        +str tx_hash
        +json payload
        +datetime created_at
    }
    class AgentRun {
        +int id
        +str thread_id
        +str trigger
        +str input_text
        +str project_code
        +json steps
        +str recommendation
        +float confidence
    }

    Municipality "1" --> "*" Citizen : réside
    Municipality "1" --> "*" Project : propose
    Project "1" --> "*" Contribution : reçoit
    Citizen "1" --> "*" Contribution : vote
    Project "1" --> "*" Reading : télémétrie
    Project "1" --> "*" Anomaly : détecte
    Project "1" --> "*" AgentRun : audite
    Project "1" --> "*" LedgerEntry : ancre
```

> `Contribution.nullifier` est `unique` : un citoyen ne peut voter qu'une fois
> par projet. `LedgerEntry` est une chaîne : `commitment = keccak(prev + body)`.

---

## 2. Diagramme de composants

```mermaid
flowchart LR
    subgraph Client
        B[Navigateur<br/>dashboard + REST]
        S[Simulateur<br/>gRPC HMAC]
        N[n8n<br/>webhook]
        M[Client MCP<br/>LLM externe]
    end

    subgraph Django["Django (ASGI / uvicorn)"]
        R[REST DRF + JWT]
        G[GraphQL Strawberry<br/>+ DataLoaders]
        E[SSE /api/events/]
        A[Agent LangGraph]
        SV[core/services.py]
        DB[(SQLite / PostgreSQL)]
    end

    subgraph Chain["Chaîne locale"]
        C[Contrat Solidity<br/>BaladiyaTreasury]
        EVM[(Anvil / Ganache)]
    end

    GR[gRPC server<br/>:50051]
    MCP[Serveur MCP]

    B -->|HTTP| R
    B -->|HTTP| G
    B -->|EventSource| E
    S -->|stream| GR
    N -->|HTTP| R
    M -->|stdio| MCP
    GR --> SV
    R --> SV
    G --> DB
    A --> SV
    SV --> DB
    SV -->|anchor| C
    C --- EVM
    SV -->|emit_event| E
    E -->|push| B
```

---

## 3. Séquence — vote avec preuve de résidence et QF

```mermaid
sequenceDiagram
    autonumber
    actor C as Citoyen
    participant API as REST /votes/
    participant SV as services
    participant ZK as Merkle + nullifier
    participant DB as Base
    participant SSE as Broker SSE

    C->>API: POST /api/votes/ (JWT, montant)
    API->>SV: make_nullifier(secret, project, élection)
    SV->>ZK: keccak(secret|project|election)
    ZK-->>SV: nullifier 0x…
    SV->>DB: INSERT Contribution (nullifier UNIQUE)
    alt nullifier déjà utilisé
        DB-->>API: IntegrityError
        API-->>C: 409 Conflict
    else vote accepté
        SV->>DB: SELECT contributions du projet
        SV->>SV: qf_matching(amounts, enveloppe)
        SV->>SSE: emit_event("vote", …)
        API-->>C: 201 + matching mis à jour
    end
```

---

## 4. Séquence — télémétrie gRPC → anomalie → agent → ancrage

```mermaid
sequenceDiagram
    autonumber
    participant SIM as Simulateur
    participant GR as gRPC :50051
    participant SV as services
    participant DB as Base
    participant AG as Agent LangGraph
    participant CH as Contrat EVM
    participant SSE as Broker SSE

    SIM->>GR: StreamProgress(PROGRESS, SPEND) signé HMAC
    GR->>GR: verify(packet) — rejette si HMAC invalide
    GR->>DB: bulk_create(Reading)
    GR->>SV: detect_and_record(project)
    SV->>DB: INSERT Anomaly (si CRITIQUE)
    SV->>SSE: emit_event("anomaly")
    alt sévérité CRITIQUE
        GR->>AG: run_agent_loop(GRPC_ALERT)
        AG->>AG: intake → context → ml_verify → policy_gate
        alt avancement conforme
            AG->>SV: anchor(payload)
            SV->>CH: recordTranche(...)
            CH-->>SV: tx_hash réel
            SV->>SSE: emit_event("settle")
        else retard > 20 %
            AG->>AG: replan (1 cycle) puis escalade
            AG->>SSE: emit_event("agent")
        end
    end
    GR-->>SIM: IngestAck(accepted, anomaly_triggered, thread_id)
```

---

## 5. Machine à états — statut d'un projet

```mermaid
stateDiagram-v2
    [*] --> PROPOSED : proposition darja
    PROPOSED --> FUNDED : matching QF > 0 et politique OK
    FUNDED --> IN_PROGRESS : première télémétrie
    IN_PROGRESS --> BLOCKED : lag > 20 % ou |z| > 3
    BLOCKED --> IN_PROGRESS : correction vérifiée
    IN_PROGRESS --> DONE : avancement 100 %
    FUNDED --> BLOCKED : anomalie avant travaux
    DONE --> [*]
```

---

## 6. Sources PlantUML

| Fichier | Diagramme |
|---|---|
| `docs/diagrams/classes.puml` | Classes du domaine |
| `docs/diagrams/components.puml` | Composants et flux |
| `docs/diagrams/sequence_vote.puml` | Vote ZK + QF |
| `docs/diagrams/sequence_grpc.puml` | Télémétrie → agent → ancrage |
| `docs/diagrams/states.puml` | Machine à états projet |

Rendu :

```powershell
# Option 1 : extension VS Code « PlantUML »
# Option 2 : CLI (Java requis)
java -jar plantuml.jar docs/diagrams/*.puml
```

Les fichiers `.puml` sont fournis ; les diagrammes Mermaid ci-dessus sont la
version lisible directement dans le dépôt.
