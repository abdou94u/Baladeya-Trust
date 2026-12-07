# Démonstration — 8 scènes (≈ 8 minutes)

Après la préparation ci-dessous, chaque scène est **exécutable telle quelle**
dans PowerShell, depuis `poc/`, venv activé. Les commandes supposent la pile
locale démarrée (voir `README.md` § Démarrage rapide ou `RUN_PROJECT.ps1`).

> **Scène 0** se joue entièrement dans le navigateur : c'est la démonstration
> de l'application interactive. Les scènes 1 à 7 passent par l'API et le CLI,
> et montrent les mêmes mécanismes au niveau technique.

Comptes de démonstration — mot de passe `Baladiya2026!` :

| Compte | Rôle | Commune |
|---|---|---|
| `amina` | CITIZEN | KAS |
| `sami` | CITIZEN | KAS |
| `auditeur_kas` | AUDITOR | KAS |
| `admin` | ADMIN | KAS |
| `svc_agent` | AGENT | KAS |

> **Avant la démo** : `python manage.py seed_demo --reset` remet les données
> dans un état déterministe (5 communes, 205 citoyens, 44 projets, 460 votes,
> 434 relevés, 6 anomalies).

### Préparation (une fois par session)

```powershell
$token = (Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/auth/token/ `
  -ContentType "application/json" `
  -Body '{"username":"auditeur_kas","password":"Baladiya2026!"}').access
$headers = @{ Authorization = "Bearer $token" }
```

`$token` et `$headers` sont réutilisés par les scènes 2, 6 et 7.

---

## Scène 0 — L'application interactive (2 min, navigateur)

**Objectif** : montrer que le client peut réellement utiliser le système,
sans ligne de commande.

1. Ouvrir **http://127.0.0.1:8000/dashboard/**.
2. Se connecter avec **amina** / **Baladiya2026!** (bouton **Se connecter**).
   La barre latérale n'affiche que les écrans autorisés au rôle citoyen.
3. **Nouveau projet** → *Voirie*, surface `100`, **Estimer le coût**
   (19 800 TND, même barème que le MCP), **Déposer la proposition**.
4. Sur la fiche : **Voter** `5 TND` → « Collecté », « Votants » et « Matching QF »
   changent immédiatement ; le bloc devient « Vous avez voté… ».
5. **Déconnexion** → **auditeur_kas** → même fiche → **Ajouter un relevé**
   `PROGRESS = 10` : la détection s'exécute, un événement SSE apparaît dans
   « Vue d'ensemble ».
6. **Déconnexion** → **admin** → **Approuver & régler** : l'agent vérifie la
   politique puis ancre la tranche. Onglet **Agent** : la trace nœud par nœud.
7. **Registre** → **Vérifier** : validité locale de la chaîne + statut du reçu
   EVM (réel si Ganache tourne, « indisponible » sinon — jamais inventé).

**Phrase à dire** : « Le même geste, côté client, passe par la même API que
les tests : les permissions sont vérifiées côté serveur, pas seulement
masquées dans l'interface. »

---

## Scène 1 — Le système est vivant (30 s)

**Objectif** : montrer la pile complète et le flux temps réel.

```powershell
# 3 services doivent répondre
Invoke-RestMethod http://127.0.0.1:8000/api/health/
Invoke-RestMethod http://127.0.0.1:8000/api/summary/ | ConvertTo-Json -Depth 3
```

Ouvrir **http://127.0.0.1:8000/dashboard/** dans le navigateur.

**À dire** : « Le tableau de bord est servi par Django, la carte et les courbes
viennent de l'API REST, et le bandeau *SSE connecté* signifie que le serveur
pousse les événements en direct — pas de polling. »

**Preuve SSE en terminal** (facultatif) :

```powershell
curl.exe -N http://127.0.0.1:8000/api/events/
```

Laisser tourner : un `: ping` arrive toutes les 15 s.

---

## Scène 2 — Une proposition en darja (60 s)

**Objectif** : l'agent normalise la darja, catégorise et détecte les doublons.

```powershell
$body = '{"text":"n7ebbou tari9 fikrina, el tari9 mhabel","project_code":"PROP-1001"}'
Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/agent/run/ `
  -Headers $headers -ContentType "application/json" -Body $body |
  ConvertTo-Json -Depth 6
```

**Attendu** : `steps[0].node = "intake"`, `category = "voirie"`,
`source = "skill"`, un `cluster_id` (`CL-…`).

**À dire** : « La darja est normalisée (arabizi 7/9/3 → lettres), classée par
mots-clés, et deux formulations proches tombent dans le même cluster. C'est le
skill `darja_clusterer` — pas un modèle lourd, donc déterministe et rapide. »

---

## Scène 3 — Le financement quadratique (60 s)

**Objectif** : prouver que « beaucoup de petits » bat « un gros ».

```powershell
python manage.py shell -c "from core import services; print('3 x 1 TND  ->', services.qf_matching([1,1,1], 1000), 'TND'); print('1 x 3 TND  ->', services.qf_matching([3], 1000), 'TND'); print('en millimes:', services.qf_matching_raw([1,1,1])*1000, 'vs', services.qf_matching_raw([3])*1000)"
```

**Attendu** :

```
3 x 1 TND  -> 5.649 TND
1 x 3 TND  -> 0.0 TND
en millimes: 5649 vs 0
```

**À dire** : « La formule est `(Σ√cᵢ)² − Σcᵢ`, calculée en **millimes entiers**
pour éviter les erreurs d'arrondi. Trois contributions de 1 TND créent 5,649 TND
de matching ; une seule de 3 TND n'en crée aucun. »

Enchaîner avec un vote réel (compte `sami`, qui n'a pas encore voté) :

```powershell
$sami = (Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/auth/token/ `
  -ContentType "application/json" `
  -Body '{"username":"sami","password":"Baladiya2026!"}').access
Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/votes/ `
  -Headers @{ Authorization = "Bearer $sami" } -ContentType "application/json" `
  -Body '{"project_code":"PROP-0001","amount_tnd":1}' | ConvertTo-Json -Depth 4
```

---

## Scène 4 — Preuve ZK de résidence + anti-double-vote (60 s)

**Objectif** : appartenance Merkle + nullifier unique.

```powershell
python manage.py shell -c "from core.models import Citizen; from blockchain.registry import proof_for; c=Citizen.objects.get(username='sami'); p=proof_for(c.secret, c.municipality.code); print('membre :', p['member']); print('racine :', p['root'][:18], '…'); print('preuve :', len(p['proof']), 'nœuds'); from core import services; n1=services.make_nullifier(c.secret, 1); n2=services.make_nullifier(c.secret, 1); print('nullifier :', n1[:20], '…'); print('stable :', n1==n2)"
```

**Attendu** : `membre : True`, racine `0x…`, preuve de ~8–10 nœuds,
`stable : True`.

Puis **double vote** : rejouer exactement la commande de vote de la scène 3.

**Attendu** : HTTP **409 Conflict** — le nullifier existe déjà.

**À dire** : « Le votant prouve qu'il est dans l'arbre de sa commune sans
révéler son secret. Le nullifier keccak est `unique` en base : le second vote est
rejeté par la base elle-même, pas par une vérification applicative contournable. »

---

## Scène 5 — Télémétrie gRPC → anomalie → l'agent refuse de payer (90 s)

**Objectif** : le scénario central du guide.

```powershell
# Le chantier est à 6 % mais 30 % de l'argent est déjà parti
python simulator/inject_anomalies.py --project PROP-1002 --progress 6 --disbursed 30
```

**Attendu** :

```
accepted 2 anomaly True thread grpc-xxxxxxxx
```

Vérifier les conséquences :

```powershell
python manage.py shell -c "from core.models import Project, AgentRun, Anomaly; p=Project.objects.get(code='PROP-1002'); print('statut :', p.status, '| décaissé :', p.disbursed_pct, '%'); a=Anomaly.objects.filter(project=p).latest('detected_at'); print('anomalie :', a.severity, a.anomaly_type, '| lag :', a.lag_pct, '%'); r=AgentRun.objects.filter(trigger='GRPC_ALERT').latest('created_at'); print('agent :', [s['node'] for s in r.steps]); print('décision :', r.recommendation)"
```

**Attendu** : `statut : BLOCKED`, anomalie `CRITICAL PROGRESS_LAG 24.0 %`,
nœuds `intake → context → ml_verify → policy_gate → replan`, décision
« Retard 24 % > 20 % → escalade ».

**À dire** : « La télémétrie arrive signée en HMAC. Le serveur gRPC vérifie la
signature, écrit les lectures, détecte le retard (règle 20 % + z-score), puis
déclenche l'agent. L'agent **replanifie une fois**, constate que le retard
persiste, et **escalade** — il ne paie pas. Le tableau de bord reçoit
l'événement en SSE. »

Regarder le dashboard : l'événement `anomaly` apparaît dans le flux live.

---

## Scène 6 — Sybil et plafond (60 s)

**Objectif** : les deux garde-fous de la politique.

```powershell
# Un votant concentre 92 % du montant -> refus sybil
$body = '{"text":"controle sybil","project_code":"PROP-1003"}'
Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/agent/run/ `
  -Headers $headers -ContentType "application/json" -Body $body |
  Select-Object policy_ok, recommendation, @{n='sybil';e={$_.budget.sybil_suspected}}

# Matching 47 600 > enveloppe 10 000 -> replan plafonne
$body = '{"text":"controle plafond","project_code":"PROP-1004"}'
Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/agent/run/ `
  -Headers $headers -ContentType "application/json" -Body $body |
  Select-Object policy_ok, @{n='matching';e={$_.qf.matching}}, @{n='raw';e={$_.qf.matching_raw}}
```

**Attendu** : `PROP-1003` → `policy_ok = false` (sybil) ; `PROP-1004` →
`matching = 10000`, `raw = 47600`, plafonné puis payé.

**À dire** : « Deux attaques classiques : un gros votant qui simule la foule
(sybil) et un matching qui dépasse l'enveloppe. La politique refuse la première
et plafonne la seconde — le cycle de replan sert exactement à ça. »

---

## Scène 7 — Ancrage on-chain, vérificateur et GraphQL (60 s)

**Objectif** : la preuve d'intégrité et la performance.

```powershell
# Un projet sain est payé -> tranche ancrée
$body = '{"text":"tari9 mhabel","project_code":"PROP-1001"}'
$run = Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/agent/run/ `
  -Headers $headers -ContentType "application/json" -Body $body
$run | Select-Object policy_ok, @{n='tx';e={$_.ledger.tx_hash}}, @{n='on_chain';e={$_.ledger.on_chain}}

# Vérifier la transaction dans le registre
Invoke-RestMethod "http://127.0.0.1:8000/api/ledger/verify/?tx_hash=$($run.ledger.tx_hash)" |
  Select-Object found, verified, @{n='index';e={$_.entry.index}}
```

**Attendu** : `on_chain = True` si Ganache/Anvil tourne (sinon `False` avec
fallback local), puis `found = True`, `verified = True`.

GraphQL + DataLoader (une requête SQL par relation, pas par projet) :

```powershell
$q = '{"query":"{ municipality(code: \"KAS\") { name registryRoot projects { code votes { count matchingTnd } readings(limit: 2) { value } } } }"}'
Invoke-RestMethod -Method Post http://127.0.0.1:8000/graphql/ `
  -ContentType "application/json" -Body $q | ConvertTo-Json -Depth 8
```

**À dire** : « Le contrat `BaladiyaTreasury` enregistre la tranche en une
transaction ; le `tx_hash` renvoyé est un vrai hash de chaîne. Le vérificateur
recalcule toute la chaîne de hachages. Et GraphQL sert municipalité → projets →
votes → lectures avec un nombre de requêtes SQL constant : c'est la preuve
anti-N+1, testée automatiquement. »

---

## Plan B (si un service ne démarre pas)

| Panne | Solution |
|---|---|
| Pas de Ganache/Anvil | Rien à faire : `anchor` retombe sur la chaîne locale, `on_chain=False` |
| Pas d'Ollama | `POC_LLM=0` : l'agent est déterministe (recommandé pour la démo) |
| Port 8000 occupé | `python -m uvicorn config.asgi:application --port 8001` |
| gRPC absent | Montrer le même résultat avec `python manage.py shell` + `run_agent(...)` |
| Données modifiées | `python manage.py seed_demo --reset` |
