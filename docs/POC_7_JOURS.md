# PoC en 7 jours — Baladiya-Trust

> **Le PoC existe déjà et tourne.** Ce document explique ce qu'il prouve, comment le lancer,
> et ce que l'équipe doit faire pendant les 7 jours qui restent.
> Dossier : `poc/` — 14 tests passent, 7 appels API vérifiés.

---

## 0. État actuel (vérifié le 29/11)

```bash
cd poc
python manage.py migrate
python manage.py seed_demo --reset     # 3 villes, 120 citoyens, 20 projets, 193 votes, 5 anomalies
python manage.py runserver             # http://localhost:8000/api/
python -m streamlit run dashboard.py   # 6 onglets
```

| Ce qui a été testé | Résultat |
|---|---|
| `GET /api/summary/` | 200, 3 municipalités |
| `GET /api/projects/PROP-0001/` | 200 |
| `POST /api/votes/` (1er vote) | 201 |
| `POST /api/votes/` (2e vote) | **409** — nullifier consommé |
| `POST /api/agent/run/` (projet sain) | 200, nœuds `intake→context→ml_verify→policy_gate→settle` |
| `POST /api/agent/run/` (projet en retard) | 200, `replan` et **aucun paiement** |
| `GET /api/ledger/` | `{"valid": true}` |
| `python manage.py test core` | **14 tests OK** |
| Dashboard Streamlit | 6 onglets, 0 exception |

---

## 1. Qu'est-ce qu'un PoC (et ce qu'il n'est pas)

Un **proof of concept** répond à une seule question : *« l'idée fonctionne-t-elle de bout en
bout ? »* Il ne répond pas à *« la plateforme est-elle complète, sécurisée et déployable ? »*.

| Le PoC prouve | Le PoC ne prouve pas |
|---|---|
| Le vote quadratique produit un vrai résultat | Que 10 000 citoyens peuvent voter en même temps |
| Un citoyen ne peut pas voter deux fois | Que l'authentification est sécurisée (pas de JWT ici) |
| L'agent refuse de payer un chantier en retard | Que l'agent comprend vraiment la darja (pas de STT) |
| Le registre détecte une modification | Qu'un contrat Solidity est déployé (fourni, non déployé) |
| Le dashboard affiche la boucle complète | Que l'interface est belle et responsive |

**C'est exactement ce qu'un jury attend d'un PoC.** Annoncer clairement les limites est un signe de
maturité, pas une faiblesse.

---

## 2. Le chemin unique (les 7 scènes)

```
1. Données réalistes       → 3 villes, 20 projets, 193 votes
2. Vote quadratique        → beaucoup de petits votes > un gros
3. Anti-double-vote        → nullifier SHA-256, 409 au 2e vote
4. Télémétrie + détection  → retard 24 % → CRITICAL
5. Agent cyclique          → refus, correction, escalade
6. Registre inviolable     → chaîne de hachages + vérification
7. Dashboard               → carte, courbes, trace, registre
```

Tout le reste (gRPC, GraphQL, MCP, Anvil, ZK circuit) est **hors périmètre PoC**.

---

## 3. Réel vs simulé

| Brique | Dans le PoC | Pour le projet complet |
|---|---|---|
| Base de données | SQLite | PostgreSQL 16 + Redis |
| Authentification | aucune | JWT + 4 rôles |
| API | REST (DRF) | + GraphQL + gRPC |
| Télémétrie | commande `simulate` | serveur gRPC + simulateur |
| Détection | z-score + seuil 20 % | IsolationForest + P/R/F1 |
| Agent | LangGraph 6 nœuds, 1 cycle | + MCP + 3 skills + LLM |
| Preuve de vie privée | nullifier SHA-256 | Merkle + ZK commitment |
| Blockchain | chaîne de hachages locale | Anvil + Solidity + Web3.py |
| Dashboard | Streamlit | Streamlit ou SPA |

---

## 4. Les 7 jours

> Une semaine = lundi 30/11 → dimanche 06/12. Les 7 et 8/12 servent de tampon.

| Jour | Objectif | Qui | Livrable | Fini quand |
|---|---|---|---|---|
| **J1** lun. 30/11 | Tout le monde fait tourner le PoC sur **sa** machine | Tous | capture d'écran du dashboard | `seed_demo` + dashboard OK chez les 5 |
| **J2** mar. 01/12 | Chacun comprend **sa** couche et la modifie | Tous | 1 paramètre changé + explication 2 min | chacun sait dire où est son code |
| **J3** mer. 02/12 | Ajouter **un** morceau à forte valeur (voir §5) | 1 ou 2 volontaires | fonctionnalité mergée | test ajouté et vert |
| **J4** jeu. 03/12 | Rendre les données crédibles + intégration | M1 + M3 | 5 villes, 40 projets, 3 scénarios | la démo raconte une histoire |
| **J5** ven. 04/12 | Écrire et enregistrer la démo | M5 + M2 | vidéo 6 min | la vidéo se regarde sans explication |
| **J6** sam. 05/12 | Répétition + slides | Tous | 5 soutenances blanches | chacun tient 2 min chrono |
| **J7** dim. 06/12 | Tampon, corrections, envoi anticipé | Tous | archive prête | envoi possible dès le 06/12 |

**Règle :** si J3 déborde, on l'annule. Le PoC qui marche vaut mieux que le PoC ambitieux.

---

## 5. Si vous avez du temps : le meilleur ajout par personne

Chaque ligne ajoute un point de rubric **sans casser** le PoC.

| Qui | Ajout | Points | Effort | Où |
|---|---|---|---|---|
| M1 | JWT + 4 rôles (citoyen, auditeur, admin, agent) | 2.2 | 1 j | `accounts/` |
| M2 | GraphQL + DataLoader sur les relevés | 1.2 | 1 j | `graphql_api/` |
| M3 | IsolationForest + rapport P/R/F1 | 3.2 | 1 j | `ml/` |
| M4 | Serveur MCP (2 resources + 2 tools) | 4.2 | 1 j | `mcp_server/` |
| M5 | Contrat déployé sur Anvil + Web3.py | 5.1 | 1 j | `blockchain/` |

**Ne pas** essayer de tout faire. Choisir **deux** lignes maximum, et seulement si J1 et J2 sont
terminés.

---

## 6. Script de démo (6 minutes, commandes exactes)

**Scène 1 — les données (30 s)**
```bash
python manage.py seed_demo --reset
```
> « 3 municipalités, 120 citoyens, 20 projets, 193 votes. C'est notre base de démonstration. »

**Scène 2 — le vote quadratique (60 s)**
```bash
curl http://localhost:8000/api/summary/
```
> « Chaque projet a une enveloppe. Le matching quadratique récompense la participation large. »

**Scène 3 — le double vote (60 s)**
```bash
curl -X POST http://localhost:8000/api/votes/ -H "Content-Type: application/json" ^
  -d "{\"project_code\":\"PROP-0001\",\"citizen_username\":\"cit_kas_005\",\"amount_tnd\":10}"
# relancer la même commande
```
> « Deuxième appel : 409. Le nullifier est à usage unique. C'est notre anti-sybil. »

**Scène 4 — le retard (60 s)**
```bash
python manage.py simulate --project PROP-0001 --progress 6 --disbursed 30
```
> « 6 % d'avancement pour 30 % décaissés : 24 % de retard. Seuil officiel : 20 %. »

**Scène 5 — l'agent refuse (90 s)**
```bash
curl -X POST http://localhost:8000/api/agent/run/ -H "Content-Type: application/json" ^
  -d "{\"text\":\"route\",\"project_code\":\"PROP-0001\"}"
```
> « La trace montre : intake → context → ml_verify → policy_gate → replan. Pas de settle. Pas de
> paiement. L'agent escalade à l'auditeur. »

**Scène 6 — le registre (45 s)**
```bash
curl http://localhost:8000/api/ledger/
```
> « Chaque paiement crée un hash lié au précédent. Modifier une entrée casse toute la chaîne. »

**Scène 7 — le dashboard (75 s)**
```bash
python -m streamlit run dashboard.py
```
> Carte → onglet Avancement → onglet Agent → onglet Registre (bouton de vérification).

**Total : 6 minutes.** Le reste du temps = questions.

---

## 7. Ce qu'on dit au professeur

> « Nous livrons un **proof of concept** du Track 4, pas la plateforme complète. Il démontre le
> chemin critique de bout en bout : vote quadratique, anti-double-vote cryptographique, détection
> d'anomalie sur télémétrie, boucle agent LangGraph avec auto-correction et escalade, registre
> inviolable, dashboard temps réel.
>
> Les couches non encore branchées — JWT, GraphQL, gRPC, MCP, Anvil — sont spécifiées, le contrat
> Solidity est écrit, et le plan d'intégration est dans `docs/`. Le PoC sert de preuve de
> faisabilité et de base de code pour la suite. »

C'est une position défendable : vous montrez du **travail réel**, des **tests**, et une **limite
assumée**.

---

## 8. Risques du PoC

| Risque | Probabilité | Solution |
|---|---|---|
| `python` non reconnu | Moyenne | rouvrir PowerShell (voir `01_SETUP_WINDOWS.md`) |
| Port 8000 occupé | Moyenne | `runserver 8001` et adapter les URLs |
| Base vide après clone | Certaine | `migrate` puis `seed_demo --reset` |
| Warning Pydantic sur Python 3.14 | Certaine | **ignorer**, c'est un avertissement |
| Streamlit ne trouve pas la base | Faible | lancer depuis `poc/`, ou définir `POC_DB` |
| Le jury demande « c'est du vrai ZK ? » | Certaine | répondre : commitment + nullifier, Circom en option |

---

## 9. Checklist de fin de semaine

- [ ] Les 5 membres ont lancé le PoC chez eux
- [ ] Les 14 tests passent sur au moins 2 machines
- [ ] Chacun sait expliquer sa couche en 2 minutes
- [ ] La vidéo de 6 minutes est enregistrée
- [ ] Les 7 scènes ont été répétées deux fois
- [ ] Les limites sont écrites noir sur blanc dans les slides
- [ ] L'archive est prête le 06/12, pas le 08/12
