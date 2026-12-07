# Métriques mesurées — Baladiya-Trust

Toutes les valeurs ci-dessous ont été **mesurées sur la machine de démo**
(Windows, Python 3.14, SQLite, Ganache local), pas estimées.

---

## 1. Suite de tests

| Indicateur | Valeur |
|---|---|
| Tests automatisés | **86** |
| Résultat | **OK** (0 échec) |
| `manage.py check` | aucun problème |
| Durée de la suite | ~22 s |
| Contrôles bout-en-bout HTTP | **42** (`e2e_check.py`) |
| Contrôles par sous-système | **57** (`feature_check.py`) |

Répartition :

| Module | Ce qui est prouvé |
|---|---|
| `core` | QF, nullifier, détection, agent, REST, JWT, rôles, application interactive |
| `graphql_api` | N+1 stable, limite de profondeur |
| `grpc_service` | ingestion signée, rejet HMAC, déclenchement agent |
| `mcp_server` | 2 outils + 2 ressources découverts, valeurs connues |
| `skills` | 3 skills × 2 assertions |
| `blockchain` | Merkle 1 000 feuilles, preuve, altération |
| `realtime` | broker SSE, en-têtes, page + assets, vérificateur tx |

Les 20 tests `InteractiveAppTests` couvrent : inscription et doublon, dépôt
de projet (commune imposée au citoyen, budget plafonné), fiche projet et
visibilité des anomalies par rôle, télémétrie et blocage, statut réservé à
l'admin, approbation humaine, estimation de coût, budget, statistiques,
flux d'activité, et rafraîchissement de jeton après réinitialisation de la base.

---

## 2. Détection d'anomalies (IsolationForest)

Rapport `ml_report.json` — 300 échantillons synthétiques, 112 anomalies,
entraînement **sans étiquettes**, évaluation sur des étiquettes jamais vues.

| Classe | Précision | Rappel | F1 | Support |
|---|---|---|---|---|
| Anomalie | **0.9076** | **0.9643** | **0.9351** | 112 |
| Normal | 0.9779 | 0.9415 | 0.9593 | 188 |

**F1 macro : 0.9472**

Matrice de confusion (`rows=true, columns=pred`) :

```
              pred normal   pred anomalie
true normal       177             11
true anomalie       4            108
```

Lecture honnête : 4 anomalies manquées sur 112 (rappel 96 %), 11 fausses
alertes sur 188 normaux. Le modèle **corrobore** ; les règles 20 % / z-score 3
**décident**. Une fausse alerte ne paie donc jamais à tort : elle escalade.

---

## 3. Financement quadratique

| Cas | Matching brut | Matching versé (enveloppe 1 000 TND) |
|---|---|---|
| 3 × 1 TND | 5 649 millimes = **5.649 TND** | 5.649 TND |
| 1 × 3 TND | **0** | 0 |
| 35 × 40 TND, enveloppe 10 000 TND | 47 600 TND | **10 000 TND** (plafonné) |

- Calcul en **millimes entiers** (`math.isqrt`) : aucune erreur flottante.
- 1 000 appels QF : **8.4 ms** (~8 µs/appel).

---

## 4. Performance applicative

| Opération | Mesure |
|---|---|
| Requête GraphQL (5 communes, 44 projets, votes + lectures) | **4 requêtes SQL**, 5.6 Ko |
| Même requête avec 2 → 20 projets | **nombre de requêtes identique** (test N+1) |
| Agent LangGraph, appel à froid | ~6.4 s (imports web3/eth_utils) |
| Agent LangGraph, régime établi | **~240 ms** |
| Construction de l'arbre Merkle (205 feuilles) | 28 ms |
| Preuve Merkle (1 000 feuilles) | testée, valide |
| Ancrage on-chain (transaction réelle) | ~1.1 s |
| Ancrage local (fallback, pas d'EVM) | < 80 ms |

> Le premier appel de l'agent dans un processus paie l'import de `web3` ; en
> démo, lancer une fois l'agent avant de chronométrer, ou utiliser le serveur
> déjà chaud.

---

## 5. Jeu de données initial

`python manage.py seed_demo --reset` — déterministe (graine fixe) :

| Entité | Quantité |
|---|---|
| Municipalités | **5** |
| Citoyens | **205** |
| Projets | **44** |
| Contributions (votes) | **460** |
| Lectures de télémétrie | **434** |
| Anomalies | **6** |
| Cas de contrôle nommés | **4** (`PROP-1001`, `PROP-1002`, `PROP-1003`, `PROP-1004`) |

> Les interactions live (votes, injections gRPC) ajoutent des lignes ; c'est
> normal. Re-seeder avant la démo remet les compteurs ci-dessus.

---

## 6. Sécurité et intégrité

| Contrôle | Preuve |
|---|---|
| Signature HMAC gRPC | paquet falsifié rejeté (test) |
| Nullifier unique | second vote → 409 (contrainte base) |
| Preuve Merkle | 5 positions testées sur 1 000 feuilles, altération détectée |
| Chaîne de hachages | modification d'une entrée → `valid=false` |
| Rôles JWT | 4 rôles, endpoints restreints (tests 401/403) |
| Profondeur GraphQL | requête trop profonde rejetée |
| N+1 | nombre de requêtes constant |

---

## 7. Ce que ces chiffres ne prouvent pas

- Le rappel de 96 % porte sur un jeu **synthétique** ; pas de données réelles
  de chantier tunisien.
- La « preuve ZK » est une appartenance Merkle + nullifier (ZK-style), pas un
  circuit zk-SNARK.
- Le broker SSE est en mémoire : il ne survit pas à un redémarrage et ne
  supporte qu'un seul processus (suffisant pour la démo).
- Les latences sont celles d'un poste local, pas d'un déploiement cloud.
