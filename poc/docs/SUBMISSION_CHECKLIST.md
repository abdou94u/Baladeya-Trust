# Check-list de soumission — Baladiya-Trust (Track 4)

**Échéance : mardi 8 décembre 2026, 23:59 (Tunis).** Le guide demande l'envoi
avant **18:00** ; viser 17:00 au plus tard.
**Destinataire :** `homework.isg@gmail.com`
**Oraux :** 9–11 décembre 2026.

---

## 1. Livrables demandés par le guide

| # | Livrable | Fichier | État |
|---|---|---|---|
| 1 | Code source complet du PoC | dossier `poc/` | ✅ |
| 2 | Base de démonstration reproductible | `seed_demo --reset` | ✅ |
| 3 | README avec commandes exactes | `README.md` | ✅ |
| 4 | Architecture et flux de données | `docs/ARCHITECTURE.md` | ✅ |
| 5 | Diagrammes UML | `docs/UML.md` + `docs/diagrams/*.puml` | ✅ |
| 6 | Slides de présentation | `docs/Baladiya-Trust_Slides.pptx` | ✅ |
| 7 | Script / vidéo de démonstration | `docs/VIDEO_SCRIPT.md` (+ MP4 à joindre) | ✅ script, ⬜ MP4 |
| 8 | Scénarios de démo (8 scènes) | `docs/DEMO_SCENES.md` | ✅ |
| 9 | Métriques mesurées | `docs/METRICS.md` | ✅ |
| 10 | Rapport ML (P/R/F1) | `ml_report.json`, `manage.py ml_report` | ✅ |
| 11 | Contrat Solidity | `contracts/BaladiyaTreasury.sol` | ✅ |
| 12 | Orchestration Docker | `Dockerfile`, `docker-compose.yml` | ✅ |
| 13 | Workflow n8n | `n8n/baladiya_workflow.json` + `README.md` | ✅ |
| 14 | Serveur MCP | `mcp_server/baladiya_treasury_mcp.py` | ✅ |
| 15 | Archive ZIP propre | `Baladiya-Trust_Track4.zip` | ⬜ à générer |

> Le seul élément encore à produire au moment de la soumission est le **MP4**
> (enregistrement écran) et le **ZIP**. Le script vidéo est prêt.

---

## 2. Couverture des phases du guide

Le PDF fourni s'arrête à la **Phase 10 (page 49)**. Les Phases 11+ ont été
reconstruites d'après la section 0 (« What you are building »).

| Phase | Exigence | Preuve | État |
|---|---|---|---|
| 1 | Docker, env, settings, URLs | `config/settings.py`, `docker-compose.yml` | ✅ |
| 2 | Modèles, JWT, 4 rôles | `core/models.py`, `core/auth.py` | ✅ |
| 3 | `core/services.py` seam | QF, nullifier, détection, registre | ✅ |
| 4 | REST API | `core/views.py`, `core/urls.py` | ✅ |
| 5 | `seed_demo` | 5 / 205 / 44 / 460 / 434 / 6 | ✅ |
| 6 | GraphQL + DataLoader, pas de N+1 | `graphql_api/`, test N+1 | ✅ |
| 7 | gRPC + simulateur | proto, serveur HMAC, générateur | ✅ |
| 8 | ML (IsolationForest + rapport) | `core/ml.py`, `ml_report.json` | ✅ |
| 9 | Helpers, ZK, 3 skills | `blockchain/zk/`, `skills/` | ✅ |
| 10 | MCP : 2 ressources + 2 outils | `mcp_server/` | ✅ |
| 11* | SSE temps réel | `realtime/` | ✅ |
| 12* | Application web interactive (connexion, dépôt, vote, télémétrie, approbation, registre) | `templates/dashboard/` + `core/views.py` | ✅ |
| 13* | n8n | `n8n/` | ✅ |
| 14* | Intégration bout-en-bout | scènes 1–7 vérifiées en live + `e2e_check.py` (42 contrôles) + `feature_check.py` (57 contrôles) | ✅ |

\* Phases absentes du PDF, reconstruites.

---

## 3. Exigences techniques précises du guide

| Exigence | Où | Vérifié |
|---|---|---|
| QF `3×1 TND = 5649 millimes` | `core/services.py` | ✅ test |
| QF `1×3 TND = 0` | `core/services.py` | ✅ test |
| Nullifier keccak `0x…` | `make_nullifier` | ✅ test |
| Seuil retard **20 %** | `settings.MAX_LAG_PCT` | ✅ |
| Seuil z-score **3** | `settings.MAX_ZSCORE` | ✅ |
| Enveloppe **15 %** budget, plafond **50 %** coût | `envelope_for` | ✅ |
| DataLoader : requêtes constantes | `graphql_api/loaders.py` | ✅ test |
| Limite de profondeur GraphQL | `schema.py` | ✅ test |
| gRPC `StreamProgress` + `AuditMilestone` | `works_progress.proto` | ✅ |
| Signature HMAC rejetée si falsifiée | `grpc_service/server.py` | ✅ test |
| MCP `estimate_works_cost('voirie',100,'Kasserine') = 19800` | `mcp_server/` | ✅ test |
| Merkle 1 000 feuilles + altération | `blockchain/zk/merkle.py` | ✅ test |
| Contrat : `releaseTranche`, `verifyResidency`, nullifiers | `contracts/BaladiyaTreasury.sol` | ✅ déployé |
| SSE `text/event-stream` | `realtime/views.py` | ✅ live |
| Application interactive 200 | `/dashboard/` + `/assets/app.js` | ✅ live + test |
| Connexion / inscription JWT | `/api/auth/register/` | ✅ test + live |
| Dépôt de projet par un citoyen | `/api/projects/create/` | ✅ test + live |
| Validation humaine du règlement | `/api/projects/<code>/approve/` (ADMIN) | ✅ test + live |
| Refus hors rôle (401/403) | `core/auth.py` | ✅ test |
| Agent : refus + replan + escalade | `core/agent.py` | ✅ test + live |

---

## 4. Vérifications à refaire le jour de la soumission

```powershell
cd poc
.\.venv\Scripts\Activate.ps1

# 1. Base propre et déterministe
python manage.py migrate
python manage.py seed_demo --reset

# 2. Santé du projet
python manage.py check

# 3. Suite complète (attendu : 86 tests, OK)
python manage.py test

# 4. Rapport ML (attendu : F1 macro ≈ 0.947)
python manage.py ml_report

# 5. Démarrage et fumée HTTP
python -m uvicorn config.asgi:application --host 127.0.0.1 --port 8000
# (autre terminal)
Invoke-RestMethod http://127.0.0.1:8000/api/health/
Invoke-WebRequest http://127.0.0.1:8000/dashboard/ -UseBasicParsing | Select-Object StatusCode
```

---

## 5. Contenu du ZIP

Inclure :

```
poc/
  config/ core/ graphql_api/ grpc_service/ mcp_server/ skills/
  blockchain/ realtime/ simulator/ contracts/ n8n/ templates/
  docs/ (tous les .md, .puml, .pptx, script vidéo)
  manage.py  requirements.txt  README.md
  RUN_PROJECT.ps1  STOP_PROJECT.ps1
  e2e_check.py  feature_check.py
  docker-compose.yml  Dockerfile  entrypoint.sh
  ml_report.json
```

Exclure :

```
.venv/  __pycache__/  *.pyc  db.sqlite3  .git/
node_modules/  blockchain/deployed.json  (spécifique à la machine)
```

> `deployed.json` est régénéré par `blockchain/deploy.py` ; l'exclure évite de
> livrer une adresse qui ne correspond pas à la chaîne du correcteur.

---

## 6. Ce qui est réel vs simulé (à assumer à l'oral)

| Réel | Simulé / simplifié |
|---|---|
| Formule QF en millimes | — |
| Nullifier keccak, contrainte unique | — |
| Arbre de Merkle keccak | — |
| Chaîne de hachages recalculable | — |
| Transaction EVM réelle (Ganache/Anvil) | fallback local sans nœud |
| Serveur gRPC + HMAC | télémétrie générée |
| Agent LangGraph 6 nœuds | LLM optionnel (déterministe par défaut) |
| SSE `text/event-stream` | broker en mémoire, 1 processus |
| GraphQL + DataLoaders | — |
| MCP 2 ressources + 2 outils | — |
| **—** | STT darja (texte saisi) |
| **—** | embeddings darja (trigrammes + séquence) |
| **—** | circuit zk-SNARK (Merkle + nullifier = ZK-style) |

**Phrase à retenir :** « Le PoC est honnête sur ses frontières : tout ce qui
touche à l'argent, à l'identité et à l'intégrité est réel et testé ; ce qui
touche à la captation (voix, photo) est simulé. »

---

## 7. Chronologie conseillée

| Date | Action |
|---|---|
| 2–4 déc. | Relecture docs, génération slides, répétition des 8 scènes |
| 5 déc. | Enregistrement vidéo (2 prises max), montage léger |
| 6 déc. | Tests à froid sur une copie propre du dossier, ZIP |
| 7 déc. | Répétition orale, corrections |
| **8 déc. 17:00** | **Envoi email + ZIP + lien vidéo** |
| 9–11 déc. | Oraux |

---

## 8. Email d'envoi

Voir `docs/email_submission.md` (objet, corps, pièces jointes, checklist
avant clic sur « Envoyer »).
