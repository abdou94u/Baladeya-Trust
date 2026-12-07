# Baladiya-Trust — Track 4

**Budget participatif municipal vérifiable, de la darja au registre.**

Un citoyen propose un chantier en darja, la foule le finance par **quadratic
funding**, la télémétrie du chantier arrive en **gRPC**, un **agent LangGraph**
refuse de payer quand l'argent devance le travail, une preuve de résidence
**Merkle + nullifier** protège le vote, et chaque tranche est ancrée dans un
**registre keccak** avec un contrat Solidity optionnel.

Tout tourne **en local** : SQLite, uvicorn, gRPC, Ganache/Anvil. Aucune clé API,
aucun cloud.

---

## 1. Ce que le projet démontre

| Étape | Réel | Simulé / simplifié |
|---|---|---|
| Proposition en darja | normalisation arabizi + cluster | pas de reconnaissance vocale |
| Déduplication | trigrammes + similarité de séquence | pas d'embeddings |
| Vote quadratique | formule exacte en millimes entiers | — |
| Anti-double-vote | nullifier keccak, `unique` en base | — |
| Preuve de résidence | arbre de Merkle keccak | pas de circuit zk-SNARK |
| Authentification | JWT + 4 rôles | — |
| Télémétrie chantier | serveur gRPC + signature HMAC | données générées |
| Détection d'anomalie | règles 20 % / z-score 3 + IsolationForest | — |
| Agent | LangGraph 6 nœuds, 1 cycle, trace complète | LLM optionnel (déterministe par défaut) |
| Registre | chaîne keccak recalculable | — |
| Contrat Solidity | déployé sur Ganache/Anvil, tx réelle | fallback hash local sans nœud |
| Application web | SPA HTML/JS servie par Django : connexion, dépôt de projet, vote, télémétrie, approbation, registre | broker SSE en mémoire (1 processus) |
| GraphQL | Strawberry async + DataLoaders | — |
| MCP | 2 ressources + 2 outils | — |

Détail honnête : `docs/METRICS.md` §7 et `docs/SUBMISSION_CHECKLIST.md` §6.

---

## 2. Prérequis

| Outil | Version | Obligatoire ? |
|---|---|---|
| Windows + PowerShell | 5.1+ | oui |
| Python | 3.12+ (testé 3.14) | oui |
| Node.js + `npx` | 18+ | optionnel (Ganache, n8n) |
| Docker Desktop | récent | optionnel (pile complète) |

Aucun GPU, aucune clé API, aucun compte externe.

---

## 3. Installation (une seule fois)

```powershell
cd poc
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install --upgrade pip
pip install -r requirements.txt
```

> Si PowerShell bloque l'activation :
> `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`

---

## 4. Démarrage rapide (une commande)

```powershell
.\RUN_PROJECT.ps1
```

Le script :

1. applique les migrations ;
2. réinitialise la base avec le jeu de données initial (`seed_demo --reset`) ;
3. démarre Ganache sur `:8545` si `npx` est présent, et déploie le contrat ;
4. démarre **uvicorn** (REST + GraphQL + SSE + dashboard) sur `:8000` ;
5. démarre le serveur **gRPC** sur `:50051` ;
6. affiche l'état et les URLs.

Options :

```powershell
.\RUN_PROJECT.ps1 -NoSeed     # garde la base existante
.\RUN_PROJECT.ps1 -NoChain    # pas de Ganache / pas de déploiement
.\STOP_PROJECT.ps1            # arrête tout
```

Ouvrir ensuite **http://127.0.0.1:8000/dashboard/** : c'est l'application
complète (connexion, projets, votes, télémétrie, audit, registre).

> Un ancien dashboard Streamlit (`dashboard.py`) reste disponible en option :
> `streamlit run dashboard.py`. Le dashboard officiel de la démo est la page
> Django ci-dessus (carte, courbes, trace agent, vérificateur tx, SSE).

### Démarrage manuel (3 terminaux)

```powershell
# Terminal 1 — web (ASGI obligatoire pour GraphQL + SSE)
python manage.py migrate
python manage.py seed_demo --reset
python -m uvicorn config.asgi:application --host 127.0.0.1 --port 8000

# Terminal 2 — télémétrie gRPC
python grpc_service/server.py

# Terminal 3 — chaîne locale (optionnel)
npx --yes ganache --port 8545 --chain.chainId 31337 --wallet.deterministic
python blockchain/deploy.py
```

> ⚠️ **Ne pas utiliser `manage.py runserver`** : le serveur synchrone de Django
> ne sait pas servir `/graphql/` (DataLoaders async) ni `/api/events/` (SSE).
> Utilisez `uvicorn config.asgi:application`.

---

## 5. L'application interactive

L'interface est une **SPA en JavaScript natif** (aucun build, aucun npm)
servie par Django. Elle consomme la même API REST que les tests et le MCP.

### Écrans

| Écran | Ce qu'on y fait | Rôles |
|---|---|---|
| **Connexion / inscription** | se connecter, créer un compte citoyen rattaché à une municipalité | tous |
| **Vue d'ensemble** | 6 KPI, carte cliquable des municipalités, flux temps réel (SSE + historique), statuts, catégories, top projets, anomalies | tous |
| **Projets** | liste filtrable (commune, catégorie, statut), recherche, avancement | tous |
| **Fiche projet** | votes, courbe d'avancement, télémétrie, anomalies, trace agent, registre, actions selon le rôle | tous (actions selon rôle) |
| **Nouveau projet** | formulaire + estimation de coût au m² + aperçu de l'enveloppe | CITIZEN, AUDITOR, ADMIN |
| **Audit & anomalies** | métriques IsolationForest, matrice de confusion, anomalies filtrables, exécutions de l'agent | AUDITOR, ADMIN |
| **Registre** | validité de la chaîne keccak, état du nœud EVM, vérification d'une transaction (locale + reçu EVM) | tous |
| **Agent** | lancer un audit, lire la trace nœud par nœud, historique | AUDITOR, ADMIN, AGENT |
| **Mon profil** | compte, rôle, permissions, budget de la municipalité par catégorie | tous |

### Ce que chaque rôle peut faire

| Action | CITIZEN | AUDITOR | ADMIN | AGENT |
|---|:--:|:--:|:--:|:--:|
| Voir projets, fiche, registre, flux | ✔ | ✔ | ✔ | ✔ |
| Déposer une proposition | ✔ (sa commune) | ✔ | ✔ (toute commune) | ✘ |
| Voter (1 fois par projet) | ✔ | ✘ | ✔ | ✘ |
| Voir les anomalies et le rapport ML | ✘ | ✔ | ✔ | ✘ |
| Ajouter un relevé de télémétrie | ✘ | ✔ | ✔ | ✔ |
| Lancer l'agent | ✘ | ✔ | ✔ | ✔ |
| Changer le statut d'un projet | ✘ | ✘ | ✔ | ✘ |
| **Approuver le règlement** (validation humaine) | ✘ | ✘ | ✔ | ✘ |

> Les permissions sont vérifiées **côté Django** : l'interface masque les
> boutons, mais un appel direct hors rôle renvoie `401`/`403`. Le test
> `core.tests.InteractiveAppTests` le vérifie pour chaque action.

### Parcours de démonstration (2 minutes)

1. Ouvrir `/dashboard/` et se connecter avec **amina** / **Baladiya2026!**.
2. **Nouveau projet** → catégorie *Voirie*, surface `100`, **Estimer le coût**
   (19 800 TND), **Déposer la proposition**.
3. Sur la fiche du projet : **Voter** `5 TND` → le matching quadratique et le
   nombre de votants se mettent à jour.
4. Se déconnecter, se connecter en **auditeur_kas** → **Ajouter un relevé**
   `PROGRESS = 10` : la règle des 20 points s'applique immédiatement.
5. Se connecter en **admin** → fiche projet → **Approuver & régler** :
   l'agent vérifie la politique puis ancre la tranche.
6. Onglet **Registre** → **Vérifier** la transaction : validité locale +
   statut du reçu EVM (jamais inventé).

Chaque action publie un événement SSE : le flux de la vue d'ensemble se met à
jour sans recharger la page.

---

## 6. Services et URLs

| Service | URL | Quoi |
|---|---|---|
| Application | http://127.0.0.1:8000/dashboard/ | SPA : connexion, projets, votes, télémétrie, audit, registre, SSE |
| GraphQL | http://127.0.0.1:8000/graphql/ | GraphiQL + schéma |
| REST | http://127.0.0.1:8000/api/ | DRF |
| Santé | http://127.0.0.1:8000/api/health/ | statut JSON |
| SSE | http://127.0.0.1:8000/api/events/ | `text/event-stream` |
| gRPC | `127.0.0.1:50051` | `WorksProgressService` |
| EVM | http://127.0.0.1:8545 | Ganache / Anvil |
| n8n | http://localhost:5678 | si lancé (Docker ou `npx n8n`) |

---

## 7. Comptes initiaux

Mot de passe : **`Baladiya2026!`**

| Compte | Rôle | Commune |
|---|---|---|
| `admin` | ADMIN (superutilisateur) | KAS |
| `amina` | CITIZEN | KAS |
| `sami` | CITIZEN | KAS |
| `auditeur_kas` | AUDITOR | KAS |
| `svc_agent` | AGENT | KAS |

---

## 8. Cas de démonstration

Les **8 scènes** exécutables (commandes, résultat attendu, phrase à dire) sont
dans **`docs/DEMO_SCENES.md`** :

0. Parcours navigateur complet (citoyen → auditeur → admin)
1. Santé + dashboard + SSE
2. Proposition darja → agent
3. Quadratic funding (3 × 1 TND > 1 × 3 TND)
4. Preuve ZK + anti-double-vote (409)
5. Télémétrie gRPC → anomalie → agent bloque
6. Sybil + plafond d'enveloppe
7. Ancrage on-chain + vérificateur + GraphQL

Script vidéo : `docs/VIDEO_SCRIPT.md`.

---

## 9. Tests

```powershell
python manage.py check
python manage.py test
```

**Attendu : 86 tests, `OK`.**

> PowerShell peut afficher `Exit code: 1` à cause des logs Django sur `stderr`.
> Fiez-vous au texte final `Ran 86 tests ... OK`.

Par module :

```powershell
python manage.py test core
python manage.py test graphql_api
python manage.py test grpc_service
python manage.py test mcp_server
python manage.py test skills
python manage.py test blockchain
python manage.py test realtime
```

### Vérification bout-en-bout HTTP (pile démarrée)

```powershell
.\RUN_PROJECT.ps1          # autre terminal
python e2e_check.py        # 42 contrôles sur l'API réelle
python feature_check.py    # 57 contrôles par sous-système (GraphQL, ZK, gRPC, MCP…)
```

Le script `e2e_check.py` se connecte avec les 4 rôles, inscrit un citoyen,
estime un coût, dépose un projet, vote, ajoute de la télémétrie, lance l'agent,
approuve le règlement, vérifie la transaction et contrôle les refus `401`/`403`.
Attendu : `== RÉSULTAT : 42 OK, 0 échec(s) ==`.

Le script `feature_check.py` vérifie chaque brique technique sur les services
réels : requête GraphQL imbriquée et limite de profondeur, arbre de Merkle et
nullifier (y compris la preuve d'un citoyen de la base), formule QF en millimes,
les 3 skills, `StreamProgress` gRPC avec HMAC valide/falsifié, les 2 outils et
2 ressources MCP, chaîne de hachages (dont la détection de falsification),
rôles et approbation humaine, SSE, n8n et Docker Compose, puis 30 tests ciblés.
Attendu : `RÉSULTAT : 57 OK / 57 contrôles`. Il nettoie derrière lui la lecture
de test gRPC : la base de démonstration reste identique au seed.

---

## 10. API REST (résumé)

| Méthode | Endpoint | Rôle | Description |
|---|---|---|---|
| POST | `/api/auth/token/` | public | JWT (username, password) |
| POST | `/api/auth/refresh/` | public | rafraîchir le jeton (401 si la base a été réinitialisée) |
| POST | `/api/auth/register/` | public | créer un compte citoyen + JWT |
| GET | `/api/auth/me/` | authentifié | profil + rôle + municipalité |
| GET | `/api/municipalities/` | public | communes |
| GET | `/api/municipalities/<code>/budget/` | public | budget annuel, consommé, disponible, par catégorie |
| GET | `/api/projects/` | public | projets (`?municipality=`, `?category=`, `?status=`) |
| POST | `/api/projects/create/` | CITIZEN, AUDITOR, ADMIN | déposer une proposition |
| GET | `/api/projects/estimate/` | public | barème au m² (identique au MCP) |
| GET | `/api/projects/<code>/detail/` | public | fiche complète (stats, votes, relevés, agent, registre) |
| POST | `/api/projects/<code>/telemetry/` | ADMIN, AUDITOR, AGENT | ajouter un relevé + détecter |
| POST | `/api/projects/<code>/status/` | ADMIN | changer le statut |
| POST | `/api/projects/<code>/approve/` | ADMIN | **validation humaine** → agent → ancrage |
| GET | `/api/readings/?project=CODE` | public | télémétrie |
| GET | `/api/anomalies/` | AUDITOR, ADMIN | anomalies |
| POST | `/api/votes/` | CITIZEN, ADMIN | voter (nullifier) |
| POST | `/api/agent/run/` | AUDITOR, ADMIN, AGENT | lancer l'agent |
| GET | `/api/agent/runs/` | public | liste des exécutions (`?project=`, `?limit=`) |
| GET | `/api/agent/runs/<thread_id>/` | public | trace de l'agent |
| GET | `/api/ledger/` | public | registre + état de la chaîne |
| GET | `/api/ledger/verify/?tx_hash=0x…` | public | vérificateur local |
| GET | `/api/blockchain/status/` | public | nœud EVM + contrat |
| GET | `/api/blockchain/receipt/?tx_hash=0x…` | public | reçu EVM réel (jamais simulé) |
| GET | `/api/events/` | public | flux SSE |
| GET | `/api/activity/?limit=30` | public | historique reconstitué (votes, relevés, anomalies, règlements) |
| GET | `/api/ml/report/` | AUDITOR, ADMIN | rapport P/R/F1 |
| GET | `/api/health/` | public | santé |
| GET | `/api/summary/` | public | agrégats par municipalité |
| GET | `/api/stats/` | public | KPI globaux, statuts, catégories, top projets, chaîne |

Exemple de vote :

```powershell
$t = (Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/auth/token/ `
  -ContentType "application/json" `
  -Body '{"username":"sami","password":"Baladiya2026!"}').access

Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/votes/ `
  -Headers @{ Authorization = "Bearer $t" } -ContentType "application/json" `
  -Body '{"project_code":"PROP-0001","amount_tnd":1}'
```

---

## 11. GraphQL

```powershell
$q = '{"query":"{ municipality(code: \"KAS\") { name registryRoot projects { code votes { count matchingTnd } readings(limit: 3) { value } } } }"}'
Invoke-RestMethod -Method Post http://127.0.0.1:8000/graphql/ `
  -ContentType "application/json" -Body $q | ConvertTo-Json -Depth 8
```

- Une requête SQL par **relation**, pas par projet (DataLoaders).
- Profondeur limitée à 10.
- Test N+1 : le nombre de requêtes est identique avec 2 ou 20 projets.

---

## 12. Télémétrie gRPC + simulateur

```powershell
# 7 jours de télémétrie, 5 projets en anomalie, envoi au serveur
python simulator/generate_telemetry.py --days 7 --inject 5 --seed 42 --send localhost:50051

# Injection one-shot : 6 % d'avancement, 30 % décaissé -> retard 24 %
python simulator/inject_anomalies.py --project PROP-1002 --progress 6 --disbursed 30
```

Attendu : `accepted 2 anomaly True thread grpc-…`, puis le projet passe
`BLOCKED` et l'agent escalade.

Régénérer les stubs (déjà fournis) :

```powershell
python -m grpc_tools.protoc -I grpc_service/protos `
  --python_out=grpc_service/generated `
  --grpc_python_out=grpc_service/generated `
  grpc_service/protos/works_progress.proto
```

---

## 13. Chaîne locale et contrat

```powershell
# Terminal dédié
npx --yes ganache --port 8545 --chain.chainId 31337 --wallet.deterministic

# Déploiement (autre terminal, venv activé)
$env:WEB3_RPC_URL="http://127.0.0.1:8545"
$env:WEB3_CHAIN_ID="31337"
$env:AUDITOR_PRIVATE_KEY="0x4f3edf983ac636a65a842ce7c78d9aa706d3b113bce9c46f30d7d21715b23b1d"
python blockchain/deploy.py
```

`deploy.py` écrit `blockchain/deployed.json` et l'ABI. `services.anchor()` lit
ensuite cette adresse automatiquement.

- Avec un nœud EVM : `on_chain = True`, `tx_hash` réel.
- Sans nœud : fallback déterministe sur la chaîne keccak locale, `on_chain = False`.
- **Anvil** (Foundry) fonctionne à l'identique ; Ganache est utilisé ici car
  Anvil n'est pas installé sur la machine de démo.

---

## 14. Serveur MCP

```powershell
python -m mcp_server.baladiya_treasury_mcp
```

- Ressources : `baladiya://municipality/{code}/budget-envelope`,
  `baladiya://municipality/{code}/qf-rules`
- Outils : `compute_quadratic_matching`, `estimate_works_cost`

Inspection interactive (Node requis) :

```powershell
npx @modelcontextprotocol/inspector python -m mcp_server.baladiya_treasury_mcp
```

> `mcp` v2 a renommé `FastMCP` en `MCPServer` ; le serveur gère les deux API.

---

## 15. n8n

```powershell
docker compose up -d n8n
# ou : npx n8n
```

Importer `n8n/baladiya_workflow.json`, activer, puis :

```powershell
Invoke-RestMethod -Method Post http://localhost:5678/webhook/baladiya `
  -ContentType "application/json" `
  -Body '{"project_code":"PROP-1002","text":"route en retard"}'
```

Détails : `n8n/README.md`.

---

## 16. Docker Compose (pile complète)

```powershell
docker compose up --build
```

Services : `web` (uvicorn + seed + déploiement), `grpc`, `db` (PostgreSQL),
`anvil`, `n8n`. Dashboard sur `:8000`, n8n sur `:5678`, gRPC sur `:50051`.

---

## 17. Structure du projet

```
poc/
├── config/              settings, URLs, ASGI
├── core/                modèles, services, agent, vues, tests
├── graphql_api/         schéma Strawberry, loaders, tests N+1
├── grpc_service/        proto, serveur, stubs générés, tests
├── mcp_server/          serveur MCP, tests
├── skills/              darja, QF, ZK + tests
├── blockchain/          Merkle, registry, anvil, deploy, ABI, tests
├── realtime/            broker SSE, vue, tests
├── simulator/           générateur télémétrie + injection
├── contracts/           BaladiyaTreasury.sol
├── templates/dashboard/ application : index.html, app.css, app.js
├── n8n/                 workflow + README
├── docs/                architecture, UML, scènes, métriques, slides, vidéo
├── manage.py  requirements.txt  README.md
├── RUN_PROJECT.ps1  STOP_PROJECT.ps1
└── Dockerfile  docker-compose.yml  entrypoint.sh
```

---

## 18. Documentation

| Fichier | Contenu |
|---|---|
| `docs/ARCHITECTURE.md` | couches, flux, correspondance avec le guide |
| `docs/UML.md` | classes, composants, séquences, états (Mermaid) |
| `docs/diagrams/*.puml` | sources PlantUML |
| `docs/DEMO_SCENES.md` | 8 scènes exécutables |
| `docs/METRICS.md` | mesures réelles (tests, ML, perf) |
| `docs/VIDEO_SCRIPT.md` | script vidéo 7–8 min |
| `docs/SUBMISSION_CHECKLIST.md` | exigences, périmètre, ZIP |
| `docs/email_submission.md` | email d'envoi |
| `docs/Baladiya-Trust_Slides.pptx` | 12 slides |

---

## 19. Dépannage

| Symptôme | Cause / solution |
|---|---|
| `/graphql/` renvoie 400/500 | serveur synchrone → utiliser `uvicorn config.asgi:application` |
| SSE ne pousse rien | le broker est en mémoire : un seul processus web |
| `on_chain = False` | Ganache/Anvil absent ou contrat non déployé → lancer `deploy.py` |
| Agent lent au 1er appel | imports `web3` (~6 s) ; les appels suivants font ~240 ms |
| `seed_demo` échoue | `python manage.py migrate` puis relancer |
| Port occupé | `.\STOP_PROJECT.ps1` ou changer de port |
| PowerShell bloque le venv | `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` |
| `mcp.server.fastmcp` introuvable | normal : `mcp` v2 ; le code utilise `MCPServer` |

---

## 20. Limites assumées

- Pas de reconnaissance vocale darja : le texte est saisi.
- Pas d'embeddings : similarité trigrammes + séquence.
- Preuve « ZK » = appartenance Merkle + nullifier, pas un circuit zk-SNARK.
- Télémétrie générée par un simulateur, pas branchée sur un vrai chantier.
- Broker SSE en mémoire, mono-processus.
- Données ML synthétiques : les métriques sont honnêtes sur ce jeu, pas une
  validation terrain.

**Phrase de synthèse :** tout ce qui touche à l'argent, à l'identité et à
l'intégrité est réel et testé ; ce qui touche à la captation (voix, photo) est
simulé et clairement identifié.
